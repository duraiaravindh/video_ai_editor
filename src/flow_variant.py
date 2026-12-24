"""--visuals flow: a Google Flow version of a Kural Short, next to the cartoon one.

Reuses the Kural's finished Tamil voice (voice.wav + timings.json in temp/kural_<N>/ — never
re-voiced) and its script; only the pictures change:

  scene 1  Kural opener     0-credit still (assets/opener), slow push-in
  scene 2  hook_line        Flow clip  assets/flow_clips/kural_<N>/scene_2.mp4  ┐ each split on a
  scene 3  story_beat       Flow clip  …/scene_3.mp4                            │ caption beat into
  scene 4  dialogue_line    Flow clip  …/scene_4.mp4                            ┘ wide + 1.12x punch-in
  scene 5  punchline        0-credit still from scene 4, gentle pull-back

The opener is tightened (shorter pauses, at most FLOW_OPENER_MAX_TEMPO faster) so the hook
comes sooner. Output: output/kural_<N>_flow_test.mp4, _flow_frames.jpg, _flow_test.json.
The cartoon clips (assets/flow_override/) and output/kural_<N>.mp4 are never touched.
"""
from __future__ import annotations

import copy
import hashlib
import logging
import re
import shutil
from datetime import datetime
from pathlib import Path

import config
from utils import NonRetryableError, is_valid_clip, media_duration, read_json, run_cmd, write_json_atomic

log = logging.getLogger("flow_test")


def work_dirs(num: int) -> tuple[Path, Path]:
    src = config.kural_temp_dir(num)
    return src, src / "flow_test"


def output_paths(num: int, preview: bool = False, name: str | None = None) -> dict[str, Path]:
    """name: an episode's own "output_name" (e.g. kural_1_modern → kural_1_modern_flow.mp4,
    kural_1_modern_frames.jpg); else kural_<N>_flow_test.mp4 / kural_<N>_flow_frames.jpg."""
    if name:
        base = config.OUTPUT_DIR / f"{name}_{'preview' if preview else 'flow'}"
        return {"video": base.with_suffix(".mp4"), "receipt": base.with_suffix(".json"),
                "frames": config.OUTPUT_DIR / f"{name}_{'preview_' if preview else ''}frames.jpg",
                "beats": config.OUTPUT_DIR / f"{name}_flow_beats.txt"}
    name = "flow_preview" if preview else "flow_test"
    base = config.OUTPUT_DIR / f"kural_{num}_{name}"
    return {"video": base.with_suffix(".mp4"), "receipt": base.with_suffix(".json"),
            "frames": config.OUTPUT_DIR / f"kural_{num}_{name.replace('_test', '')}_frames.jpg",
            "beats": config.OUTPUT_DIR / f"kural_{num}_flow_beats.txt"}


def load_winning_audio(num: int, kural: dict | None = None) -> tuple[dict, dict]:
    """(script, timings) of the finished Short — the voice is reused as-is. A literature
    episode (e.g. Thiruvalluvar telling his Kural) with no voice yet gets it made once here."""
    src, _ = work_dirs(num)
    script, timings = read_json(src / "script.json"), read_json(src / "timings.json")
    voice = src / ((timings or {}).get("voice") or "voice.wav")
    if script and kural and kural.get("literature") and not (timings and voice.exists()):
        from tts_subs import ScriptLengthError, synthesize_voice

        log.info("Making the episode's voice (Gemini TTS, once; cached in %s)", src)
        try:
            timings = synthesize_voice(kural, script, src)
        except ScriptLengthError as exc:
            raise NonRetryableError(f"{exc} — shorten/lengthen the episode script or widen its "
                                    "voice_limits") from exc
        voice = src / timings.get("voice", "voice.wav")
    if not script or not timings or not voice.exists():
        raise NonRetryableError(f"Kural {num} has no finished voice yet (temp/kural_{num}/script.json, "
                                "timings.json, voice.wav). Make the normal Short first: "
                                f"python src\\main.py --kural {num} --dry-run")
    return script, timings


