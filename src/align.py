"""Exact word timing for voices that come without it (Gemini, Azure, your own recording).

Whisper (faster-whisper, run in the tools environment) listens to the finished voice.wav once
and gives each heard word a time. Its spelling of Tamil may differ from the script, so the
script's words are matched to what was heard LETTER BY LETTER (difflib), and every caption
word gets the time of its letters. Words it could not match are placed between neighbours.
Result: timings.json segments get "words": [[start, end], ...] (seconds from the segment
start), one pair per caption word, which the captions use for exact phrase and gold-word timing.

Free and local; skipped quietly (captions fall back to even spreading) if the tools
environment or the model is missing, or if too little of the script was heard.
"""
from __future__ import annotations

import difflib
import json
import logging
import re
import subprocess
import tempfile
from pathlib import Path

import config

log = logging.getLogger("align")
TOOL = config.ROOT / "tools" / "whisper_words.py"
_LETTER = re.compile(r"[஀-௿A-Za-z0-9]")


def available() -> bool:
    return config.WORD_ALIGN and Path(config.WHISPER_PYTHON).exists() and TOOL.exists()


def _whisper(voice: Path, prompt: str, no_prompt: bool = False) -> list[dict]:
    with tempfile.TemporaryDirectory() as tmp:
        out, pr = Path(tmp) / "words.json", Path(tmp) / "prompt.txt"
        pr.write_text(prompt, encoding="utf-8")
        proc = subprocess.run([config.WHISPER_PYTHON, "-I", str(TOOL), str(voice), str(out), "--lang",
                               config.WHISPER_LANGUAGE, "--model", config.WHISPER_MODEL, "--prompt", str(pr),
                               "--ffmpeg", config.FFMPEG_BIN, *(["--no-prompt"] if no_prompt else [])],
                              capture_output=True, text=True, timeout=900)
        if proc.returncode or not out.exists():
            raise RuntimeError((proc.stderr or proc.stdout or "no output")[-400:])
        return json.loads(out.read_text(encoding="utf-8"))


def _letters(text: str) -> str:
    return "".join(_LETTER.findall(text))


def match_words(tokens: list[str], heard: list[dict]) -> tuple[list[list[float]], float]:
    """(per-token [start, end] in heard's time base, share of script letters matched)."""
    ours, owner = "", []
    for i, t in enumerate(tokens):
        for ch in _letters(t):
            ours += ch
            owner.append(i)
    theirs, times = "", []
    for w in heard:
        chars = _letters(w["w"])
        for k, ch in enumerate(chars):
            theirs += ch
            times.append(w["s"] + (w["e"] - w["s"]) * (k + 0.5) / max(len(chars), 1))
    spans: list[list[float]] = [[] for _ in tokens]
    matched = 0
    for a, b, n in difflib.SequenceMatcher(None, ours, theirs, autojunk=False).get_matching_blocks():
        for k in range(n):
            spans[owner[a + k]].append(times[b + k])
            matched += 1
    out: list[list[float] | None] = [[min(s), max(s)] if s else None for s in spans]
    # unmatched words: between the neighbours' times, shared by letter count
    i = 0
    while i < len(out):
        if out[i] is not None:
            i += 1
            continue
        j = i
        while j < len(out) and out[j] is None:
            j += 1
        lo = out[i - 1][1] if i else (out[j][0] if j < len(out) else 0.0)
        hi = out[j][0] if j < len(out) else lo + 0.4 * (j - i)
        sizes = [max(len(_letters(t)), 1) for t in tokens[i:j]]
        total, t = sum(sizes), lo
        for k, size in enumerate(sizes):
            step = (hi - lo) * size / total
            out[i + k] = [t, t + step]
            t += step
        i = j
    for k in range(1, len(out)):  # monotonic, no overlaps
        if out[k][0] < out[k - 1][1]:
            out[k][0] = out[k - 1][1]
        out[k][1] = max(out[k][1], out[k][0] + 0.05)
    return [[round(a, 3), round(b, 3)] for a, b in out], matched / max(len(ours), 1)


def _part_passes(voice: Path, seg: dict, text: str) -> list[list[dict]]:
    """Whisper on one part's audio only (with and without its text as the hint), in the
    voice's time base."""
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        clip = Path(tmp) / "part.wav"
        try:
            subprocess.run([config.FFMPEG_BIN, "-y", "-v", "error", "-ss", f"{seg['start']:.3f}",
                            "-to", f"{seg['end']:.3f}", "-i", str(voice), str(clip)], check=True, timeout=120)
        except Exception as exc:  # noqa: BLE001
            log.warning("Word timing: could not cut part '%s' (%s)", seg["key"], str(exc)[:120])
            return out
        for no_prompt in (False, True):
            try:
                out.append([{**w, "s": w["s"] + seg["start"], "e": w["e"] + seg["start"]}
                            for w in _whisper(clip, text, no_prompt=no_prompt)])
            except Exception as exc:  # noqa: BLE001
                log.warning("Word timing pass for '%s' skipped (%s)", seg["key"], str(exc)[:200])
    return out


def add_word_timings(timings: dict, work_dir: Path, caption_text) -> bool:
    """Fill segments' "words" from the voice. Returns True if timings changed."""
    if timings.get("provider") == "edge" or timings.get("aligned") or not available():
        return False
    voice = work_dir / timings.get("voice", "voice.wav")
    segs = timings["segments"]
    prompt = " ".join(caption_text(s) for s in segs)
    passes = []
    for no_prompt in (False, True):  # with and without the script as a hint; best per part
        try:
            passes.append(_whisper(voice, prompt, no_prompt=no_prompt))
        except Exception as exc:  # noqa: BLE001 — captions just keep even spreading
            log.warning("Word timing pass skipped (%s)", str(exc)[:200])
    if not passes:
        return False
    changed = False
    for seg in segs:
        tokens = caption_text(seg).split()
        best_spans, share = None, -1.0
        for heard in passes:
            inside = [w for w in heard if seg["start"] - 0.2 <= (w["s"] + w["e"]) / 2 <= seg["end"] + 0.1]
            spans, got = match_words(tokens, inside)
            if got > share:
                best_spans, share = spans, got
        if share < config.WORD_ALIGN_MIN_MATCH:  # listen again to just this part (a whisper loop
            for heard in _part_passes(voice, seg, caption_text(seg)):  # elsewhere can't spoil it)
                spans, got = match_words(tokens, heard)
                if got > share:
                    best_spans, share = spans, got
        if share < config.WORD_ALIGN_MIN_MATCH:
            log.info("Word timing for '%s': only %.0f%% matched — kept even spreading", seg["key"], share * 100)
            seg.pop("words", None)
            continue
        speech = seg["speech_end"] - seg["start"]
        seg["words"] = [[max(0.0, min(a - seg["start"], speech)), max(0.0, min(b - seg["start"], speech))]
                        for a, b in best_spans]
        changed = True
        log.info("Word timing for '%s': %d words, %.0f%% of letters matched", seg["key"], len(tokens), share * 100)
    timings["aligned"] = True
    return changed
