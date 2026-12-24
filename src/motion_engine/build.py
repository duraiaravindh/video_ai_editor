"""--visuals motion: a ₹0 2D flat-vector Kadhai Paalam Short from motion/kural_<N>.json.

  1. disk check (stops under MIN_FREE_DISK_GB)
  2. voice: one Gemini TTS request per segment (Narrator + VeluThatha, speaker and style only
     in speech_metadata), cached in temp/motion_<N>/ — edge-tts only if every Gemini model
     is used up today
  3. exact word times (faster-whisper, local) → timeline.json (acts, scenes, captions, cues)
  4. sound effects + ambience (sfx_mix.py, generated in Python) and the final -14 LUFS mix
  5. frames: template.html in headless Chromium → FFmpeg (render.py)
  6. output/<name>.mp4 + _frames.jpg contact sheet + _qc.txt + receipt .json

Five acts: hook (in the story room, before the Kural) → Kural card → story → word-by-word
decode → branded outro with a comment question.
"""
from __future__ import annotations

import logging
import shutil
import wave
from datetime import datetime
from pathlib import Path

import config

from utils import NonRetryableError, media_duration, read_json, run_cmd, write_json_atomic

log = logging.getLogger("motion")
MOTION_DIR = config.ROOT / "motion"
ACT_OF = {"hook": "hook", "kural": "card", "story": "story", "decode": "decode", "outro": "outro"}
LEAD = 0.30          # an act starts this long before its first word (the swipe lands on the voice)
TAIL = 1.2           # seconds after the last word


def check_disk() -> None:
    free = shutil.disk_usage(config.ROOT.anchor or "C:\\").free / 1e9
    if free < config.MIN_FREE_DISK_GB:
        raise NonRetryableError(f"Only {free:.1f} GB free on {config.ROOT.anchor} (need "
                                f"{config.MIN_FREE_DISK_GB:.0f} GB) — free some space first")
    log.info("Disk: %.1f GB free (minimum %.0f GB)", free, config.MIN_FREE_DISK_GB)


def load_script(num: int) -> dict:
    path = MOTION_DIR / f"kural_{num}.json"
    ms = read_json(path)
    if not ms:
        raise NonRetryableError(f"No motion script at {path}")
    keys = [s["key"] for s in ms["segments"]]
    if keys != list(ACT_OF):
        raise NonRetryableError(f"{path.name}: segments must be {list(ACT_OF)} in order (got {keys})")
    check_script(ms)
    return ms


def work_dir(num: int) -> Path:
    return config.TEMP_DIR / f"motion_{num}"


# --------------------------------------------------------------------------- voice
def _clean(text: str) -> str:
    """A line without its caption-split marks ("|")."""
    return " ".join(text.replace("|", " ").split())


def _parts(ln: dict) -> list[tuple[str, str]]:
    """A long line is shown as 2+ caption cards: "ta"/"en" split with "|"."""
    ta = [p.strip() for p in ln["ta"].split("|")]
    en = [p.strip() for p in ln.get("en", "").split("|")]
    if len(en) != len(ta):
        en = [ln.get("en", "").replace("|", "").strip()] * len(ta)
    return list(zip(ta, en))


def _tts_segments(ms: dict) -> list[dict]:
    """One TTS request per segment; consecutive lines by the same speaker share one turn."""
    segs = []
    for s in ms["segments"]:
        turns: list[dict] = []
        for ln in s["lines"]:
            text = _clean(ln.get("tts", ln["ta"])) + (" <short pause>" if ln.get("pause_after") else "")
            style = f"{ms['voices'].get(ln['speaker'], '')}; {ln.get('style', '')}".strip("; ")
            if turns and turns[-1]["speaker"] == ln["speaker"]:
                turns[-1]["text"] += " " + text
                turns[-1]["style"] = turns[-1]["style"] if turns[-1]["style"] == style else \
                    f"{turns[-1]['style']}, then {ln.get('style', '')}"
            else:
                turns.append({"speaker": ln["speaker"], "text": text, "style": style})
        caption = " ".join(_clean(ln["ta"]) for ln in s["lines"])
        segs.append({"key": s["key"], "text": caption, "turns": turns, "rate": config.TTS_RATE,
                     "speak": caption, "hold": float(s.get("hold_after", 0))})   # silent beat after the part
    return segs