# --------------------------------------------------------------------------- opener tightening
def _silences(voice: Path, until: float) -> list[tuple[float, float]]:
    proc = run_cmd([config.FFMPEG_BIN, "-hide_banner", "-nostats", "-t", f"{until:.3f}", "-i", voice,
                    "-af", "silencedetect=n=-40dB:d=0.12", "-f", "null", "-"], "find pauses")
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", proc.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", proc.stderr)]
    return [(max(a, 0.0), b) for a, b in zip(starts, ends)]


def tighten_opener(timings: dict, src_dir: Path, dest_dir: Path, target: float | None = None,
                   max_tempo: float | None = None) -> tuple[dict, dict]:
    """Shorten the pauses inside the Kural reading (and before the hook), then speed the
    reading up by at most FLOW_OPENER_MAX_TEMPO, so the hook starts near FLOW_OPENER_TARGET s
    (an episode may set its own "opener_target" / "opener_max_tempo").
    Writes dest_dir/voice.wav; returns (new timings, report)."""
    target = float(target or config.FLOW_OPENER_TARGET)
    max_tempo = float(max_tempo or config.FLOW_OPENER_MAX_TEMPO)
    voice = src_dir / timings.get("voice", "voice.wav")
    hook = next(s for s in timings["segments"] if s["key"] != "kural")
    h = hook["start"]
    first_word = next((s["start"] for s in timings["segments"] if s["key"] == "kural"), 0.0)
    keep_pause = config.FLOW_OPENER_MAX_PAUSE
    removed: list[tuple[float, float]] = []
    for a, b in _silences(voice, h + 0.05):
        if a <= first_word + 0.05:  # the lead-in (the chime rings over it) stays
            continue
        b = min(b, h)
        if b - a > keep_pause:
            mid = (a + b) / 2
            removed.append((mid - (b - a - keep_pause) / 2, mid + (b - a - keep_pause) / 2))
    cut = sum(b - a for a, b in removed)
    h_cut = h - cut
    tempo = min(max(h_cut / target, 1.0), max_tempo)

    def f(t: float) -> float:
        if t >= h:
            return t - h + (h_cut / tempo)
        gone = sum(min(b, t) - a for a, b in removed if a < t)
        return (t - gone) / tempo

    keeps, last = [], 0.0
    for a, b in removed:
        keeps.append((last, a))
        last = b
    keeps.append((last, h))
    chains = [f"[0:a]atrim=start={a:.4f}:end={b:.4f},asetpts=PTS-STARTPTS[k{i}]"
              for i, (a, b) in enumerate(keeps)]
    chains.append("".join(f"[k{i}]" for i in range(len(keeps))) +
                  f"concat=n={len(keeps)}:v=0:a=1" + (f",atempo={tempo:.4f}" if tempo > 1.001 else "") +
                  "[open]")
    chains.append(f"[0:a]atrim=start={h:.4f},asetpts=PTS-STARTPTS[rest]")
    chains.append("[open][rest]concat=n=2:v=0:a=1[out]")
    dest_dir.mkdir(parents=True, exist_ok=True)
    out = dest_dir / "voice.wav"
    run_cmd([config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", "-i", voice,
             "-filter_complex", ";".join(chains), "-map", "[out]", "-c:a", "pcm_s16le", out],
            "tighten opener")

    new = copy.deepcopy(timings)
    new["voice"] = "voice.wav"
    new.pop("headline", None)
    new.pop("headlines", None)
    for seg in new["segments"]:
        old_start = seg["start"]
        for key in ("start", "speech_end", "end"):
            seg[key] = round(f(seg[key]), 3)
        if seg.get("words"):
            seg["words"] = [[round(f(old_start + a) - seg["start"], 3), round(f(old_start + b) - seg["start"], 3)]
                            for a, b in seg["words"]]
        if seg["key"] == "kural":
            seg.pop("boundaries", None)
    new["duration"] = round(media_duration(out), 3)
    report = {"hook_was_at": round(h, 2), "hook_now_at": round(f(h), 2), "pauses_cut_s": round(cut, 2),
              "reading_speed": round(tempo, 3), "target": target}
    log.info("Opener: hook %.2fs → %.2fs (pauses −%.2fs, reading ×%.2f)", h, f(h), cut, tempo)
    if f(h) > target + 0.05:
        log.info("Opener: reaching %.1fs would need the Kural read faster than ×%.2f "
                 "(opener_max_tempo) — kept natural", target, max_tempo)
    write_json_atomic(dest_dir / "timings.json", new)
    return new, report


