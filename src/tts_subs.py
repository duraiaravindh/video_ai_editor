"""Voiceover + timings + Tamil .ass captions.

Audio source, in priority order (all ₹0):
  1. Your own recording: assets/voice_override/kural_<N>.wav|.mp3|.m4a
     Cleaned up (high-pass, denoise, trim, loudness) and aligned to the script by
     detecting the pauses between parts/sentences (ffmpeg silencedetect).
  2. TTS_PROVIDER=gemini (default): Gemini TTS on the free tier, api_version v1beta, two
     prebuilt voices (Narrator + the character who speaks the dialogue line). The text is a
     verbatim transcript: speaker and delivery go in speech_metadata, never in the text.
  3. Azure AI Speech free F0 (AZURE_SPEECH_KEY + AZURE_SPEECH_REGION), ta-IN-ValluvarNeural.
  4. edge-tts (ta-IN-ValluvarNeural) — offline/dev fallback.
  If a provider fails, the WHOLE voice moves to the next one (never a mix of engines).
  TTS parts are synthesised separately and joined with short pauses, so part
  start/end times are exact. A "Name:" speaker tag before a quote is never spoken or shown.
  assets/pronunciation_fixes.json rewrites words the weaker engines misread (spoken text only).

Captions: punchy 2-4 word chunks (split at commas first), at most 2 lines, each line
≤ CAPTION_MAX_WIDTH px measured with Pillow on the real font (calibrated against libass,
which burns them in). Shown CAPTION_LEAD s before the words are heard, with the word being
spoken in gold. After writing the .ass, every caption, the Kural and the header are
rendered alone through libass and their real pixel bounds are checked; if anything spills
past the safe zone the layout is tightened and rebuilt. Caption text always comes from the
clean script, never from speech recognition.
"""
from __future__ import annotations

import asyncio
import logging
import math
import os
import re
import wave
from functools import lru_cache
from pathlib import Path

import edge_tts

import hashlib
import json
import time

import config
from story_bible import (FINAL_PARTS, is_legacy, load_characters, script_parts,
                         split_dialogue)
from utils import (NonRetryableError, ffmpeg_filter_path, media_duration, read_json, retry,
                   run_cmd, write_json_atomic)

log = logging.getLogger("tts_subs")

AUDIO_EXTS = (".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac")
NARRATOR = "Narrator"  # Gemini speaker name for everything that isn't a character's quote
# Turn-level delivery (Gemini speech_metadata.style). Characters use their bible tts_style.
PART_STYLES = {
    "kural": "slow, clear, reverent recitation of a classical Tamil couplet",
    "hook_line": "curious and direct, like asking a friend",
    "story_beat": "light, brisk storytelling",
    "dialogue_line": "warm",
    "punchline": "quiet and warm, a little slower, like a knowing smile",
    "story_setup": "light storytelling",
    "story_turn": "warmer, a little slower",
    "closing_line": "quiet and warm",
}
FAST_STYLE = "brisk pace, a little faster than usual"


class ScriptLengthError(Exception):
    """The narration does not fit the Shorts window; the script must be regenerated."""

    def __init__(self, message: str, duration: float):
        super().__init__(message)
        self.duration = duration


# --------------------------------------------------------------------------- segments
def _style(speaker: str | None, key: str, fast: bool, styles: dict | None = None) -> str:
    """styles: a script's own "voice_styles" ({"narrator": ..., "<part>": ...}), e.g. a
    literature episode read in classical Tamil instead of the conversational default."""
    styles = styles or {}
    if speaker:
        style = load_characters().get(speaker, {}).get("tts_style") or PART_STYLES["dialogue_line"]
    else:
        narrator = styles.get("narrator") or config.GEMINI_TTS_NARRATOR_STYLE
        style = f"{narrator}; {styles.get(key) or PART_STYLES.get(key, 'natural')}"
    return f"{style}; {FAST_STYLE}" if fast and key != "kural" else style


def verse_lines(kural: dict) -> list[str]:
    """The verse shown on the card and recited first: a Kural's 2 lines, or a literature
    episode's own lines (e.g. 3 lines of Silappatikaram)."""
    return [l for l in (kural.get("lines") or [kural["line1"], kural["line2"]]) if l.strip()]


def build_segments(kural: dict, script: dict, fast: bool = False) -> list[dict]:
    """Spoken parts in order: the Kural first, then the script's parts (keys = narration_part).

    text  = what the captions show (a "Name:" speaker tag removed, quotes kept)
    speak = plain words for single-voice engines (edge/azure) — no tag, no quote marks
    turns = [{speaker, text, style}] for Gemini; speaker None = the narrator"""
    normal = config.TTS_FAST_RATE if fast else config.TTS_RATE
    kural_rate = config.TTS_RATE if fast else config.TTS_KURAL_RATE
    lines, styles = verse_lines(kural), script.get("voice_styles") or {}
    # "narrator": a character id who speaks every narrated part (e.g. Thiruvalluvar telling his
    # own Kural); the parts keep the script's narrator/part styles, only the voice changes.
    narr = script.get("narrator") or None
    segments = [{"key": "kural", "text": "\n".join(lines), "speak": ",\n".join(lines), "rate": kural_rate,
                 "turns": [{"speaker": narr, "text": " <short pause> ".join(lines),
                            "style": _style(None, "kural", fast, styles)}]}]
    # "speakers": {part: character id or "Narrator"} — the whole line is that one voice, so
    # quote marks inside it ("எல்லாமே நான் தான்"னு) are never mistaken for a character's quote.
    forced = script.get("speakers") or {}
    for key in script_parts(script)[1:]:
        if key in forced:
            who = None if forced[key] in (None, "", NARRATOR) else forced[key]
            text = script[key].strip()
            segments.append({"key": key, "text": text, "rate": normal, "speaker": who or narr,
                             "turns": [{"speaker": who or narr, "text": text,
                                        "style": _style(who if who != narr else None, key, fast, styles)}],
                             "speak": text})
            continue
        d = split_dialogue(script[key], script.get("cast"))
        turns = [{"speaker": who or narr, "text": words,
                  "style": _style(who if who != narr else None, key, fast, styles)}
                 for who, words in d["turns"] if words.strip()]
        segments.append({"key": key, "text": d["display"], "rate": normal, "turns": turns,
                         "speaker": (d["speaker"] if d["label"] or key == "dialogue_line" else None) or narr,
                         "speak": " ".join(t["text"] for t in turns)})
    return segments


# --------------------------------------------------------------------------- pronunciation fixes
@lru_cache(maxsize=1)
def _fixes() -> dict:
    data = read_json(config.PRONUNCIATION_FIXES_FILE, {}) or {}
    return data if isinstance(data, dict) else {}


def fix_pronunciation(text: str, provider: str) -> str:
    """Rewrite words an engine misreads (spoken text only — captions keep the script).
    assets/pronunciation_fixes.json: {"<provider>|all": {"words": {from: to}, "regex": [[pattern, repl]]}}"""
    for section in ("all", provider):
        rules = _fixes().get(section) or {}
        for src, dst in (rules.get("words") or {}).items():
            text = text.replace(src, dst)
        for pattern, repl in rules.get("regex") or []:
            try:
                text = re.sub(pattern, repl, text)
            except re.error as exc:
                log.warning("pronunciation_fixes.json: bad pattern %r (%s)", pattern, exc)
    return text


