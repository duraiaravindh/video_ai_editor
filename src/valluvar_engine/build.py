"""Valluvar episode: Flow clips + our voice, captions and graphics → one finished Short.

    python src\\valluvar_engine\\build.py literature\\valluvar\\kural_1_valluvar_episode.json [--preview]

  1. voice       Gemini TTS per segment (Valluvar = Charon, Arun = Puck), cached in temp/valluvar_<N>/
  2. timing      whisper word times → captions, Kural panel, pop-ups, the golden அ
  3. base video  each segment plays over its Flow clip (slowed ≤1.5×, then held), 1080×1920 30 fps
  4. overlay     overlay.html drawn per frame as a transparent PNG and laid over the base video
  5. sound       voice + soft flute bed (ducked) + sound effects, -14 LUFS
  6. checks      qc.report (size, fps, colour tags, loudness, frozen frames) + a frames sheet
Flow's own clip audio is never used. Nothing is uploaded.
"""
from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from utils import media_duration, read_json, run_cmd, write_json_atomic  # noqa: E402

log = logging.getLogger("valluvar")
ENGINE = Path(__file__).resolve().parent
OVERLAY = ENGINE / "overlay.html"
FPS = 30
TAIL = 1.4             # seconds after the last word (end card breathes)
MAX_SLOW = 1.5         # a clip is slowed at most this much, then its last frame is held


# --------------------------------------------------------------------------- voice + timing
def _motion_shape(ep: dict) -> dict:
    """The motion engine's voice code reads {segments:[{key, lines}], voices, target_seconds}."""
    return {"segments": [{"key": s["key"], "lines": s["lines"], "hold_after": s.get("hold_after", 0)}
                         for s in ep["segments"]],
            "voices": ep["voices"], "target_seconds": ep.get("target_seconds", [50, 62])}


def voice_and_words(ep: dict, work: Path) -> dict:
    from motion_engine.build import _tts_segments, align, make_voice

    ms = _motion_shape(ep)
    timings = read_json(work / "timings.json")
    sig = [s["turns"] for s in _tts_segments(ms)]
    if not timings or timings.get("script_sig") != sig or not (work / "voice.wav").exists():
        timings = make_voice(ms, work)
        timings["script_sig"] = sig
        timings = align(timings, work)
        write_json_atomic(work / "timings.json", timings)
    return timings