# Longest pause kept inside a voice part (the chant breathes a little longer). ffmpeg keeps
# about stop_duration + stop_silence of every longer pause.
PAUSE_CAP = {"kural": (0.20, 0.25)}
PAUSE_CAP_DEFAULT = (0.14, 0.16)
MAX_TEMPO = 1.12


def _decode_tight(src: Path, wav: Path, key: str, trim: bool) -> None:
    """Decode one TTS part to mono PCM: trim its ends, shorten long pauses, then add the
    standard gap after it (tts_subs._decode_with_pause, plus the pause cap)."""
    from utils import run_cmd

    a, b = PAUSE_CAP.get(key, PAUSE_CAP_DEFAULT)
    cut = ("silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.05,areverse,"
           "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.08,areverse,"
           f"silenceremove=stop_periods=-1:stop_duration={a}:stop_threshold=-40dB:stop_silence={b},"
           if trim else "")
    run_cmd([config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", "-i", src,
             "-af", f"{cut}apad=pad_dur={config.TTS_SEGMENT_GAP}", "-ar", config.TTS_SAMPLE_RATE,
             "-ac", 1, "-c:a", "pcm_s16le", wav], f"decode {src.name}")


def make_voice(ms: dict, work: Path) -> dict:
    """voice.wav + timings (segment start/end) — Gemini, cached per segment."""
    from tts_subs import _synth_segment

    work.mkdir(parents=True, exist_ok=True)
    segs = _tts_segments(ms)
    provider = "gemini" if config.GEMINI_API_KEY else "edge"
    rate = config.TTS_SAMPLE_RATE
    voice = work / "voice.wav"
    lead = int(config.VOICE_LEAD_IN * rate)
    cursor = lead / rate
    for attempt in (provider, "edge"):
        try:
            with wave.open(str(voice), "wb") as out:
                out.setnchannels(1)
                out.setsampwidth(2)
                out.setframerate(rate)
                out.writeframes(b"\x00\x00" * lead)
                cursor = lead / rate
                for seg in segs:
                    src, _ = _synth_segment(seg, work, attempt)
                    wav = work / f"seg_{seg['key']}.wav"
                    _decode_tight(src, wav, seg["key"], trim=attempt != "edge")
                    with wave.open(str(wav), "rb") as w:
                        frames, length = w.readframes(w.getnframes()), w.getnframes() / w.getframerate()
                    out.writeframes(frames)
                    speech_end = cursor + length - config.TTS_SEGMENT_GAP
                    if seg["hold"]:                          # let the last moment land before the next act
                        out.writeframes(b"\x00\x00" * int(seg["hold"] * rate))
                        length += int(seg["hold"] * rate) / rate
                    seg.update(start=round(cursor, 3), end=round(cursor + length, 3), speech_end=round(speech_end, 3))
                    cursor += length
                    wav.unlink(missing_ok=True)
            provider = attempt
            break
        except Exception as exc:  # noqa: BLE001
            if attempt == "edge":
                raise
            log.warning("Gemini voice failed (%s) — falling back to edge-tts (one voice)", str(exc)[:200])
    timings = {"voice": "voice.wav", "duration": round(cursor, 3), "provider": provider,
               "segments": [{k: s[k] for k in ("key", "text", "start", "end", "speech_end")} for s in segs]}
    lo, hi = ms.get("target_seconds", [45, 55])
    if timings["duration"] + TAIL > hi + 0.5 and provider != "edge":
        from tts_subs import _speed_up

        factor = min((timings["duration"] + TAIL) / hi, MAX_TEMPO)
        timings = _speed_up(timings, work, factor)
    log.info("Voice: %.1f s (%s)", timings["duration"], provider)
    return timings