def _fixes_hash() -> str:
    return hashlib.md5(json.dumps(_fixes(), sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]


def voice_limits(script: dict) -> tuple[float, float]:
    """(min, max) narration seconds: 24-33 s for the viral format, 30-39 s for older scripts,
    or the script's own "voice_limits" (a literature episode with a longer verse)."""
    own = script.get("voice_limits")
    if own and len(own) == 2:
        return float(own[0]), float(own[1])
    if is_legacy(script):
        return config.LEGACY_VOICE_MIN, config.LEGACY_VOICE_MAX
    return config.VOICE_MIN_SECONDS, config.VOICE_MAX_SECONDS


# --------------------------------------------------------------------------- voice override
def find_voice_override(num: int) -> Path | None:
    for ext in AUDIO_EXTS:
        path = config.VOICE_OVERRIDE_DIR / f"kural_{num}{ext}"
        if path.exists() and path.stat().st_size > 0:
            return path
    return None


def _available(provider: str) -> bool:
    if provider == "gemini":
        return bool(config.GEMINI_API_KEY)
    if provider == "azure":
        return bool(config.AZURE_SPEECH_KEY and config.AZURE_SPEECH_REGION)
    return provider == "edge"


def provider_chain() -> list[str]:
    """TTS_PROVIDER first, then the free providers below it (edge-tts always last)."""
    order = {"gemini": ["gemini", "azure", "edge"], "azure": ["azure", "edge"], "edge": ["edge"]}
    wanted = config.TTS_PROVIDER
    if wanted not in order:
        log.warning("TTS_PROVIDER=%s is not supported (gemini | azure | edge) — using gemini", wanted)
        wanted = "gemini"
    chain = [p for p in order[wanted] if _available(p)]
    if chain[0] != wanted:
        log.warning("TTS_PROVIDER=%s has no key in .env — using %s", wanted, chain[0])
    return chain


def provider_signature(provider: str) -> dict:
    if provider == "gemini":
        return {"source": "gemini-tts", "model": config.GEMINI_TTS_MODEL,
                "narrator": config.GEMINI_TTS_NARRATOR_VOICE, "thatha": config.GEMINI_TTS_THATHA_VOICE,
                "fixes": _fixes_hash()}
    if provider == "azure":
        return {"source": "azure", "voice": config.AZURE_TTS_VOICE, "fixes": _fixes_hash()}
    return {"source": "edge-tts", "voice": config.TTS_VOICE, "fixes": _fixes_hash()}


def audio_source_signature(num: int) -> dict:
    """Identifies where the audio should come from, so a newly dropped recording (or a new
    provider / voice) triggers a redo. A voice made by a fallback engine gets redone too."""
    path = find_voice_override(num)
    if not path:
        return provider_signature(provider_chain()[0])
    stat = path.stat()
    return {"source": "override", "file": path.name, "size": stat.st_size,
            "mtime": int(stat.st_mtime)}


READ_TITLES = {
    "kural": ("THE KURAL", "[slow, clear, reverent]"),
    "hook_line": ("HOOK", "[curious, direct — like asking a friend]"),
    "story_beat": ("STORY", "[light, brisk storytelling]"),
    "dialogue_line": ("THE LINE", "[warm smile]"),
    "punchline": ("PUNCHLINE", "[quiet drop — a little slower and softer]"),
    "story_setup": ("STORY SETUP", "[light storytelling]"),
    "story_turn": ("STORY TURN", "[warmer, slower]"),
    "closing_line": ("CLOSING LINE", "[quiet drop]"),
}


def write_reading_script(kural: dict, script: dict) -> Path:
    """Write the exact lines to record (with pause and tone cues), next to where the
    recording should be dropped. Reading it takes well under a minute. Speaker tags are
    turned into a cue (who to sound like), never into words to read."""
    num = kural["number"]
    path = config.VOICE_OVERRIDE_DIR / f"kural_{num}_script.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    segments = build_segments(kural, script)
    chars = load_characters()
    lines = [
        f"Kural #{num} — read top to bottom in one take on your phone (about 30 seconds).",
        "Words in [brackets] are cues — don't read them aloud. The pauses matter:",
        "the pipeline finds the parts by the [pause 1s] gaps.",
        f"Save the recording as: kural_{num}.m4a (or .wav / .mp3) in this folder.",
        "",
    ]
    for i, seg in enumerate(segments, 1):
        title, tone = READ_TITLES.get(seg["key"], (seg["key"].upper(), ""))
        lines.append(f"[{i}. {title}]  {tone}")
        if seg["key"] == "kural":
            verse = verse_lines(kural)
            for v, text in enumerate(verse):
                lines += [text] + (["[pause 0.5s]"] if v + 1 < len(verse) else [])
        else:
            for t, turn in enumerate(seg["turns"]):
                who = chars.get(turn["speaker"] or "", {})
                if who:
                    name = " ".join(filter(None, [who.get("tamil_name"), *who.get("tamil_aliases", [])[:1]]))
                    lines.append(f"[as {name} — {who.get('tts_style', 'warm')}]")
                elif t:
                    lines.append("[back to your own voice]")
                sentences = _split_sentences(turn["text"])
                for j, sentence in enumerate(sentences):
                    lines.append(sentence)
                    if j + 1 < len(sentences):
                        lines.append("[pause 0.4s]")
                if t + 1 < len(seg["turns"]):
                    lines.append("[pause 0.4s]")
        lines += ["[pause 1s]" if i < len(segments) else "[end — stay silent 1s]", ""]
    path.write_text("\n".join(lines), encoding="utf-8-sig")  # BOM so Notepad shows Tamil
    return path


def _detect_silences(wav: Path, total: float) -> list[tuple[float, float]]:
    proc = run_cmd([config.FFMPEG_BIN, "-hide_banner", "-nostats", "-i", wav, "-af",
                    f"silencedetect=noise={config.VOICE_SILENCE_DB}dB:d={config.VOICE_SILENCE_MIN}",
                    "-f", "null", "-"], "silencedetect")
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", proc.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", proc.stderr)]
    ends += [total] * (len(starts) - len(ends))
    return [(max(s, 0.0), e) for s, e in zip(starts, ends)]


def _choose_gaps(gaps: list[tuple[float, float]], targets: list[float],
                 span: float) -> list[tuple[float, float]] | None:
    """Pick one pause per expected boundary (in order) with dynamic programming.

    Cost favours pauses close to the expected time and longer pauses (part breaks).
    """
    k, m = len(targets), len(gaps)
    if k == 0:
        return []
    if m < k:
        return None

    def cost(j: int, g: int) -> float:
        start, end = gaps[g]
        miss = ((start + end) / 2 - targets[j]) / max(span, 1e-6)
        return 100 * miss * miss - 2.0 * min(end - start, 1.5)

    inf = float("inf")
    best = [[inf] * m for _ in range(k)]
    back = [[-1] * m for _ in range(k)]
    for g in range(m):
        best[0][g] = cost(0, g)
    for j in range(1, k):
        running, arg = inf, -1
        for g in range(m):
            if g - 1 >= 0 and best[j - 1][g - 1] < running:
                running, arg = best[j - 1][g - 1], g - 1
            if arg >= 0:
                best[j][g] = running + cost(j, g)
                back[j][g] = arg
    g = min(range(m), key=lambda i: best[k - 1][i])
    if best[k - 1][g] == inf:
        return None
    picked = []
    for j in range(k - 1, -1, -1):
        picked.append(gaps[g])
        g = back[j][g]
    return picked[::-1]


def _weight(text: str, slow: bool = False) -> float:
    return max(len(text.replace(" ", "").replace("\n", "")), 1) * (1.3 if slow else 1.0)


def _targets(weights: list[float], lo: float, hi: float) -> list[float]:
    total, acc, out = sum(weights), 0.0, []
    for w in weights[:-1]:
        acc += w
        out.append(lo + (hi - lo) * acc / total)
    return out


def align_voice_override(kural: dict, script: dict, source: Path, work_dir: Path) -> dict:
    """Clean the recording, then map script parts/sentences onto its pauses."""
    voice = work_dir / "voice.wav"
    lead_ms = int(config.VOICE_LEAD_IN * 1000)
    run_cmd([config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", "-i", source,
             "-af", f"{config.VOICE_CLEANUP_FILTER},adelay={lead_ms}:all=1",
             "-ar", 48000, "-ac", 1, "-c:a", "pcm_s16le", voice], f"clean {source.name}")
    total = media_duration(voice)
    if total + config.TAIL_SECONDS > config.SANITY_MAX_SECONDS or total < config.SANITY_MIN_SECONDS:
        raise NonRetryableError(
            f"Your recording {source.name} is {total:.1f}s after trimming; it must be between "
            f"{config.SANITY_MIN_SECONDS:.0f}s and {config.SANITY_MAX_SECONDS - config.TAIL_SECONDS:.0f}s")

    gaps = [(s, e) for s, e in _detect_silences(voice, total) if s > 0.1 and e < total - 0.1]
    segments = build_segments(kural, script)
    weights = [_weight(s.get("speak", s["text"]), s["key"] == "kural") for s in segments]
    targets = _targets(weights, 0.0, total)
    chosen = _choose_gaps(gaps, targets, total)
    if chosen is None:
        log.warning("Recording has only %d pauses (need %d) — splitting parts by length",
                    len(gaps), len(targets))
        chosen = [(t, t) for t in targets]

    starts = [0.0] + [max(g_end - 0.08, g_start) for g_start, g_end in chosen]
    for i, seg in enumerate(segments):
        seg["start"] = round(starts[i], 3)
        seg["end"] = round(starts[i + 1] if i + 1 < len(segments) else total, 3)
        seg["speech_end"] = round(min(chosen[i][0] + 0.05, seg["end"]) if i < len(chosen) else total, 3)
        seg["boundaries"] = []
        sentences = _split_sentences(seg["text"])
        if seg["key"] == "kural" or len(sentences) < 2:
            continue
        inner = [g for g in gaps if seg["start"] < g[0] and g[1] < seg["speech_end"]]
        span = seg["speech_end"] - seg["start"]
        picks = _choose_gaps(inner, _targets([_weight(s) for s in sentences], seg["start"],
                                             seg["speech_end"]), span)
        if not picks:
            continue
        edges = [seg["start"]] + [p for g in picks for p in g] + [seg["speech_end"]]
        for j in range(len(sentences)):
            s0, s1 = edges[2 * j], edges[2 * j + 1]
            seg["boundaries"].append({"type": "SentenceBoundary", "offset": round(s0 - seg["start"], 3),
                                      "duration": round(s1 - s0, 3), "text": sentences[j]})
    log.info("Voice override %s aligned: %.1fs, %d pauses found", source.name, total, len(gaps))
    return {"voice": voice.name, "duration": round(total, 3), "source": "override",
            "segments": segments}