def timeline(ep: dict, timings: dict) -> dict:
    from motion_engine.build import _at, _clean, _line_words, _parts

    segs = {s["key"]: s for s in timings["segments"]}
    total = round(timings["duration"] + TAIL, 3)
    caps, pops, shots = [], [], []
    panel = chapter = glow = label = endcard = None
    for i, es in enumerate(ep["segments"]):
        ts = segs[es["key"]]
        lw = _line_words(ts, es)                         # per line: [[word, start, end], ...]
        flat = [w for ws in lw for w in ws]
        nxt = ep["segments"][i + 1]["key"] if i + 1 < len(ep["segments"]) else None
        seg_end = segs[nxt]["start"] if nxt else total
        # shots: a run of segments on the same clip is one shot
        start = 0.0 if i == 0 else ts["start"]
        if shots and shots[-1]["clip"] == es.get("clip") and es.get("clip") is not None and "clip_from" not in es:
            shots[-1]["end"] = seg_end
        else:
            shots.append({"clip": es.get("clip"), "start": round(start, 3), "end": round(seg_end, 3),
                          "key": es["key"], "grade": es.get("grade"), "from": es.get("clip_from", 0.0)})
        if es.get("kind") == "kural":
            role = {ln.get("role"): ws for ln, ws in zip(es["lines"], lw)}
            chapter = {"start": role["chapter"][0][1], "end": role["chapter"][-1][2]}
            panel = {"start": role["kural1"][0][1], "end": seg_end - 0.1,
                     "lines": [role["kural1"], role["kural2"]], "en_at": role["kural2"][-1][2] + 0.2}
            continue
        if es.get("kind") == "endcard":
            endcard = {"start": round(ts["start"] - 0.25, 3), "words": flat,
                       "en": " ".join(p.strip() for p in es["lines"][0]["en"].split("|"))}
            continue
        for ln, ws in zip(es["lines"], lw):
            parts, k = _parts(ln), 0
            for j, (ta, en) in enumerate(parts):
                n = len(_clean(ta).split())
                pw = ws[k:k + n]
                k += n
                if not pw:
                    continue
                later = ws[k][1] - 0.05 if k < len(ws) else min(pw[-1][2] + 0.6, seg_end - 0.05)
                caps.append({"who": ln["speaker"], "words": pw, "en": en, "start": round(pw[0][1] - 0.12, 3),
                             "end": round(later, 3)})
        for p in es.get("pops", []):
            pops.append({"text": p["text"], "t": _at(flat, p.get("at")), "dur": p.get("dur", 1.5),
                         "kind": p.get("kind", "")})
        if es.get("glow_a"):
            ga = es["glow_a"]
            glow = {"t": _at_word(flat, ga.get("at"), ga.get("nth", 1)), "end": seg_end - 0.15,
                    "y": ga.get("y", 900), "scale": ga.get("scale", 1.0)}
        if es.get("label"):
            label = {"text": es["label"], "start": ts["start"], "end": seg_end - 0.1}
    for a, b in zip(caps, caps[1:]):                     # one caption at a time
        a["end"] = min(a["end"], b["start"])
    parts = {es["key"]: [segs[es["key"]]["start"], (segs[ep["segments"][i + 1]["key"]]["start"]
                                                    if i + 1 < len(ep["segments"]) else total)]
             for i, es in enumerate(ep["segments"])}
    return {"duration": total, "fps": FPS, "shots": shots, "parts": parts, "caps": caps, "pops": pops, "panel": panel,
            "chapter": chapter, "glowA": glow, "label": label, "endcard": endcard,
            "kural": ep["kural"], "brand": ep["brand"]}


def _at_word(words: list[list], key: str | None, nth: int = 1) -> float:
    """Start of the nth word equal to key (punctuation ignored), else the first word containing it."""
    import re
    hits = [a for w, a, _ in words if key and re.sub(r"[^\w\u0B80-\u0BFF]", "", w) == key]
    if hits:
        return round(hits[min(nth, len(hits)) - 1], 3)
    from motion_engine.build import _at
    return _at(words, key)