def align(timings: dict, work: Path) -> dict:
    from align import add_word_timings

    add_word_timings(timings, work, lambda s: s["text"])
    for seg in timings["segments"]:                        # even spread where whisper failed
        toks = seg["text"].split()
        if not seg.get("words") or len(seg["words"]) != len(toks):
            span = seg["speech_end"] - seg["start"]
            weights = [max(len(t), 1) for t in toks]
            tot, acc, out = sum(weights), 0.0, []
            for w in weights:
                out.append([round(acc / tot * span, 3), round((acc + w) / tot * span, 3)])
                acc += w
            seg["words"] = out
    return timings


# --------------------------------------------------------------------------- timeline
def _line_words(seg: dict, ms_seg: dict) -> list[list]:
    """Per line: [[word, start, end], ...] in absolute seconds."""
    out, k = [], 0
    for ln in ms_seg["lines"]:
        toks = _clean(ln["ta"]).split()
        ws = seg["words"][k:k + len(toks)]
        out.append([[w, round(seg["start"] + a, 3), round(seg["start"] + b, 3)] for w, (a, b) in zip(toks, ws)])
        k += len(toks)
    return out


def _at(words: list[list], key: str | None, offset: float = 0.0) -> float:
    if key:
        for w, s, _ in words:
            if key in w:
                return round(s + offset, 3)
    return round(words[0][1] + offset, 3)


def build_timeline(ms: dict, timings: dict) -> dict:
    segs = {s["key"]: s for s in timings["segments"]}
    mseg = {s["key"]: s for s in ms["segments"]}
    words = {k: _line_words(segs[k], mseg[k]) for k in ACT_OF}
    total = round(timings["duration"] + TAIL, 3)
    keys = list(ACT_OF)
    acts = []
    for i, k in enumerate(keys):
        start = 0.0 if i == 0 else max(segs[k]["start"] - LEAD, 0)
        end = total if i == len(keys) - 1 else max(segs[keys[i + 1]]["start"] - LEAD, 0)
        acts.append({"id": ACT_OF[k], "start": round(start, 3), "end": round(end, 3)})
    act = {a["id"]: a for a in acts}

    captions, scenes, cues = [], [], []
    scenes.append({"id": "hook", "start": 0.0, "end": act["hook"]["end"]})
    for key in ("hook", "story"):
        for ln, ws in zip(mseg[key]["lines"], words[key]):
            k = 0
            for ta, en in _parts(ln):
                n = len(ta.split())
                part = ws[k:k + n]
                k += n
                if part:
                    captions.append({"start": part[0][1], "end": part[-1][2], "en": en, "words": part})
            if key == "story" and ln.get("scene"):
                start = act["story"]["start"] if not [s for s in scenes if s["id"] != "hook"] else ws[0][1] - 0.15
                scenes.append({"id": ln["scene"], "start": round(start, 3), "label": ln.get("label", ""),
                               "icon": ln.get("icon", "sun")})
            for c in ln.get("cues", []):
                cue = {k: v for k, v in c.items() if k not in ("at", "offset")}
                cue["t"] = _at(ws, c.get("at"), c.get("offset", 0.0))
                cue.setdefault("dur", 1.5)
                cues.append(cue)
    for i, s in enumerate(scenes):
        if s["id"] == "hook":
            continue
        later = [x for x in scenes[i + 1:]]
        s["end"] = later[0]["start"] if later else act["story"]["end"]

    kl = mseg["kural"]["lines"]
    role = {ln.get("role"): (ln, ws) for ln, ws in zip(kl, words["kural"])}
    card = {"announce": {"start": role["announce"][1][0][1], "end": role["announce"][1][-1][2],
                         "ta": role["announce"][0]["ta"], "en": role["announce"][0]["en"]},
            "chapter": {"start": role["chapter"][1][0][1], "end": role["chapter"][1][-1][2],
                        "ta": f"அதிகாரம் {chapter_number(ms['kural'])} · {ms['kural']['chapter']}",
                        "en": role["chapter"][0]["en"]},
            "lines": [{"start": role[r][1][0][1], "end": role[r][1][-1][2], "words": role[r][1]}
                      for r in ("kural1", "kural2")],
            "teaser": {"start": role["teaser"][1][0][1], "end": role["teaser"][1][-1][2],
                       "ta": role["teaser"][0]["ta"], "en": role["teaser"][0]["en"]}}

    dseg = mseg["decode"]
    dwords = [w for ws in words["decode"] for w in ws]
    take = next(ws for ln, ws in zip(dseg["lines"], words["decode"]) if ln.get("role") == "takeaway")
    plaque_words = [[w, take[min(i, len(take) - 1)][1], take[min(i, len(take) - 1)][2]]
                    for i, w in enumerate(dseg["plaque"]["ta"].split())]
    decode = {"rows": [{"t": _at(dwords, r.get("at")), **{k: r[k] for k in ("classic", "spoken", "en")}}
                       for r in dseg["rows"]],
              "plaque": {"t": take[0][1], "ta": dseg["plaque"]["ta"], "en": dseg["plaque"]["en"],
                         "words": plaque_words}}

    orole = {ln.get("role"): (ln, ws) for ln, ws in zip(mseg["outro"]["lines"], words["outro"])}
    outro = {r: {"start": orole[r][1][0][1], "ta": orole[r][0]["ta"], "en": orole[r][0]["en"],
                 "words": orole[r][1]} for r in ("punch", "question")}

    return {"duration": total, "fps": 30, "acts": acts, "scenes": scenes, "captions": captions,
            "story": ms.get("story", "procrastination"),
            "visual_profile": ms.get("visual_profile"),
            "cues": sorted(cues, key=lambda c: c["t"]), "card": card, "decode": decode, "outro": outro,
            "kural": {**ms["kural"], "chapter_number": chapter_number(ms["kural"])}, "brand": ms["brand"]}