# --------------------------------------------------------------------------- edge-tts
async def _synth_async(text: str, rate: str, mp3_path: Path) -> list[dict]:
    communicate = edge_tts.Communicate(text, config.TTS_VOICE, rate=rate, boundary="SentenceBoundary")
    boundaries: list[dict] = []
    tmp = mp3_path.with_suffix(".part")
    with open(tmp, "wb") as fh:
        async for chunk in communicate.stream():
            kind = chunk.get("type")
            if kind == "audio":
                fh.write(chunk["data"])
            elif kind in ("SentenceBoundary", "WordBoundary"):
                boundaries.append({
                    "type": kind,
                    "offset": chunk["offset"] / 1e7,  # 100-ns ticks → seconds
                    "duration": chunk["duration"] / 1e7,
                    "text": chunk.get("text", ""),
                })
    if tmp.stat().st_size < 1000:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("edge-tts returned no audio")
    os.replace(tmp, mp3_path)
    return boundaries


# --------------------------------------------------------------------------- Gemini TTS
_gemini_client = None
_gemini_last_call = 0.0


def _voice_for(speaker: str) -> str:
    """Prebuilt Gemini voice for a speaker name ("Narrator" or a character id)."""
    if speaker == NARRATOR:
        return config.GEMINI_TTS_NARRATOR_VOICE
    if speaker == "VeluThatha":
        return config.GEMINI_TTS_THATHA_VOICE
    return load_characters().get(speaker, {}).get("tts_voice") or config.GEMINI_TTS_THATHA_VOICE


def _gemini_turns(seg: dict) -> tuple[list[dict], dict[str, str]]:
    """(turns with speaker names, {speaker: voice}) — always at least 2 speakers configured."""
    turns = [{"speaker": t["speaker"] or NARRATOR, "text": fix_pronunciation(t["text"], "gemini"),
              "style": t["style"]} for t in seg["turns"]]
    names = list(dict.fromkeys([NARRATOR, *(t["speaker"] for t in turns)]))
    if len(names) < 2:
        names.append("VeluThatha")  # the second voice is configured even when it's silent
    return turns, {n: _voice_for(n) for n in names}


def _http_code(exc: BaseException) -> int | None:
    for attr in ("code", "status_code"):
        value = getattr(exc, attr, None)
        if isinstance(value, int):
            return value
    return None


class GeminiModelUnavailable(NonRetryableError):
    """This TTS model can't be used today (its free daily quota is used up, or it refused the
    request as a model) — the next backup model is tried."""


_gemini_unavailable: set[str] = set()  # models found used-up/refusing during this run
_gemini_legacy: set[str] = set()  # older models that refuse speech_metadata (classic prompt instead)


def _legacy_prompt(turns: list[dict]) -> str:
    """Classic multi-speaker TTS prompt for models without speech_metadata: a short delivery
    note (not spoken), then 'Speaker: line' rows whose speaker labels pick the voices."""
    styles = {}
    for t in turns:
        styles.setdefault(t["speaker"], t["style"])
    note = "; ".join(f"{name} speaks as: {style}" for name, style in styles.items())
    rows = "\n".join(f"{t['speaker']}: {t['text']}" for t in turns)
    return f"Read this Tamil conversation aloud exactly as written. {note}.\n\n{rows}"


def gemini_tts_models() -> list[str]:
    """The main TTS model, then the backups, minus any already found used up this run."""
    return [m for m in [config.GEMINI_TTS_MODEL, *config.GEMINI_TTS_BACKUP_MODELS]
            if m not in _gemini_unavailable]