# --------------------------------------------------------------------------- base video
def base_video(ep: dict, tl: dict, out: Path) -> Path:
    """Each shot over its Flow clip: slowed (≤MAX_SLOW) to fill, then the last frame held."""
    clips = config.ROOT / ep["clips_dir"]
    inputs, chains = [], []
    for i, sh in enumerate(tl["shots"]):
        d = sh["end"] - sh["start"]
        if sh["clip"] is None:
            inputs += ["-f", "lavfi", "-t", f"{d:.3f}", "-i", f"color=c=0x1A0E0A:s=1080x1920:r={FPS}"]
            chains.append(f"[{i}:v]format=yuv420p,setsar=1[v{i}]")
            continue
        src = clips / f"scene_{sh['clip']}.mp4"
        skip = float(sh.get("from") or 0.0)
        cd = media_duration(src) - skip
        slow = min(max(d / cd, 1.0), MAX_SLOW)
        hold = max(d - cd * slow, 0) + 0.2
        inputs += (["-ss", f"{skip:.3f}"] if skip else []) + ["-i", str(src)]
        # a held last frame would look frozen: a slow, smooth push-in over the whole shot instead
        frames = max(int(d * FPS), 1)
        zoom = (f"scale=2160:3840:flags=lanczos,zoompan=z='1+{0.07 if hold > 0.5 else 0.03}*on/{frames}':"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps={FPS}")
        grade = {"sepia": ",hue=s=0.25,colorbalance=rs=0.20:gs=0.08:bs=-0.20:rm=0.12:gm=0.04:bm=-0.14:rh=0.06:bh=-0.10,"
                          "eq=contrast=0.95:brightness=0.03,noise=alls=7:allf=t,vignette=PI/5"}.get(sh.get("grade"), "")
        chains.append(f"[{i}:v]setpts=PTS*{slow:.4f},fps={FPS},tpad=stop_mode=clone:stop_duration={hold:.3f},"
                      f"trim=duration={d:.3f},setpts=PTS-STARTPTS,{zoom}{grade},"
                      f"scale=out_color_matrix=bt709:out_range=tv,setsar=1,format=yuv420p[v{i}]")
        log.info("Shot %d: clip %s, %.2f s (clip %.2f s, slowed %.2f×, held %.2f s)", i + 1, sh["clip"], d, cd,
                 slow, max(d - cd * slow, 0))
    chains.append("".join(f"[v{i}]" for i in range(len(tl["shots"]))) +
                  f"concat=n={len(tl['shots'])}:v=1:a=0[out]")
    run_cmd([config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", *inputs, "-filter_complex",
             ";".join(chains), "-map", "[out]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "12",
             "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
             "-t", f"{tl['duration']:.3f}", str(out)], "valluvar base video")
    return out


# --------------------------------------------------------------------------- overlay
class Overlay:
    def __init__(self, tl: dict):
        from playwright.sync_api import sync_playwright
        from motion_engine.render import _launch

        self._pw = sync_playwright().start()
        self.browser = _launch(self._pw)
        self.page = self.browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        self.errors: list[str] = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.goto(OVERLAY.as_uri())
        self.page.evaluate("tl => window.init(tl)", tl)
        self.page.wait_for_function("window.__ready === true", timeout=30000)
        if self.errors:
            raise RuntimeError("Overlay error: " + " | ".join(self.errors[:3]))

    def png(self, t: float) -> bytes:
        self.page.evaluate("t => window.renderAt(t)", t)
        return self.page.screenshot(type="png", omit_background=True)

    def close(self):
        try:
            self.browser.close()
        finally:
            self._pw.stop()


def compose(base: Path, tl: dict, out: Path) -> Path:
    """base video + the overlay frames (PNG with transparency, piped) → video only."""
    from motion_engine.render import pick_encoder

    name, enc = pick_encoder()
    n = int(round(tl["duration"] * FPS))
    cmd = [config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", "-i", str(base),
           "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "png", "-i", "-",
           "-filter_complex",
           "[0:v]scale=in_color_matrix=bt709:in_range=tv,format=gbrp[b];[1:v]format=gbrap[o];"
           "[b][o]overlay=0:0:format=gbrp:shortest=1,"
           "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v]",
           "-map", "[v]", *enc, "-r", str(FPS), "-colorspace", "bt709", "-color_primaries", "bt709",
           "-color_trc", "bt709", "-color_range", "tv", str(out)]
    log.info("Overlay: %d frames with %s…", n, name)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    ov = Overlay(tl)
    try:
        for i in range(n):
            proc.stdin.write(ov.png(i / FPS))
            if i and i % 300 == 0:
                log.info("  %d / %d frames", i, n)
    finally:
        ov.close()
        proc.stdin.close()
        err = proc.stderr.read().decode(errors="replace")
        proc.wait()
    if proc.returncode:
        raise RuntimeError("compose failed: " + err[-400:])
    return out


def stills(tl: dict, times: list[float], base: Path | None, out_jpg: Path) -> Path:
    """Quick check sheet: overlay frames (over the base video when given), 4×2."""
    from PIL import Image
    import io

    ov = Overlay(tl)
    tiles = []
    try:
        for t in times:
            top = Image.open(io.BytesIO(ov.png(t))).convert("RGBA")
            if base and base.exists():
                raw = subprocess.run([config.FFMPEG_BIN, "-v", "error", "-ss", f"{t:.3f}", "-i", str(base),
                                      "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"],
                                     capture_output=True).stdout
                bg = Image.open(io.BytesIO(raw)).convert("RGBA").resize((1080, 1920))
            else:
                bg = Image.new("RGBA", (1080, 1920), (60, 70, 80, 255))
            tiles.append(Image.alpha_composite(bg, top).convert("RGB").resize((270, 480)))
    finally:
        ov.close()
    sheet = Image.new("RGB", (270 * 4, 480 * ((len(tiles) + 3) // 4)))
    for i, im in enumerate(tiles):
        sheet.paste(im, ((i % 4) * 270, (i // 4) * 480))
    sheet.save(out_jpg, quality=88)
    return out_jpg


# --------------------------------------------------------------------------- sound
def build_sfx(tl: dict, out_wav: Path) -> Path:
    import sfx_mix as sx

    total = float(tl["duration"])
    buf = np.zeros((int(total * sx.SR) + sx.SR, 2))

    def add(sig, at: float, gain: float) -> None:
        if sig is None:
            return
        s = sig if sig.ndim == 2 else np.stack([sig, sig], axis=1)
        a = max(int(at * sx.SR), 0)
        b = min(a + len(s), len(buf))
        buf[a:b] += s[:b - a] * gain

    chime, impact, shimmer = (sx._load(config.CHIME_FILE), sx._load(config.IMPACT_FILE), sx._load(config.SHIMMER_FILE))
    for sh in tl["shots"][1:]:                                    # a soft whoosh on every cut
        add(sx.whoosh(0.45), sh["start"] - 0.25, 0.22)
    appear = next((s for s in tl["shots"] if s["key"] == "appear"), None)
    if appear:                                                     # Valluvar appears
        add(shimmer, appear["start"] - 0.1, 0.45)
    if tl["chapter"]:
        add(chime, tl["chapter"]["start"] - 0.15, 0.5)
    for p in tl["pops"]:
        if p["kind"] == "formula":
            for i, f in enumerate((523, 659, 784)):
                add(sx.pluck(f), p["t"] - 0.05 + i * 0.12, 0.32)
        else:
            add(sx.pop(760), p["t"] - 0.05, 0.4)
    if tl["glowA"]:
        add(sx.ding(1318), tl["glowA"]["t"] - 0.05, 0.35)
        add(sx.ding(1760), tl["glowA"]["t"] + 0.1, 0.22)
    if tl["label"]:
        add(sx.whoosh(0.8), tl["label"]["start"] - 0.4, 0.3)
    if tl["endcard"]:
        add(shimmer, tl["endcard"]["start"] + 0.1, 0.4)
        add(sx.pop(700), tl["endcard"]["words"][0][1] - 0.1, 0.28)
    buf = buf[:int(total * sx.SR)]
    peak = np.abs(buf).max()
    if peak > 0.95:
        buf *= 0.95 / peak
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sx.SR)
        w.writeframes((np.clip(buf, -1, 1) * 32767).astype("<i2").tobytes())
    return out_wav


def mix(voice: Path, sfx: Path, tl: dict, out_wav: Path) -> Path:
    import re
    from renderer import voice_filter

    total = float(tl["duration"])
    fmt = "aresample=48000,aformat=channel_layouts=stereo"
    pn = tl["panel"]
    vol = f"if(between(t\\,{pn['start'] - 0.5:.3f}\\,{pn['end']:.3f})\\,0.06\\,0.10)" if pn else "0.10"
    inputs = ["-i", str(voice), "-i", str(sfx), "-stream_loop", "-1", "-i", str(config.BGM_FILE)]
    chains = [f"[0:a]{voice_filter(voice)},{fmt},apad=whole_dur={total:.3f}[voice]",
              f"[1:a]{fmt},apad=whole_dur={total:.3f}[sfx]",
              f"[2:a]{fmt},atrim=0:{total:.3f},asetpts=PTS-STARTPTS,volume='{vol}':eval=frame,"
              f"afade=t=in:st=0:d=0.8,afade=t=out:st={max(total - 1.2, 0):.3f}:d=1.2[bgm]",
              "[voice]asplit=2[vmain][vsc]",
              "[bgm][vsc]sidechaincompress=threshold=0.03:ratio=4:attack=15:release=350[bgmd]",
              "[vmain][sfx][bgmd]amix=inputs=3:duration=first:normalize=0[pre]"]
    proc = run_cmd([config.FFMPEG_BIN, "-hide_banner", "-nostats", *inputs, "-filter_complex",
                    ";".join(chains) + ";[pre]ebur128=framelog=quiet[aout]", "-map", "[aout]",
                    "-t", f"{total:.3f}", "-f", "null", "-"], "measure valluvar mix")
    measured = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", proc.stderr)[-1])
    gain = max(min(config.MIX_TARGET_LUFS - measured, 8.0), -8.0)
    run_cmd([config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", *inputs, "-filter_complex",
             ";".join(chains) + f";[pre]volume={gain:.2f}dB,alimiter=limit=0.87:level=false[aout]",
             "-map", "[aout]", "-t", f"{total:.3f}", "-c:a", "pcm_s16le", "-ar", "48000", str(out_wav)],
            "valluvar mix")
    log.info("Mix: %.1f LUFS → %+.1f dB", measured, gain)
    return out_wav


# --------------------------------------------------------------------------- run
def check_times(tl: dict) -> list[float]:
    by = tl["parts"]
    t = [min(1.2, tl["duration"])]
    for k in ("appear", "kural", "meaning", "flashback", "thanks_arun"):
        if k in by:
            a, b = by[k]
            t.append(round(a + min(2.2 if k != "kural" else 6.5, (b - a) * 0.8), 2))
    if tl["glowA"]:
        t.append(round(tl["glowA"]["t"] + 0.8, 2))
    t.append(round(tl["duration"] - 0.6, 2))
    return sorted(t)[:8]


def run(episode: Path, preview: bool = False) -> int:
    from qc import report as qc_report
    from renderer import contact_sheet

    ep = json.loads(Path(episode).read_text(encoding="utf-8"))
    work = config.TEMP_DIR / f"valluvar_{ep['number']}"
    work.mkdir(parents=True, exist_ok=True)
    out = config.OUTPUT_DIR / f"{ep['output_name']}.mp4"
    missing = [s["clip"] for s in ep["segments"] if s.get("clip") and
               not (config.ROOT / ep["clips_dir"] / f"scene_{s['clip']}.mp4").exists()]
    timings = voice_and_words(ep, work)
    tl = timeline(ep, timings)
    write_json_atomic(work / "timeline.json", tl)
    log.info("Shots: %s", ", ".join(f"{s['key']}({s['clip']}) {s['start']:.1f}-{s['end']:.1f}" for s in tl["shots"]))
    log.info("Duration %.1f s; %d captions; Kural panel %.1f-%.1f s", tl["duration"], len(tl["caps"]),
             tl["panel"]["start"], tl["panel"]["end"])
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if preview or missing:
        if missing:
            log.warning("Flow clips missing for scenes %s — preview only", sorted(set(missing)))
        base = None
        if not missing:
            base = base_video(ep, tl, work / "base.mp4")
        sheet = stills(tl, check_times(tl), base, config.OUTPUT_DIR / f"{ep['output_name']}_preview.jpg")
        log.info("Preview sheet: %s", sheet)
        return 0
    base = base_video(ep, tl, work / "base.mp4")
    video = compose(base, tl, work / "video.mp4")
    sfx = build_sfx(tl, work / "sfx.wav")
    mixed = mix(work / timings["voice"], sfx, tl, work / "mix.wav")
    run_cmd([config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", "-i", video, "-i", mixed,
             "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-bsf:v",
             "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:"
             "video_full_range_flag=0", "-colorspace", "bt709", "-color_primaries", "bt709",
             "-color_trc", "bt709", "-color_range", "tv", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
             "-t", f"{tl['duration']:.3f}", "-movflags", "+faststart", str(out)], "mux valluvar video")
    frames = config.OUTPUT_DIR / f"{ep['output_name']}_frames.jpg"
    contact_sheet(out, frames, tl["duration"], times=check_times(tl))
    ok = qc_report(out)
    for f in (base, video, sfx, mixed):
        Path(f).unlink(missing_ok=True)
    log.info("Valluvar Short ready: %s (%.1f s) — QC %s", out, media_duration(out), "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
                        handlers=[logging.StreamHandler(sys.stdout),
                                  logging.FileHandler(config.ROOT / "state" / "pipeline.log", encoding="utf-8")])
    sys.exit(run(Path(a.episode), a.preview))