# --------------------------------------------------------------------------- shots
def _placeholder(num: int, scene: int) -> Path | None:
    """The cartoon clip for this scene (assets/flow_override/kural_<num>/), used only in a
    preview (an episode's "placeholder_from" may point at another Kural's cartoon)."""
    clip = config.flow_override_dir(num) / f"scene{scene}.mp4"
    return clip if is_valid_clip(clip, config.FLOW_MIN_CLIP_BYTES) else None


def _frame(clip: Path, at: float, dest: Path) -> Path:
    """One 1080x1920 frame of `clip` at `at` s (a 0-credit still)."""
    W, H = config.VIDEO_W, config.VIDEO_H
    run_cmd([config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{max(at, 0):.2f}",
             "-i", clip, "-frames:v", 1, "-vf",
             f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}", dest], "still frame")
    return dest


def _opener_clip(opener_mode) -> tuple[Path, float] | None:
    """opener {"clip": path, "max_seconds": s}: the start of an earlier Flow clip (0 credits)."""
    if not isinstance(opener_mode, dict) or not opener_mode.get("clip"):
        return None
    clip = Path(opener_mode["clip"])
    clip = clip if clip.is_absolute() else config.ROOT / clip
    if not is_valid_clip(clip, config.FLOW_MIN_CLIP_BYTES):
        raise NonRetryableError(f"Opener clip not found: {clip}")
    return clip, min(float(opener_mode.get("max_seconds", 4.0)), media_duration(clip))


def build_manifest(num: int, beats: dict, vdir: Path, preview: bool = False,
                   opener_mode=None, placeholder_from: int | None = None) -> dict:
    """opener_mode "first_clip": the Kural opener is a calm frame of the first Flow clip (same
    look as the rest); {"clip", "max_seconds"}: the first seconds of an earlier Flow clip,
    moving; else the shared opener image in assets/opener/."""
    from visuals import _closing_frame, _shot, opener_image

    made = [config.flow_clip_path(num, b["scene"]) for b in beats["beats"]
            if is_valid_clip(config.flow_clip_path(num, b["scene"]), config.FLOW_MIN_CLIP_BYTES)]
    opener_clip = _opener_clip(opener_mode)
    if opener_clip:
        clip, secs = opener_clip
        shots = [dict(_shot(clip, "flow_clip"), fit=True, clip_duration=round(secs, 3),
                      max_seconds=round(secs, 3), part="kural", scene_num=1)]
        log.info("Opener: first %.1fs of %s (0 credits)", secs, clip.relative_to(config.ROOT)
                 if clip.is_relative_to(config.ROOT) else clip)
    else:
        if opener_mode == "first_clip" and made:
            opener = _frame(made[0], 0.2, vdir / "opener_still.png")
        else:
            opener = opener_image(num)
        if opener is None:
            raise NonRetryableError(f"No opener still in {config.OPENER_DIR}")
        shots = [dict(_shot(opener, "opener_still"), motion="push_in", part="kural", scene_num=1)]
    last = None
    for b in beats["beats"]:
        clip, source = config.flow_clip_path(num, b["scene"]), "flow_clip"
        if not is_valid_clip(clip, config.FLOW_MIN_CLIP_BYTES):
            if not preview:
                raise NonRetryableError(f"Scene {b['scene']}: no Flow clip yet")
            clip, source = _placeholder(placeholder_from or num, b["scene"]), "cartoon_placeholder"
            if clip is None and made:  # no cartoon version: a still from a clip already made
                still = _frame(made[0], media_duration(made[0]) * 0.6, vdir / f"stand_in_{b['scene']}.png")
                shots.append(dict(_shot(still, "still_placeholder"), motion="push_in", part=b["part"],
                                  scene_num=b["scene"]))
                log.info("Preview: scene %d is a still from the clip already made", b["scene"])
                continue
            if clip is None:
                raise NonRetryableError(f"Scene {b['scene']}: nothing to stand in for the preview")
            log.info("Preview: scene %d uses the cartoon clip as a stand-in", b["scene"])
        shot = _shot(clip, source)
        shot.update(fit=True, clip_duration=round(media_duration(clip), 3), part=b["part"],
                    scene_num=b["scene"])
        shots.append(shot)
        last = clip
    if last is None or not is_valid_clip(last, config.FLOW_MIN_CLIP_BYTES):
        last = made[-1] if made else last
    shots.append(dict(_shot(_closing_frame(last, vdir), "closing_still"), motion="pull_out",
                      part="punchline", scene_num=5))
    manifest = {"version": 3, "shots": shots, "broll_fallback": False, "visuals": "flow"}
    write_json_atomic(vdir / "visuals.json", manifest)
    return manifest


def missing_clips(num: int, beats: dict) -> list[int]:
    return [b["scene"] for b in beats["beats"]
            if not is_valid_clip(config.flow_clip_path(num, b["scene"]), config.FLOW_MIN_CLIP_BYTES)]


# --------------------------------------------------------------------------- render
def render_flow_test(kural: dict, script: dict, timings: dict, beats: dict,
                     preview: bool = False) -> Path:
    from qc import report as qc_report
    from renderer import contact_sheet, pick_bgm, render_video, sanity_check
    from tts_subs import build_ass, caption_text

    num = kural["number"]
    src, vdir = work_dirs(num)
    paths = output_paths(num, preview, script.get("output_name"))
    if not timings.get("aligned"):  # exact word timing on the original voice, saved there once
        from align import add_word_timings

        if add_word_timings(timings, src, caption_text):
            write_json_atomic(src / "timings.json", timings)
    vtimings, opener = tighten_opener(timings, src, vdir, script.get("opener_target"),
                                      script.get("opener_max_tempo"))
    build_ass({**kural, "headline": script.get("headline"), "headline_pops": script.get("headline_pops"),
               "headline_style": script.get("headline_style")}, vtimings, vdir / "captions.ass")
    vtimings = read_json(vdir / "timings.json") or vtimings
    manifest = build_manifest(num, beats, vdir, preview, script.get("opener"),
                              script.get("placeholder_from"))
    bgm = pick_bgm(script.get("theme_id"))
    out = render_video(vtimings, manifest, vdir, paths["video"], bgm_file=bgm, fx=script.get("fx"))
    sanity_check(out)
    total = vtimings["duration"] + config.TAIL_SECONDS
    contact_sheet(out, paths["frames"], total)
    qc = qc_report(out)
    clips = []
    for shot in manifest["shots"]:
        p = Path(shot["path"])
        meta = read_json(p.with_suffix(".json"), {}) if shot["source"] == "flow_clip" else {}
        clips.append({"scene": shot["scene_num"], "part": shot["part"], "source": shot["source"],
                      "file": str(p), "md5": hashlib.md5(p.read_bytes()).hexdigest() if p.exists() else None,
                      "model": (meta or {}).get("model"), "credits": (meta or {}).get("credits"),
                      "prompt": (meta or {}).get("prompt")})
    write_json_atomic(paths["receipt"], {
        "kural": num, "episode_id": script.get("output_name") or f"kural_{num}",
        "visuals": "flow", "preview": preview, "title": script.get("title"),
        "voice": f"temp/kural_{num}/voice.wav (reused: {timings.get('source')})",
        "headlines": [h["text"] for h in vtimings.get("headlines", [])],
        "opener": opener, "duration": round(total, 2), "bgm": Path(bgm).name if bgm else None,
        "flow": {"tier": config.FLOW_TIER, "model": config.FLOW_MODEL, "resolution": config.FLOW_GEN_RES,
                 "clip_seconds": config.FLOW_CLIP_DURATION, "upscale_1080p": config.FLOW_UPSCALE_1080P},
        "beats": [{k: b[k] for k in ("scene", "part", "tamil", "english_meaning", "framing", "emotion",
                                     "flow_prompt")} for b in beats["beats"]],
        "shots": clips, "qc_pass": bool(qc), "qc_report": str(out.with_name(out.stem + "_qc.txt")),
        "frames": str(paths["frames"]), "rendered_at": datetime.now().isoformat(timespec="seconds")})
    cleanup(vdir)
    log.info("Flow %s ready: %s (frames: %s)", "PREVIEW" if preview else "test", out, paths["frames"].name)
    return out


def cleanup(vdir: Path) -> None:
    """Remove the bulky intermediates (the small .json/.ass files stay for the record)."""
    freed = 0
    for pattern in ("*.wav", "*.png", "*.partial.mp4", "_bounds_*"):
        for f in vdir.glob(pattern):
            freed += f.stat().st_size
            f.unlink(missing_ok=True)
    for f in config.FLOW_CLIPS_DIR.glob("kural_*/*.part.mp4"):
        freed += f.stat().st_size
        f.unlink(missing_ok=True)
    log.info("Cleaned up %.1f MB of temporary files", freed / 1e6)


# --------------------------------------------------------------------------- entry point
def run(kural: dict, flow_dry_run: bool = False, max_clips: int = 3, regen: int | None = None,
        refresh_beats: bool = False) -> int:
    """--flow-dry-run (0 credits) or --visuals flow for one Kural. Returns an exit code."""
    import flow_bot
    from visual_beats import print_table, visual_beats

    num = kural["number"]
    flow_bot.check_disk()
    script, timings = load_winning_audio(num, kural)
    src, _ = work_dirs(num)
    if script.get("output_name"):
        log.info("Episode %s = work id %d (temp/kural_%d, assets/flow_clips/kural_%d)",
                 script["output_name"], num, num, num)
    beats = visual_beats(kural, script, src, refresh=refresh_beats)
    table = print_table(beats)
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    beats_file = output_paths(num, name=script.get("output_name"))["beats"]
    beats_file.write_text(table + "\n", encoding="utf-8")
    log.info("Tamil ↔ English mapping saved: %s", beats_file)

    if flow_dry_run:
        flow_bot.flow_dry_run_beats(kural, beats)
        return 0

    if regen is not None:
        if regen not in [b["scene"] for b in beats["beats"]]:
            log.error("--regen-scene must be one of the Flow scenes %s", [b["scene"] for b in beats["beats"]])
            return 2
        flow_bot.retire_flow_clip(num, regen)
        max_clips = 1
    todo = missing_clips(num, beats)
    if max_clips <= 0:  # --max-clips 0: a 0-credit preview with stand-ins, Flow never opened
        if not todo:
            render_flow_test(kural, script, timings, beats)
            return 0
        log.info("--max-clips 0: no Flow clips made (0 credits) — PREVIEW with stand-ins for %s", todo)
        render_flow_test(kural, script, timings, beats, preview=True)
        return 0
    cap = min(max_clips, config.MAX_FLOW_CLIPS_PER_BATCH, len(todo))
    if todo:
        log.info("Flow: %d clip(s) to make %s, at most %d this run — ≈%d credits (%s %s, %d s)",
                 len(todo), todo, cap, cap * config.flow_clip_credits(), config.FLOW_MODEL,
                 config.FLOW_GEN_RES, config.FLOW_CLIP_DURATION)
        flow_bot.generate_beats(kural, beats, {"left": cap}, regen)
    left = missing_clips(num, beats)
    if left and len(left) < len(beats["beats"]):
        # e.g. --max-clips 1: judge the first Flow clip inside the real Short before making more
        log.info("Flow clips still to make: scenes %s — building a PREVIEW with the cartoon clips "
                 "standing in for them", left)
        render_flow_test(kural, script, timings, beats, preview=True)
        log.info("Next: the same command with --max-clips %d makes the rest (saved clips are kept)",
                 len(left))
        return 0
    if left:
        log.warning("No Flow clips yet for scenes %s", left)
        return 1
    render_flow_test(kural, script, timings, beats)
    return 0