def _gemini_request(turns: list[dict], voices: dict[str, str], out_wav: Path,
                    model: str | None = None) -> None:
    """One Gemini TTS request → WAV. The spoken text is exactly turns[i]["text"]; who says it
    and how go only in speech_metadata (speaker, style)."""
    model = model or config.GEMINI_TTS_MODEL
    global _gemini_client, _gemini_last_call
    from google import genai
    from google.genai import types

    if _gemini_client is None:
        _gemini_client = genai.Client(
            api_key=config.GEMINI_API_KEY,
            http_options=types.HttpOptions(api_version=config.GEMINI_TTS_API_VERSION))
    wait = config.GEMINI_TTS_SPACING - (time.monotonic() - _gemini_last_call)
    if wait > 0:
        time.sleep(wait)
    speech = types.SpeechConfig(multi_speaker_voice_config=types.MultiSpeakerVoiceConfig(
        speaker_voice_configs=[types.SpeakerVoiceConfig(
            speaker=name, voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)))
            for name, voice in voices.items()]))
    if config.GEMINI_TTS_LANGUAGE:
        speech.language_code = config.GEMINI_TTS_LANGUAGE
    if model in _gemini_legacy:
        parts = [types.Part(text=_legacy_prompt(turns))]
    else:
        parts = [types.Part(text=t["text"], speech_metadata=types.SpeechMetadata(
            speaker=t["speaker"], style=t["style"])) for t in turns]
    try:
        resp = _gemini_client.models.generate_content(
            model=model, contents=[types.Content(role="user", parts=parts)],
            config=types.GenerateContentConfig(response_modalities=["AUDIO"], speech_config=speech))
    except Exception as exc:  # noqa: BLE001
        code, text = _http_code(exc), str(exc)
        quotas = re.findall(r"quotaId['\"]?:\s*['\"]([^'\"]+)", text)
        if code == 429:
            if any("PerDay" in q for q in quotas):
                raise GeminiModelUnavailable(f"{model}: free daily quota is used up "
                                             f"({', '.join(quotas)}) — it resets tomorrow") from exc
            delay = re.search(r"retryDelay['\"]?:\s*['\"](\d+(?:\.\d+)?)s", text)
            wait = float(delay.group(1)) + 2 if delay else 20.0
            log.info("Gemini TTS rate limit (%s) — waiting %.0fs", ", ".join(quotas) or "per minute", wait)
            time.sleep(wait)
            raise RuntimeError(f"Gemini TTS rate limited ({', '.join(quotas) or '429'})") from exc
        if code == 400 and "metadata is not supported" in text.lower() and model not in _gemini_legacy:
            log.info("%s has no speech_metadata — using the classic multi-speaker prompt", model)
            _gemini_legacy.add(model)
            _gemini_last_call = time.monotonic()
            return _gemini_request(turns, voices, out_wav, model)
        if code in (400, 403, 404):
            raise GeminiModelUnavailable(f"Gemini TTS ({model}) refused: {text[:600]}") from exc
        if code == 401:
            raise NonRetryableError(f"Gemini TTS: the API key was rejected: {text[:300]}") from exc
        raise
    finally:
        _gemini_last_call = time.monotonic()  # spacing counts from the END of a request
    pcm, rate = bytearray(), 24000
    for cand in resp.candidates or []:
        for part in (cand.content.parts if cand.content else None) or []:
            blob = part.inline_data
            if blob and blob.data:
                if blob.data[:4] == b"RIFF":  # already a WAV file
                    out_wav.write_bytes(blob.data)
                    return
                found = re.search(r"rate=(\d+)", blob.mime_type or "")
                rate = int(found.group(1)) if found else rate
                pcm += blob.data
    if len(pcm) < rate * 2 * 0.3:
        raise RuntimeError("Gemini TTS returned no audio")
    with wave.open(str(out_wav), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(bytes(pcm))


def _check_length(audio: Path, text: str, what: str) -> None:
    """Reject a take that is far too long/short for its text (a garbled or rambling take)."""
    letters = len(re.sub(r"[^஀-௿A-Za-z]", "", text))
    length = media_duration(audio)
    if not (letters / 40 <= length <= letters / 5 + 3):
        audio.unlink(missing_ok=True)
        raise RuntimeError(f"{what}: {length:.1f}s of audio for {letters} letters — retrying")


# --------------------------------------------------------------------------- Azure (free F0)
def _azure_request(text: str, rate: str, out_wav: Path) -> None:
    import requests
    from xml.sax.saxutils import escape

    url = f"https://{config.AZURE_SPEECH_REGION}.tts.speech.microsoft.com/cognitiveservices/v1"
    ssml = ("<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='ta-IN'>"
            f"<voice name='{config.AZURE_TTS_VOICE}'><prosody rate='{rate}'>{escape(text)}"
            "</prosody></voice></speak>")
    resp = requests.post(url, data=ssml.encode("utf-8"), timeout=90, headers={
        "Ocp-Apim-Subscription-Key": config.AZURE_SPEECH_KEY,
        "Content-Type": "application/ssml+xml",
        "X-Microsoft-OutputFormat": "riff-24khz-16bit-mono-pcm",
        "User-Agent": "thirukkural-shorts"})
    if 400 <= resp.status_code < 500 and resp.status_code != 429:
        raise NonRetryableError(f"Azure Speech HTTP {resp.status_code}: {resp.text[:300]}")
    resp.raise_for_status()
    if len(resp.content) < 2000:
        raise RuntimeError("Azure Speech returned no audio")
    out_wav.write_bytes(resp.content)


# --------------------------------------------------------------------------- one segment
def _synth_segment(seg: dict, work_dir: Path, provider: str) -> tuple[Path, list[dict]]:
    """Synthesise one segment, reusing the cached audio if text/voice/delivery are unchanged."""
    key = seg["key"]
    meta_path = work_dir / f"seg_{key}.{provider}.json"
    if provider == "gemini":
        turns, voices = _gemini_turns(seg)
        audio = work_dir / f"seg_{key}.gemini.wav"
        signature = {"turns": turns, "voices": voices}  # any Gemini TTS model's take is reusable
    elif provider == "azure":
        spoken = fix_pronunciation(seg["speak"], "azure")
        audio = work_dir / f"seg_{key}.azure.wav"
        signature = {"text": spoken, "rate": seg["rate"], "voice": config.AZURE_TTS_VOICE}
    else:
        spoken = fix_pronunciation(seg["speak"], "edge")
        audio = work_dir / f"seg_{key}.mp3"
        signature = {"text": spoken, "rate": seg["rate"], "voice": config.TTS_VOICE}
    meta = read_json(meta_path, {})
    saved = {k: v for k, v in (meta.get("signature") or {}).items() if not (provider == "gemini" and k == "model")}
    if audio.exists() and saved == signature:  # (older Gemini takes stored the model; any model is fine)
        return audio, meta["boundaries"]
    boundaries: list[dict] = []  # Gemini/Azure: no timing marks, captions spread by length
    model = None
    if provider == "gemini":
        problems = []
        for model in gemini_tts_models():
            def once(m=model):
                _gemini_request(turns, voices, audio, m)
                _check_length(audio, " ".join(t["text"] for t in turns), f"Gemini TTS '{key}'")
            try:
                retry(once, what=f"Gemini TTS '{key}' ({model})")
                break
            except GeminiModelUnavailable as exc:
                _gemini_unavailable.add(model)
                problems.append(str(exc)[:160])
                log.warning("%s — trying the next Gemini TTS model", str(exc)[:200])
        else:
            raise NonRetryableError("Every Gemini TTS model is unavailable today: " + " | ".join(problems)
                                    if problems else "No Gemini TTS model is configured")
        log.info("Gemini TTS '%s' (%s): %s", key, model,
                 " | ".join(f"{t['speaker']}: {t['text']}" for t in turns))
    elif provider == "azure":
        retry(_azure_request, spoken, seg["rate"], audio, what=f"Azure Speech '{key}'")
    else:
        boundaries = retry(lambda: asyncio.run(_synth_async(spoken, seg["rate"], audio)),
                           what=f"edge-tts '{key}'")
    write_json_atomic(meta_path, {"signature": signature, "boundaries": boundaries, "model": model})
    return audio, boundaries


def _decode_with_pause(src: Path, wav: Path, trim: bool = False) -> None:
    """Decode to mono PCM with TTS_SEGMENT_GAP of silence after it (trim: cut the silence the
    engine left at both ends first, so every part gets the same gap)."""
    cut = ("silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.05,areverse,"
           "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.08,areverse,"
           if trim else "")
    run_cmd([config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", "-i", src,
             "-af", f"{cut}apad=pad_dur={config.TTS_SEGMENT_GAP}", "-ar", config.TTS_SAMPLE_RATE,
             "-ac", 1, "-c:a", "pcm_s16le", wav], f"decode {src.name}")


def _synthesize_all(kural: dict, script: dict, work_dir: Path, fast: bool,
                    provider: str = "edge") -> dict:
    segments = build_segments(kural, script, fast)
    voice_path = work_dir / "voice.wav"
    lead_frames = int(config.VOICE_LEAD_IN * config.TTS_SAMPLE_RATE)
    cursor = lead_frames / config.TTS_SAMPLE_RATE
    with wave.open(str(voice_path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(config.TTS_SAMPLE_RATE)
        out.writeframes(b"\x00\x00" * lead_frames)  # short silence so the 0.0 s chime can ring
        for seg in segments:
            src, seg["boundaries"] = _synth_segment(seg, work_dir, provider)
            wav_path = work_dir / f"seg_{seg['key']}.wav"
            _decode_with_pause(src, wav_path, trim=provider != "edge")
            with wave.open(str(wav_path), "rb") as src:
                frames = src.readframes(src.getnframes())
                length = src.getnframes() / src.getframerate()
            out.writeframes(frames)
            seg["start"] = round(cursor, 3)
            seg["end"] = round(cursor + length, 3)
            seg["speech_end"] = round(seg["end"] - config.TTS_SEGMENT_GAP, 3)
            cursor += length
            wav_path.unlink(missing_ok=True)
    return {"voice": voice_path.name, "duration": round(cursor, 3),
            "source": provider_signature(provider)["source"], "provider": provider,
            "fast": fast, "segments": segments}


MAX_TEMPO = 1.12  # a finished voice may be sped up this much (pitch kept) to fit the Short


def _speed_up(timings: dict, work_dir: Path, factor: float) -> dict:
    """Speed voice.wav up by `factor` (atempo keeps the pitch) and scale every timing."""
    voice = work_dir / timings["voice"]
    faster = voice.with_name("voice.tempo.wav")
    run_cmd([config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", "-i", voice,
             "-af", f"atempo={factor:.4f}", "-c:a", "pcm_s16le", faster], "speed up voice")
    os.replace(faster, voice)
    for seg in timings["segments"]:
        for k in ("start", "end", "speech_end"):
            seg[k] = round(seg[k] / factor, 3)
        for b in seg.get("boundaries", []):
            b["offset"], b["duration"] = round(b["offset"] / factor, 3), round(b["duration"] / factor, 3)
    old = timings["duration"]
    timings["duration"] = round(media_duration(voice), 3)
    timings["tempo"] = round(factor, 4)
    log.info("Voice was %.1fs — sped up %.0f%% to %.1fs (no new TTS requests)", old,
             (factor - 1) * 100, timings["duration"])
    return timings


def synthesize_voice(kural: dict, script: dict, work_dir: Path) -> dict:
    """Create voice.wav + timings.json (your recording if present, else the TTS chain)."""
    work_dir.mkdir(parents=True, exist_ok=True)
    override = find_voice_override(kural["number"])
    if override:
        timings = align_voice_override(kural, script, override, work_dir)
        timings["source_sig"] = audio_source_signature(kural["number"])
    else:
        vmin, vmax = voice_limits(script)
        chain = provider_chain()

        def synth(fast: bool) -> dict:
            nonlocal chain
            while True:
                try:
                    return _synthesize_all(kural, script, work_dir, fast, chain[0])
                except Exception as exc:  # noqa: BLE001 — any provider problem → the next one
                    if len(chain) == 1:
                        raise
                    log.warning("%s TTS failed (%s) — the whole voice falls back to %s",
                                chain[0], exc, chain[1])
                    chain = chain[1:]

        timings = synth(fast=False)
        if timings["duration"] > vmax and timings["provider"] != "edge":
            # Quota-limited engines: tighten the finished voice instead of asking again.
            factor = timings["duration"] / (vmax - 0.3)
            if factor <= MAX_TEMPO:
                timings = _speed_up(timings, work_dir, factor)
        if timings["duration"] > vmax:
            log.warning("Voice is %.1fs (> %.0fs) — re-synthesising at faster rate",
                        timings["duration"], vmax)
            timings = synth(fast=True)
        duration = timings["duration"]
        if duration > vmax:
            raise ScriptLengthError(f"Voice is {duration:.1f}s even at fast rate", duration)
        if duration < vmin:
            raise ScriptLengthError(f"Voice is only {duration:.1f}s", duration)
        # The engine actually used: a fallback voice is redone once the preferred one works.
        timings["source_sig"] = provider_signature(timings["provider"])
    write_json_atomic(work_dir / "timings.json", timings)
    log.info("Voice ready (%s): %.1fs across %d parts", timings["source"], timings["duration"],
             len(timings["segments"]))
    return timings


def tts_test(kural: dict, script: dict, out_wav: Path) -> dict:
    """--test-tts: ONLY the Gemini voice for this script → out_wav (no video, no fallback).

    The parts are cached in the Kural's temp folder, so a later render reuses them (no extra
    requests). Writes out_wav.with_suffix('.txt') with exactly what was sent to Gemini."""
    if not config.GEMINI_API_KEY:
        raise NonRetryableError("GEMINI_API_KEY is missing in .env" + config.ENV_HINT)
    work_dir = config.kural_temp_dir(kural["number"])
    work_dir.mkdir(parents=True, exist_ok=True)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    report = [f"Gemini TTS test — model {config.GEMINI_TTS_MODEL}, backups "
              f"{', '.join(config.GEMINI_TTS_BACKUP_MODELS) or 'none'} (api {config.GEMINI_TTS_API_VERSION})",
              f"Voices: Narrator={config.GEMINI_TTS_NARRATOR_VOICE}, VeluThatha={config.GEMINI_TTS_THATHA_VOICE}",
              "Each line: speaker [style] → the exact text spoken (nothing else is spoken).", ""]
    pieces, turns_all = [], []
    for seg in build_segments(kural, script):
        src, _ = _synth_segment(seg, work_dir, "gemini")
        piece = work_dir / f"_tts_test_{seg['key']}.wav"
        _decode_with_pause(src, piece, trim=True)
        pieces.append(piece)
        turns, voices = _gemini_turns(seg)
        turns_all += turns
        report.append(f"[{seg['key']}]  ({media_duration(piece):.1f}s)")
        report += [f"  {t['speaker']} ({voices[t['speaker']]}) [{t['style']}] → {t['text']}" for t in turns]
    lead = int(config.VOICE_LEAD_IN * config.TTS_SAMPLE_RATE)
    with wave.open(str(out_wav), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(config.TTS_SAMPLE_RATE)
        out.writeframes(b"\x00\x00" * lead)
        for piece in pieces:
            with wave.open(str(piece), "rb") as src:
                out.writeframes(src.readframes(src.getnframes()))
            piece.unlink(missing_ok=True)
    duration = media_duration(out_wav)
    tags = [t["text"] for t in turns_all if re.search(r"^[^\"“]{1,40}[:：]", t["text"])]
    report += ["", f"Total: {duration:.1f}s",
               "Speaker tags spoken: " + ("NONE (good)" if not tags else f"YES — {tags}")]
    out_wav.with_suffix(".txt").write_text("\n".join(report), encoding="utf-8-sig")
    return {"duration": duration, "turns": turns_all, "speaker_tags_spoken": tags,
            "report": out_wav.with_suffix(".txt")}


# --------------------------------------------------------------------------- caption timing
def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?।])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def _phrases(sentence: str) -> list[str]:
    """Split at commas (natural breath breaks), keeping the comma on its phrase."""
    return [p.strip() for p in re.split(r"(?<=[,;:])\s+", sentence.strip()) if p.strip()]


def _best_partition(words: list[str], groups: int, max_words: int) -> list[str] | None:
    """Split words into `groups` runs (≤ max_words each) with the most even character length."""
    from itertools import combinations

    best, best_cost = None, None
    for cuts in combinations(range(1, len(words)), groups - 1):
        bounds = (0, *cuts, len(words))
        runs = [words[a:b] for a, b in zip(bounds, bounds[1:])]
        if any(len(r) > max_words for r in runs):
            continue
        lengths = [len(" ".join(r)) for r in runs]
        cost = (sum(len(r) == 1 for r in runs), max(lengths))
        if best_cost is None or cost < best_cost:
            best, best_cost = [" ".join(r) for r in runs], cost
    return best


# --------------------------------------------------------------------------- pixel widths
PX_SAFETY = 1.04  # Pillow has no Tamil shaping engine here: keep a small margin
_SCALE: float | None = None
_WIDTH_SHRINK = 0  # px taken off the caption width after a failed bounds check
_KURAL_SHRINK = 0  # px taken off the Kural width after a failed bounds check
CALIBRATION_TEXT = "கற்றதனால் ஆய பயனென்கொல் வாலறிவன் நற்றாள் தொழாஅர் கூட்டம் சொல்றார் பேசுறான்"


@lru_cache(maxsize=32)
def _pil_font(size: int):
    from PIL import ImageFont

    return ImageFont.truetype(str(config.FONT_FILE), size)


def _libass_scale() -> float:
    """libass draws an ASS font size larger than Pillow's em size: measure the ratio once."""
    global _SCALE
    if _SCALE is None:
        _SCALE = 1.0
        try:
            config.TEMP_DIR.mkdir(parents=True, exist_ok=True)
            measured = _measure_text_width(CALIBRATION_TEXT, config.TEMP_DIR)
            pil = _pil_font(100).getlength(CALIBRATION_TEXT)
            if measured and pil:
                _SCALE = measured / pil
        except Exception as exc:  # noqa: BLE001
            log.warning("Caption width calibration failed (%s) — using Pillow widths as-is", exc)
        log.debug("Caption width calibration: libass/Pillow = %.3f", _SCALE)
    return _SCALE


def text_px(text: str, size: float, outline: float = 0.0, exact_above: float | None = None) -> float:
    """Rendered width of one line in pixels (plus outline on both sides).

    Pillow estimate (calibrated); if it comes out above `exact_above` px, the line is measured
    exactly with libass instead (cached), so lines near the limit are judged precisely."""
    est = _pil_font(int(round(size))).getlength(text) * _libass_scale() * PX_SAFETY + 2 * outline
    if exact_above is not None and est > exact_above:
        exact = _exact_px100(text)
        if exact:
            return exact * size / 100 + 2 * outline
    return est


def _caption_width() -> float:
    return config.CAPTION_MAX_WIDTH - _WIDTH_SHRINK


def _best_lines(words: list[str], size: float, outline: float) -> tuple[float, list[str]]:
    """The most balanced 2-line split of `words` → (widest line px, lines)."""
    best = None
    near = 0.8 * _caption_width()
    for i in range(1, len(words)):
        lines = [" ".join(words[:i]), " ".join(words[i:])]
        widest = max(text_px(l, size, outline, near) for l in lines)
        if best is None or widest < best[0]:
            best = (widest, lines)
    return best


def caption_lines(text: str, size: float) -> list[str] | None:
    """1 line if it fits, else the most balanced 2 lines that fit, else None."""
    maxw, outline = _caption_width(), config.SUB_OUTLINE
    if text_px(text, size, outline, 0.8 * maxw) <= maxw:
        return [text]
    words = text.split()
    if config.CAPTION_MAX_LINES < 2 or len(words) < 2:
        return None
    widest, lines = _best_lines(words, size, outline)
    return lines if widest <= maxw else None


def _fit_chunks(chunks: list[str], size: float, max_words: int) -> list[str]:
    """Split any chunk that can't fit in 2 lines of the width limit (a lone word stays)."""
    out: list[str] = []
    for chunk in chunks:
        words = chunk.split()
        if len(words) < 2 or caption_lines(chunk, size):
            out.append(chunk)
            continue
        halves = _best_partition(words, 2, max_words) or [" ".join(words[: len(words) // 2]),
                                                          " ".join(words[len(words) // 2:])]
        out += _fit_chunks(halves, size, max_words)
    return out


def _part_font(key: str) -> int:
    return config.SUB_FINAL_FONT_SIZE if key in FINAL_PARTS else config.SUB_FONT_SIZE


def _chunk_words(sentence: str, max_chars: int, max_words: int | None = None,
                 size: float | None = None) -> list[str]:
    """Punchy 2-4 word chunks: split at commas first, then evenly; no lone words if avoidable;
    every chunk fits in ≤ 2 lines of ≤ CAPTION_MAX_WIDTH px."""
    max_words = max_words or config.MAX_CAPTION_WORDS
    chunks: list[str] = []
    for phrase in _phrases(sentence):
        words = phrase.split()
        if len(words) <= max_words and len(phrase) <= max_chars:
            chunks.append(phrase)
            continue
        groups = max(math.ceil(len(words) / max_words), math.ceil(len(phrase) / max_chars), 2)
        while groups <= len(words):
            runs = _best_partition(words, groups, max_words)
            if runs and all(len(r) <= max_chars for r in runs):
                chunks += runs
                break
            groups += 1
        else:
            chunks += words
    merged: list[str] = []
    for chunk in chunks:  # fold a lone word into its neighbour when that still fits
        if merged and (len(chunk.split()) == 1 or len(merged[-1].split()) == 1):
            joined = f"{merged[-1]} {chunk}"
            if len(joined.split()) <= max_words and len(joined) <= max_chars:
                merged[-1] = joined
                continue
        merged.append(chunk)
    return _fit_chunks(merged, size or config.SUB_FONT_SIZE, max_words)


def _proportional(items: list[str], start: float, end: float) -> list[tuple[float, float]]:
    weights = [max(len(i.replace(" ", "")), 1) for i in items]
    total, spans, t = sum(weights), [], start
    for w in weights:
        span = (end - start) * w / total
        spans.append((t, t + span))
        t += span
    return spans


def caption_text(seg: dict) -> str:
    """What the captions show for a segment: never a "Name:" speaker tag (older timings.json
    files may still hold one)."""
    return seg["text"] if seg["key"] == "kural" else split_dialogue(seg["text"])["display"]


def _word_spans(seg: dict) -> list[list[float]] | None:
    """Exact [start, end] per caption word (from align.py, relative to the segment start), or
    None when the voice wasn't word-timed (then everything is spread by length)."""
    ws = seg.get("words")
    return ws if ws and len(ws) == len(caption_text(seg).split()) else None


def _sentence_spans(seg: dict) -> list[tuple[str, float, float]]:
    """(sentence, start, end) relative to the segment start."""
    sentences = _split_sentences(caption_text(seg))
    speech_len = seg["speech_end"] - seg["start"]
    ws = _word_spans(seg)
    if ws:
        out, i = [], 0
        for sentence in sentences:
            n = len(sentence.split())
            out.append((sentence, ws[i][0], ws[i + n - 1][1]))
            i += n
        return out
    sb = [b for b in seg.get("boundaries", []) if b["type"] == "SentenceBoundary"]
    if sb and len(sb) == len(sentences):
        spans = [(b["offset"], min(b["offset"] + b["duration"], speech_len)) for b in sb]
    else:
        spans = _proportional(sentences, 0.0, speech_len)
    return [(t, a, b) for t, (a, b) in zip(sentences, spans)]


def _piece_spans(seg: dict) -> list[tuple[str, float, float, list | None, bool]]:
    """Caption chunks (text, start, end, exact word spans or None, first of its sentence),
    relative to the segment start: word-timed when possible, else spread by length."""
    ws, out, i = _word_spans(seg), [], 0
    for sentence, s0, s1 in _sentence_spans(seg):
        pieces = _chunk_words(sentence, config.MAX_CAPTION_CHARS, size=_part_font(seg["key"]))
        if ws:
            for k, piece in enumerate(pieces):
                n = len(piece.split())
                out.append((piece, ws[i][0], ws[i + n - 1][1], ws[i:i + n], k == 0))
                i += n
        else:
            out += [(piece, c0, c1, None, k == 0)
                    for k, (piece, (c0, c1)) in enumerate(zip(pieces, _proportional(pieces, s0, s1)))]
    return out


def speech_beats(seg: dict) -> list[tuple[float, bool]]:
    """Absolute times where a caption phrase starts in this segment, and whether it also
    starts a sentence — natural places for a picture cut or a punch-in."""
    return [(round(seg["start"] + c0, 3), first) for _, c0, _, _, first in _piece_spans(seg)]


def _timed_chunks(seg: dict) -> list[tuple[float, float, str, float]]:
    """Return (start, end, text, speech_end) caption chunks in absolute seconds for one segment.

    start is CAPTION_LEAD early; end may be stretched to close gaps; speech_end is when the
    chunk's words have been heard (used for the gold active word)."""
    chunks: list[tuple[float, float, str]] = []
    word_times = []
    for piece, c0, c1, ws, _ in _piece_spans(seg):
        chunks.append((seg["start"] + c0, seg["start"] + c1, piece))
        word_times.append([[seg["start"] + a, seg["start"] + b] for a, b in ws] if ws else None)

    # Lead the audio slightly; close small gaps so captions don't flicker; hold the last one.
    lead = config.CAPTION_LEAD
    fixed = []
    for i, (c0, c1, text) in enumerate(chunks):
        spoken_end = c1
        if i + 1 < len(chunks):
            nxt = chunks[i + 1][0]
            c1 = (nxt if nxt - c1 < 0.6 else c1) - lead
        else:
            c1 = min(seg["speech_end"] + 0.25, seg["end"])
        start = max(c0 - lead, 0.0)
        fixed.append((start, max(c1, start + 0.3), text, spoken_end, word_times[i]))
    return fixed


def _markup(words: list[str], break_at: int | None, active_idx: int | None, active: str) -> str:
    """Caption text with an optional gold word and an optional line break after word break_at."""
    out = ""
    for k, word in enumerate(words):
        text = _ass_text(word)
        if k == active_idx:
            text = f"{{\\1c{active}}}{text}{{\\1c&HFFFFFF&}}"
        if k:
            out += "\\N" if k == break_at else " "
        out += text
    return out


def _chunk_layout(text: str, size: float) -> tuple[int | None, str]:
    """(line-break index or None, extra size tag) for one caption chunk."""
    lines = caption_lines(text, size)
    if lines and len(lines) == 2:
        return len(lines[0].split()), ""
    if lines:
        return None, ""
    # a single word wider than the limit (rare): shrink just this caption to fit
    fit = size * _caption_width() / max(text_px(text, size, config.SUB_OUTLINE), 1)
    return None, f"\\fs{int(fit)}"


def _active_word_events(c0: float, c1: float, speech_end: float, text: str, active: str,
                        size: float, word_times: list | None = None) -> list[tuple[float, float, str, str]]:
    """One caption chunk → events (start, end, text, size tag) where the word being spoken is
    gold and the rest white. word_times: exact [start, end] per word (absolute), if known."""
    words = text.split()
    break_at, fs = _chunk_layout(text, size)
    if len(words) < 2:
        return [(c0, c1, _markup(words, None, 0, active), fs)]
    if word_times and len(word_times) == len(words):
        # gold lands exactly as each word is heard (a hair early, like the captions)
        spans = [(max(c0, a - config.CAPTION_LEAD), b) for a, b in word_times]
        spans[0] = (c0, spans[0][1])
    else:
        # the words are heard from c0 + lead to speech_end; highlight leads by the same amount
        spans = _proportional(words, c0, max(speech_end - config.CAPTION_LEAD, c0 + 0.2))
    events = []
    for j, (w0, _) in enumerate(spans):
        end = spans[j + 1][0] if j + 1 < len(spans) else c1
        events.append((w0, max(end, w0 + 0.05), _markup(words, break_at, j, active), fs))
    return events


# --------------------------------------------------------------------------- ASS helpers
def _ass_time(seconds: float) -> str:
    cs = max(int(round(seconds * 100)), 0)
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, cs = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _ass_colour(hex_rgb: str, alpha: int = 0) -> str:
    """'#RRGGBB' → ASS '&HAABBGGRR'."""
    h = hex_rgb.lstrip("#")
    return f"&H{alpha:02X}{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def _ass_alpha(opacity: float) -> str:
    return f"&H{round(255 * (1 - opacity)):02X}&"


def _ass_text(text: str) -> str:
    return text.replace("{", "(").replace("}", ")").replace("\\", "").replace("\n", "\\N")


def _rounded_rect(w: int, h: int, r: int) -> str:
    """ASS vector drawing of a w×h rectangle with rounded corners."""
    return (f"m {r} 0 l {w - r} 0 b {w} 0 {w} 0 {w} {r} l {w} {h - r} b {w} {h} {w} {h} {w - r} {h} "
            f"l {r} {h} b 0 {h} 0 {h} 0 {h - r} l 0 {r} b 0 0 0 0 {r} 0")


def _measure_text_width(text: str, work_dir: Path, size: int = 100) -> int | None:
    """Render `text` with libass on a wide black canvas and read its pixel width (bbox)."""
    probe = work_dir / "_measure.ass"
    probe.write_text("\n".join([
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 4000", "PlayResY: 1920", "WrapStyle: 2", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: M,{config.SUB_FONT_NAME},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,"
        "-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1", "",
        "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        f"Dialogue: 0,0:00:00.00,0:00:01.00,M,,0,0,0,,{_ass_text(text)}", "",
    ]), encoding="utf-8-sig")
    vf = f"subtitles=filename='{ffmpeg_filter_path(probe)}'"
    if config.FONTS_DIR.is_dir():
        vf += f":fontsdir='{ffmpeg_filter_path(config.FONTS_DIR)}'"
    try:
        proc = run_cmd([config.FFMPEG_BIN, "-hide_banner", "-f", "lavfi",
                        "-i", "color=c=black:s=4000x1920:d=0.1", "-vf", vf + ",bbox",
                        "-frames:v", 1, "-f", "null", "-"], "measure text")
        match = re.search(r"\bw:(\d+)", proc.stderr)
        return int(match.group(1)) if match else None
    except RuntimeError as exc:
        log.debug("Text measurement failed: %s", exc)
        return None
    finally:
        probe.unlink(missing_ok=True)


@lru_cache(maxsize=64)
def _exact_px100(text: str) -> float | None:
    """Exact libass width of `text` at size 100 (no outline); widths scale linearly."""
    config.TEMP_DIR.mkdir(parents=True, exist_ok=True)
    return _measure_text_width(text, config.TEMP_DIR)


def _kural_px(text: str, size: float, condense: int = 100, outline: float = 3) -> float:
    exact = _exact_px100(text)
    base = exact * size / 100 if exact else text_px(text, size)
    return base * condense / 100 + 2 * outline


def _kural_layout(kural: dict) -> tuple[list[str], int, int, float]:
    """The Kural as Line 1 / Line 2 (measured exactly with libass), never re-wrapped:

    1. KURAL_FONT_SIZE down to KURAL_MIN_FONT (60 → 50 pt) until both lines fit KURAL_MAX_WIDTH;
    2. a very long line: condense to KURAL_CONDENSE % and go down to KURAL_HARD_MIN_FONT;
    3. only then wrap the too-wide line at its most balanced word boundary.

    Returns (display lines, font size, horizontal scale %, widest line px)."""
    maxw = config.KURAL_MAX_WIDTH - _KURAL_SHRINK
    raw = verse_lines(kural)
    for size in range(config.KURAL_FONT_SIZE, config.KURAL_MIN_FONT - 1, -1):
        widest = max(_kural_px(l, size) for l in raw)
        if widest <= maxw:
            return raw, size, 100, widest
    cond = config.KURAL_CONDENSE
    # a longer verse (3+ lines) keeps its own line breaks: it may go smaller before any wrap
    hard_min = config.KURAL_HARD_MIN_FONT if len(raw) <= 2 else config.VERSE_HARD_MIN_FONT
    for size in range(config.KURAL_MIN_FONT, hard_min - 1, -1):
        widest = max(_kural_px(l, size, cond) for l in raw)
        if widest <= maxw:
            log.info("Kural line is long — %dpt, letters condensed to %d%%, still %d lines", size, cond, len(raw))
            return raw, size, cond, widest
    size, lines = config.KURAL_MIN_FONT, []
    for line in raw:
        words = line.split()
        if _kural_px(line, size) <= maxw or len(words) < 2:
            lines.append(line)
            continue
        best = min(range(1, len(words)), key=lambda i: max(_kural_px(" ".join(words[:i]), size),
                                                          _kural_px(" ".join(words[i:]), size)))
        lines += [" ".join(words[:best]), " ".join(words[best:])]
    log.warning("Kural line too wide even at %dpt condensed — wrapped at a word boundary",
                config.KURAL_HARD_MIN_FONT)
    return lines, size, 100, max(_kural_px(l, size) for l in lines)


# --------------------------------------------------------------------------- bounds check
def verify_caption_bounds(ass_path: Path, duration: float, fps: float = 5.0) -> dict:
    """Render the header, the Kural and the captions ALONE through libass (black canvas,
    outlines made white so they count) and return each group's real pixel bounds."""
    text = ass_path.read_text(encoding="utf-8-sig")
    groups = {"header": ("Badge",), "kural": ("Kural",), "captions": ("Body", "Closing")}
    dark_outline = _ass_colour("#101010")
    result: dict = {}
    for name, styles in groups.items():
        kept = []
        for line in text.splitlines():
            if line.startswith("Dialogue:") and line.split(",", 4)[3] not in styles:
                continue
            if line.startswith("Style:"):
                line = line.replace(dark_outline, _ass_colour("#FFFFFF"))
            kept.append(line)
        probe = ass_path.with_name(f"_bounds_{name}.ass")
        probe.write_text("\n".join(kept), encoding="utf-8-sig")
        vf = f"subtitles=filename='{ffmpeg_filter_path(probe)}'"
        if config.FONTS_DIR.is_dir():
            vf += f":fontsdir='{ffmpeg_filter_path(config.FONTS_DIR)}'"
        try:
            proc = run_cmd([config.FFMPEG_BIN, "-hide_banner", "-f", "lavfi", "-i",
                            f"color=c=black:s={config.VIDEO_W}x{config.VIDEO_H}:r={fps}:d={duration:.2f}",
                            "-vf", vf + ",bbox=min_val=40", "-f", "null", "-"], f"bounds {name}")
        finally:
            probe.unlink(missing_ok=True)
        boxes = [tuple(map(int, m)) for m in
                 re.findall(r"x1:(\d+) x2:(\d+) y1:(\d+) y2:(\d+)", proc.stderr)]
        if boxes:
            result[name] = {"x1": min(b[0] for b in boxes), "x2": max(b[1] for b in boxes),
                            "y1": min(b[2] for b in boxes), "y2": max(b[3] for b in boxes),
                            "frames": len(boxes)}
    return result


def bounds_problems(bounds: dict) -> tuple[list[str], dict[str, int]]:
    """(problems, horizontal overflow px per group) for the safe-zone rules."""
    W, H = config.VIDEO_W, config.VIDEO_H
    limits = {"captions": ((W - config.CAPTION_MAX_WIDTH) / 2, (W + config.CAPTION_MAX_WIDTH) / 2),
              "kural": ((W - config.KURAL_MAX_WIDTH) / 2, (W + config.KURAL_MAX_WIDTH) / 2),
              "header": (40, W - 40)}
    problems, worst = [], {}
    for name, (lo, hi) in limits.items():
        b = bounds.get(name)
        if not b:
            continue
        over = max(lo - b["x1"], b["x2"] - hi, 0)
        if over > 1:
            problems.append(f"{name} spans x {b['x1']}-{b['x2']} (allowed {lo:.0f}-{hi:.0f})")
            worst[name] = int(over)
    cap = bounds.get("captions")
    if cap and cap["y2"] > H - config.SUB_MARGIN_V + 24:
        problems.append(f"captions reach y {cap['y2']} (bottom limit {H - config.SUB_MARGIN_V})")
    head = bounds.get("header")
    if head and head["y1"] < config.HEADER_Y - 8:
        problems.append(f"header starts at y {head['y1']} (top limit {config.HEADER_Y})")
    return problems, worst


# --------------------------------------------------------------------------- headline
_PUNCT = re.compile(r"[\s.,!?;:'\"“”‘’()\-–—…]+")


def headline_specs(kural: dict, timings: dict) -> list[dict]:
    """Every pop-up word: kural["headline_pops"] (a list, e.g. 3-4 words across the episode)
    or the single kural["headline"]. Overlapping pops are dropped."""
    if not config.HEADLINE:
        return []
    style = kural.get("headline_style") or {}
    out: list[dict] = []
    for spec in kural.get("headline_pops") or ([kural["headline"]] if kural.get("headline") else []):
        head = headline_spec({"headline": {**style, **spec} if isinstance(spec, dict) else spec},
                             timings)
        if head and (not out or head["start"] >= out[-1]["end"]):
            out.append(head)
        elif head:
            log.warning("Headline %r overlaps %r — skipped", head["text"], out[-1]["text"])
    for prev, nxt in zip(out, out[1:]):
        prev["end"] = min(prev["end"], nxt["start"] - 0.05)
    return out


def headlines_of(timings: dict) -> list[dict]:
    """The pop-up words saved in timings.json (new list form, or the older single one)."""
    if timings.get("headlines"):
        return timings["headlines"]
    return [timings["headline"]] if timings.get("headline") else []


def headline_spec(kural: dict, timings: dict) -> dict | None:
    """Where and when the big headline word appears, or None.

    kural["headline"] (copied from the script) is a string or {"text", "part", "colour",
    "word", "y", "size"}; part defaults to the hook; "word" = the spoken word to land on when
    it differs from the text shown (யார்? ↔ யாரு). It lands exactly as that word is heard
    (word timing), or at the matching share of the line when the voice wasn't word-timed."""
    spec = kural.get("headline")
    if not config.HEADLINE or not spec:
        return None
    if isinstance(spec, str):
        spec = {"text": spec}
    text = " ".join(str(spec.get("text", "")).split())
    part = spec.get("part") or "hook_line"
    seg = next((s for s in timings["segments"] if s["key"] == part), None)
    if not text or seg is None:
        log.warning("Headline %r skipped: no %s part", text, part)
        return None
    tokens = [_PUNCT.sub("", t) for t in caption_text(seg).split()]
    first = _PUNCT.sub("", (spec.get("word") or text).split()[0])
    idx = next((i for i, t in enumerate(tokens) if t == first), None)
    if idx is None:
        idx = next((i for i, t in enumerate(tokens) if first and (first in t or t in first) and t), 0)
    ws = _word_spans(seg)
    if ws:
        at = seg["start"] + ws[idx][0]
    else:
        share = len(" ".join(tokens[:idx])) / max(len(" ".join(tokens)), 1)
        at = seg["start"] + share * (seg["speech_end"] - seg["start"])
    start = max(seg["start"], at - 0.05)
    end = min(seg["end"], start + config.HEADLINE_MAX_SECONDS)
    if end - start < 0.8:
        end = start + 0.8
    head = {"text": text, "part": part, "start": round(start, 3), "end": round(end, 3),
            "colour": spec.get("colour") or config.HEADLINE_COLOR_HEX}
    for key in ("y", "size"):
        if spec.get(key):
            head[key] = int(spec[key])
    return head


# --------------------------------------------------------------------------- ASS builder
def build_ass(kural: dict, timings: dict, out_path: Path) -> Path:
    """Write the .ass subtitle file, check its real pixel bounds, and tighten + rebuild if
    anything spills out of the safe zone (up to 3 tries). Bounds go to caption_bounds.json."""
    global _WIDTH_SHRINK, _KURAL_SHRINK
    _WIDTH_SHRINK = _KURAL_SHRINK = 0
    from align import add_word_timings

    # exact word timing for voices without it (once per voice; saved in timings.json)
    changed = add_word_timings(timings, Path(out_path).parent, caption_text)
    heads = headline_specs(kural, timings)  # the renderer plays a soft hit at each start
    if heads != headlines_of(timings) or "headline" in timings:
        timings.pop("headline", None)
        if heads:
            timings["headlines"] = heads
            for head in heads:
                log.info("Headline: %s at %.2fs (%s)", head["text"], head["start"], head["part"])
        else:
            timings.pop("headlines", None)
        changed = True
    if changed:
        write_json_atomic(Path(out_path).parent / "timings.json", timings)
    video_end = timings["duration"] + config.TAIL_SECONDS
    for attempt in range(1, 4):
        _write_ass(kural, timings, out_path)
        try:
            bounds = verify_caption_bounds(out_path, video_end)
        except Exception as exc:  # noqa: BLE001 — the check must never block a render
            log.warning("Caption bounds check could not run (%s)", exc)
            return out_path
        problems, worst = bounds_problems(bounds)
        write_json_atomic(out_path.with_name("caption_bounds.json"),
                          {"bounds": bounds, "problems": problems, "shrink_px": _WIDTH_SHRINK,
                           "kural_shrink_px": _KURAL_SHRINK,
                           "safe_zone_mode": config.SAFE_ZONE_MODE})
        if not problems:
            cap = bounds.get("captions", {})
            log.info("Caption bounds OK (%s): captions x %s-%s, nothing clipped",
                     config.SAFE_ZONE_MODE, cap.get("x1"), cap.get("x2"))
            return out_path
        log.warning("Caption bounds check %d/3: %s — tightening the layout", attempt,
                    "; ".join(problems))
        _WIDTH_SHRINK += 2 * worst.get("captions", 0) + (16 if "captions" in worst else 0)
        _KURAL_SHRINK += 2 * worst.get("kural", 0) + (16 if "kural" in worst else 0)
    log.error("Captions still outside the safe zone after 3 tries — see caption_bounds.json")
    return out_path


def _write_ass(kural: dict, timings: dict, out_path: Path) -> Path:
    """Write the .ass subtitle file for the whole video."""
    gold = _ass_colour(config.KURAL_COLOR_HEX)
    white = _ass_colour("#FFFFFF")
    outline = _ass_colour("#101010")
    shadow = _ass_colour("#000000", 0x80)
    black = _ass_colour("#000000")
    font, mh, mv = config.SUB_FONT_NAME, config.SUB_MARGIN_H, config.SUB_MARGIN_V
    style_fmt = ("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
                 "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
                 "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding")

    def style(name, size, colour, align, margin_v, border=5.0, shadow_px=2, margin_h=mh, face=None):
        return (f"Style: {name},{face or font},{size},{colour},{white},{outline},{shadow},-1,0,0,0,"
                f"100,100,0,0,1,{border},{shadow_px},{align},{margin_h},{margin_h},{margin_v},1")

    styles = [
        style("Shape", 20, black, 7, 0, border=0, shadow_px=0, margin_h=0),
        style("Badge", 44, gold, 8, config.HEADER_Y, border=2.5, shadow_px=1, margin_h=40),
        style("Kural", config.KURAL_FONT_SIZE, gold, 5, 0, border=3, shadow_px=0, margin_h=40),
        style("Body", config.SUB_FONT_SIZE, white, 2, mv, border=config.SUB_OUTLINE, shadow_px=3),
        style("Closing", config.SUB_FINAL_FONT_SIZE, white, 2, mv, border=config.SUB_OUTLINE,
              shadow_px=3),
        style("Headline", config.HEADLINE_FONT_SIZE, _ass_colour(config.HEADLINE_COLOR_HEX), 5, 0,
              border=6, shadow_px=4, margin_h=40, face=config.HEADLINE_FONT_NAME),
    ]
    h = config.CAPTION_ACTIVE_HEX.lstrip("#")
    active = f"&H{h[4:6]}{h[2:4]}{h[0:2]}&".upper()  # ASS inline colour is &HBBGGRR&

    video_end = timings["duration"] + config.TAIL_SECONDS
    events: list[str] = []
    pop = "\\fscx94\\fscy94\\t(0,140,\\fscx100\\fscy100)"

    def event(start, end, style_name, text, tags="", layer=1):
        events.append(f"Dialogue: {layer},{_ass_time(start)},{_ass_time(end)},{style_name},,0,0,0,,"
                      f"{{{tags}}}{text}")

    # Header + soft feathered top scrim (stacked blurred translucent bands), visible on frame 1.
    for bottom in (config.HEADER_Y - 40, config.HEADER_Y + 50, config.HEADER_Y + 150):
        event(0, video_end, "Shape",
              f"m 0 0 l 1280 0 1280 {bottom + 200} 0 {bottom + 200}{{\\p0}}",
              tags=f"\\an7\\pos(-100,-200)\\p1\\1a{_ass_alpha(config.HEADER_SHADE_OPACITY)}"
                   f"\\blur40\\fad(0,300)", layer=0)
    badge = kural.get("badge") or f"திருக்குறள் #{kural['number']}"
    if kural.get("chapter") and not kural.get("badge"):
        badge += f" | {kural['chapter']}"
    badge_w = text_px(badge, 44, 2.5)
    badge_fs = f"\\fs{int(44 * (config.VIDEO_W - 100) / badge_w)}" if badge_w > config.VIDEO_W - 100 else ""
    event(0, video_end, "Badge", _ass_text(badge), tags=f"\\fad(0,300){badge_fs}")

    lines, kural_size, kural_scale, widest = _kural_layout(kural)
    for seg in timings["segments"]:
        key = seg["key"]
        if key == "kural":
            # Kural on screen from 0.0 s (frame 1) over a soft feathered full-width strip:
            # three stacked, heavily blurred translucent bands (no hard dark box).
            line_h = kural_size * config.KURAL_LINE_HEIGHT
            text_h = int(len(lines) * line_h + 2 * config.KURAL_CARD_PAD_Y)
            for extra, blur in ((160, 60), (70, 45), (0, 30)):
                band_h = text_h + extra
                event(0, seg["end"], "Shape", _rounded_rect(config.VIDEO_W + 400, band_h, 0) + "{\\p0}",
                      tags=f"\\an5\\pos({config.VIDEO_W // 2},{config.VIDEO_H // 2})\\p1"
                           f"\\1a{_ass_alpha(config.KURAL_STRIP_OPACITY)}\\blur{blur}\\fad(0,200)",
                      layer=0)
            event(0, seg["end"], "Kural", "\\N".join(_ass_text(l) for l in lines),
                  tags=f"\\q2\\fs{kural_size}\\fscx{kural_scale}\\fad(0,200)", layer=1)
        else:
            final = key in FINAL_PARTS
            style_name = "Closing" if final else "Body"
            size = _part_font(key)
            chunks = _timed_chunks(seg)
            for i, (c0, c1, text, spoken_end, word_times) in enumerate(chunks):
                last_final = final and i == len(chunks) - 1
                words = _active_word_events(c0, c1, spoken_end, text, active, size, word_times)
                for j, (w0, w1, shown, fs) in enumerate(words):
                    tags = "\\q2" + fs
                    if j == 0:
                        tags += f"\\fad(90,0){pop}"
                    if j == len(words) - 1 and not last_final:
                        tags += "\\fad(0,80)"
                    event(w0, w1, style_name, shown, tags=tags)
                if last_final:  # the takeaway lands all-gold and holds to the last frame
                    break_at, fs = _chunk_layout(text, size)
                    event(c1, video_end, style_name,
                          f"{{\\1c{active}}}" + _markup(text.split(), break_at, None, active),
                          tags=f"\\q2{fs}\\fscx104\\fscy104\\t(0,160,\\fscx100\\fscy100)")

    for head in (headlines_of(timings) if config.HEADLINE else []):
        # big gold word slams in (170% → 94% → 100%) with a soft glow behind it
        size = head.get("size") or config.HEADLINE_FONT_SIZE
        width = text_px(head["text"], size, 6)
        if width > config.VIDEO_W - 220:
            size = int(size * (config.VIDEO_W - 220) / width)
        h = head["colour"].lstrip("#")
        colour = f"&H{h[4:6]}{h[2:4]}{h[0:2]}&".upper()
        y = head.get("y") or config.HEADLINE_Y
        slam = (f"\\an5\\pos({config.VIDEO_W // 2},{y})\\fs{size}\\frz-2"
                f"\\fscx170\\fscy170\\t(0,160,\\fscx94\\fscy94)\\t(160,260,\\fscx100\\fscy100)"
                f"\\fad(90,260)")
        event(head["start"], head["end"], "Headline", _ass_text(head["text"]),
              tags=slam + f"\\1a&HFF&\\bord16\\blur14\\3c{colour}\\shad0", layer=2)
        event(head["start"], head["end"], "Headline", _ass_text(head["text"]),
              tags=slam + f"\\1c{colour}", layer=3)

    content = "\n".join([
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {config.VIDEO_W}",
        f"PlayResY: {config.VIDEO_H}",
        "WrapStyle: 2",  # never let libass re-wrap: line breaks are placed by measured width
        "ScaledBorderAndShadow: yes",
        "YCbCr Matrix: TV.709",
        "",
        "[V4+ Styles]",
        style_fmt,
        *styles,
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        *events,
        "",
    ])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(content, encoding="utf-8-sig")  # BOM helps libass detect UTF-8
    log.info("Subtitles written: %s (%d events, Kural on %d lines)", out_path.name, len(events),
             len(lines))
    return out_path