def chapter_number(k: dict) -> int:
    """Athigaram number: every chapter holds 10 kurals (1-10 -> 1, 601-610 -> 61)."""
    return int(k.get("chapter_number") or (int(k["number"]) - 1) // 10 + 1)


def check_script(ms: dict) -> None:
    """Every episode must name its athigaram, on screen and in the voice, and show the real handle."""
    handle = ms.get("brand", {}).get("handle", "")
    if config.YT_EXPECTED_CHANNEL and handle.lower() != config.YT_EXPECTED_CHANNEL.lower():
        raise NonRetryableError(f"motion script: brand.handle is '{handle}', but the channel is "
                                f"{config.YT_EXPECTED_CHANNEL}. Fix the \"handle\" line.")
    k = ms["kural"]
    if not k.get("chapter"):
        raise NonRetryableError("motion script: kural.chapter (athigaram name) is missing")
    kl = next(s for s in ms["segments"] if s["key"] == "kural")["lines"]
    ch = next((ln for ln in kl if ln.get("role") == "chapter"), None)
    if not ch:
        raise NonRetryableError("motion script: add a 'chapter' line to the kural segment, e.g. "
                         f"\"அதிகாரம் …, {k['chapter']}.\" (chapter {chapter_number(k)})")
    if k["chapter"] not in ch["ta"]:
        raise NonRetryableError(f"motion script: the chapter line must say the athigaram name '{k['chapter']}'")


# --------------------------------------------------------------------------- run
def _frame_times(tl: dict) -> list[float]:
    """8 moments for the check sheet: hook, card, then each story scene, decode, outro."""
    acts = {a["id"]: a for a in tl["acts"]}
    story = [s for s in tl["scenes"] if s["id"] != "hook"]
    if len(story) > 4:                                    # spread 4 picks over the story
        story = [story[round(i * (len(story) - 1) / 3)] for i in range(4)] if len(story) > 5 else story[:4]
    picks = [s["start"] + min(1.8, (s["end"] - s["start"]) * 0.55) for s in story]
    while len(picks) < 4:
        picks.append(acts["story"]["start"] + (acts["story"]["end"] - acts["story"]["start"]) * (len(picks) + 0.5) / 4)
    return [acts["hook"]["end"] * 0.6, (acts["card"]["start"] + acts["card"]["end"]) / 2 + 1.0,
            *sorted(picks), acts["decode"]["end"] - 0.8, tl["duration"] - 0.6]


def preview_sheet(tl: dict, out_jpg: Path) -> Path:
    """The 4x2 check sheet straight from the page (no video, a few seconds)."""
    import tempfile

    from PIL import Image, ImageDraw

    from motion_engine import render as mrender

    times = _frame_times(tl)
    w, h = 270, 480
    sheet = Image.new("RGB", (w * 4, h * 2), "black")
    draw = ImageDraw.Draw(sheet)
    with tempfile.TemporaryDirectory() as tmp:
        for i, p in enumerate(mrender.stills(tl, times, Path(tmp), "s")):
            with Image.open(p) as im:
                sheet.paste(im.resize((w, h), Image.LANCZOS), ((i % 4) * w, (i // 4) * h))
            draw.rectangle([(i % 4) * w, (i // 4) * h, (i % 4) * w + 54, (i // 4) * h + 18], fill="black")
            draw.text(((i % 4) * w + 4, (i // 4) * h + 3), f"{times[i]:.1f}s", fill="white")
    sheet.save(out_jpg, quality=90)
    return out_jpg


def run(num: int, preview: bool = False) -> int:
    """preview: stop after the timeline and save only the check sheet (no video render)."""
    from qc import report as qc_report
    from renderer import contact_sheet

    import sfx_mix
    from motion_engine import render as mrender

    check_disk()
    ms = load_script(num)
    work = work_dir(num)
    name = ms.get("output_name", f"kural_{num}_motion")
    out = config.OUTPUT_DIR / f"{name}.mp4"
    frames_jpg = config.OUTPUT_DIR / f"{name.replace('_test', '')}_frames.jpg"
    receipt = config.OUTPUT_DIR / f"{name}.json"

    timings = read_json(work / "timings.json")
    sig = [[s["turns"], s["hold"]] if s["hold"] else s["turns"] for s in _tts_segments(ms)]
    if not timings or timings.get("script_sig") != sig or not (work / "voice.wav").exists():
        timings = make_voice(ms, work)
        timings["script_sig"] = sig
        timings = align(timings, work)
        write_json_atomic(work / "timings.json", timings)
    tl = build_timeline(ms, timings)
    write_json_atomic(work / "timeline.json", tl)
    log.info("Acts: %s", ", ".join(f"{a['id']} {a['start']:.1f}-{a['end']:.1f}s" for a in tl["acts"]))
    if preview:
        config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        sheet = preview_sheet(tl, frames_jpg.with_name(frames_jpg.stem + "_preview.jpg"))
        log.info("Preview sheet (no video made): %s", sheet)
        return 0

    sfx = sfx_mix.build_sfx(tl, work / "sfx.wav")
    mix = sfx_mix.mix(work / timings["voice"], sfx, tl, work / "mix.wav")
    video = work / "video.mp4"  # silent render, deleted once muxed (no stale caches left behind)
    (work / "timeline.rendered.json").unlink(missing_ok=True)
    mrender.render(tl, video)
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    run_cmd([config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", "-i", video, "-i", mix,
             "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-bsf:v",
             "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:"
             "video_full_range_flag=0", "-colorspace", "bt709", "-color_primaries", "bt709",
             "-color_trc", "bt709", "-color_range", "tv", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
             "-t", f"{tl['duration']:.3f}", "-movflags", "+faststart", out], "mux motion video")
    contact_sheet(out, frames_jpg, tl["duration"], times=_frame_times(tl))
    ok = qc_report(out)
    write_json_atomic(receipt, {
        "kural": num, "visuals": "motion", "output": str(out), "frames": str(frames_jpg),
        "duration": tl["duration"], "acts": tl["acts"], "voice_provider": timings.get("provider"),
        "voices": {"Narrator": config.GEMINI_TTS_NARRATOR_VOICE, "VeluThatha": config.GEMINI_TTS_THATHA_VOICE},
        "flow_credits": 0, "qc_pass": bool(ok), "qc_report": str(out.with_name(out.stem + "_qc.txt")),
        "rendered_at": datetime.now().isoformat(timespec="seconds")})
    for f in (mix, sfx, video, frames_jpg.with_name(frames_jpg.stem + "_preview.jpg")):
        f.unlink(missing_ok=True)
    log.info("Motion Short ready: %s (%.1f s) — frames: %s", out, media_duration(out), frames_jpg.name)
    return 0
