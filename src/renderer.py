"""FFmpeg assembly for a fast-paced Short:
- 5 story scenes (Google Flow clips, audio stripped with -an), each fitted to its
  narration beat (trim, or slow by up to 1.2x then hold the last frame);
- crisp hard cuts (or a tiny TRANSITION_SECONDS fade) placed just before each new line,
  on sentence starts where possible;
- the Kural opening shot always moves (slow 1.0 → 1.07 push-in), never a frozen frame;
  on the Free-tier hybrid plan it is the opener still, and the closing still pulls back;
- "fake multi-angle": a story shot held longer than PUNCHIN_MIN_HOLD is split on a phrase
  beat into a wide half and a tight 1.12x punch-in (0 extra Flow credits);
- light dim while the Kural is up → burned-in .ass captions → optional "AI visuals" badge;
- narration high-passed and normalised to -14 LUFS; optional theme BGM that dips to a
  "breath" just before the dialogue line and lifts under the punchline; optional chime at
  0.0 s and soft whoosh where the story starts → H.264/AAC 1080x1920@30.
  Missing BGM/SFX files are skipped silently.
Plus an ffprobe sanity check and a contact sheet (output/kural_<N>_frames.jpg) with the
safe-zone guides drawn on, for a 3-second visual audit.
"""
from __future__ import annotations

import logging
import math
import os
import subprocess
from functools import lru_cache
from pathlib import Path

import config
from utils import ffmpeg_filter_path, ffprobe_json, run_cmd

log = logging.getLogger("renderer")

BADGE_FONTS = [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / f
               for f in ("segoeuib.ttf", "arialbd.ttf", "arial.ttf")]


def pick_bgm(theme_id: str | None) -> Path | None:
    """assets/bgm/<theme audio_mood>.mp3 if present, else assets/bgm/flute_soft.mp3, else None."""
    if theme_id:
        try:
            from story_bible import load_themes
            mood = load_themes().get(theme_id, {}).get("audio_mood")
        except Exception as exc:  # noqa: BLE001
            log.warning("Could not read theme bible for BGM (%s)", exc)
            mood = None
        if mood:
            for ext in (".mp3", ".m4a", ".wav", ".ogg"):
                path = config.BGM_DIR / f"{mood}{ext}"
                if path.exists():
                    return path
    return config.BGM_FILE if config.BGM_FILE.exists() else None


def _kenburns(index: int, frames: int, motion: str | None = None) -> str:
    """zoompan expression for shot `index`: zoom in, pan right, zoom out, pan left.
    motion="push_in" (1.00 → KURAL_ZOOM_END) / "pull_out" (KURAL_ZOOM_END → 1.00): the
    centred moves for the 0-credit opener and closing stills."""
    if motion in ("push_in", "pull_out"):
        z = config.KURAL_ZOOM_END - 1.0
        expr = f"1+{z:.3f}*on/{frames}" if motion == "push_in" else f"{1 + z:.3f}-{z:.3f}*on/{frames}"
        return (f"zoompan=z='{expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}"
                f":s={config.VIDEO_W}x{config.VIDEO_H}:fps={config.VIDEO_FPS}")
    b, z, n = config.KENBURNS_BASE_ZOOM, config.KENBURNS_ZOOM, frames
    centre_x, centre_y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    motions = [
        (f"{b}+{z}*on/{n}", centre_x, centre_y),
        (f"{b}+{z}", f"(iw-iw/zoom)*on/{n}", centre_y),
        (f"{b}+{z}-{z}*on/{n}", centre_x, centre_y),
        (f"{b}+{z}", f"(iw-iw/zoom)*(1-on/{n})", centre_y),
    ]
    zx, xx, yx = motions[index % len(motions)]
    return (f"zoompan=z='{zx}':x='{xx}':y='{yx}':d={n}"
            f":s={config.VIDEO_W}x{config.VIDEO_H}:fps={config.VIDEO_FPS}")


def _groups(shots: list[dict]) -> list[list[int]]:
    """Consecutive shots that share a narration part."""
    groups: list[list[int]] = []
    for i, shot in enumerate(shots):
        if groups and shots[groups[-1][0]].get("part") == shot.get("part"):
            groups[-1].append(i)
        else:
            groups.append([i])
    return groups


def _seg_beats(segments: list[dict]) -> dict[str, list[tuple[float, bool]]]:
    from tts_subs import speech_beats

    out = {}
    for seg in segments:
        try:
            out[seg["key"]] = speech_beats(seg)
        except Exception as exc:  # noqa: BLE001 — beats are a nicety; fall back to even cuts
            log.debug("No speech beats for %s (%s)", seg.get("key"), exc)
            out[seg["key"]] = []
    return out


def cut_plan(shots: list[dict], segments: list[dict],
             total: float) -> tuple[list[float], dict[str, float]]:
    """(on-screen length of each shot, {narration part: time of the cut into it}).

    Each part's shots share that part's span: from its segment start (first group: 0) to
    the next group's start (last group: total). Cuts land CUT_LEAD before the new line
    (and T/2 earlier with a fade, so the fade is centred). Inside a part with several shots,
    cuts go on sentence starts where possible. Equal slots if parts/segments don't line up.
    """
    T, lead = config.XFADE_SECONDS, config.CUT_LEAD
    n = len(shots)
    equal = [total / n] * n
    seg_start = {s["key"]: s["start"] for s in segments}
    beats = _seg_beats(segments)
    groups = _groups(shots)
    starts = []
    for gi, group in enumerate(groups):
        part = shots[group[0]].get("part")
        if gi == 0:
            starts.append(0.0)
        elif part in seg_start:
            starts.append(max(seg_start[part] - lead, starts[-1] + 0.5))
        else:
            log.warning("No narration segment for part %r — using equal shot lengths", part)
            return equal, {}
    bounds = starts + [total]
    cuts = [0.0]
    for gi, group in enumerate(groups):
        a, b = bounds[gi], bounds[gi + 1]
        sentence_starts = [t - lead for t, first in beats.get(shots[group[0]].get("part"), [])
                           if first and a + 1.0 < t - lead < b - 1.0]
        for k in range(1, len(group)):
            even = a + (b - a) * k / len(group)
            near = min(sentence_starts, key=lambda t: abs(t - even), default=None)
            cuts.append(near if near is not None and abs(near - even) < (b - a) / 3 else even)
        cuts.append(b)
    cuts = [0.0] + [max(c - T / 2, 0.0) for c in cuts[1:-1]] + [total]
    slots = [cuts[i + 1] - cuts[i] for i in range(n)]
    if min(slots) < T + 0.3:
        log.warning("A story beat is shorter than %.1fs — using equal shot lengths", T + 0.3)
        return equal, {}
    part_cuts = {shots[g[0]].get("part"): max(st - T / 2, 0.0)
                 for g, st in zip(groups[1:], starts[1:])}
    return slots, part_cuts


def beat_slots(shots: list[dict], segments: list[dict], total: float) -> list[float]:
    return cut_plan(shots, segments, total)[0]


def punch_in_point(shot: dict, start: float, length: float, segments: list[dict]) -> float | None:
    """Where to cut a long story shot from wide to tight (seconds into the shot), or None.

    Only Flow story shots (not the Kural) held longer than PUNCHIN_MIN_HOLD; the cut goes on a
    phrase/sentence start near the middle, else exactly in the middle."""
    if shot.get("part") in (None, "kural") or not shot.get("fit") or length <= config.PUNCHIN_MIN_HOLD:
        return None
    lo, hi = config.PUNCHIN_MIN_PART, length - config.PUNCHIN_MIN_PART
    if hi <= lo:
        return None
    mid = length / 2
    best = None
    for times in _seg_beats(segments).values():
        for t, sentence in times:
            rel = t - config.CUT_LEAD - start
            if lo <= rel <= hi:
                score = abs(rel - mid) + (0 if sentence else 0.6)
                if best is None or score < best[0]:
                    best = (score, rel)
    return round(best[1], 3) if best else round(mid, 3)


def _fit_filter(shot: dict, length: float) -> str:
    """Flow clip → exactly `length` s: trim if long enough, else slow down by up to
    FLOW_MAX_SLOWDOWN and hold the last frame for the rest."""
    clip = float(shot.get("clip_duration") or 0)
    parts = ["setpts=PTS-STARTPTS"]
    if clip <= 0:
        return parts[0] + f",tpad=stop_mode=clone:stop_duration={length:.3f}"
    if clip < length:
        factor = min(length / clip, config.FLOW_MAX_SLOWDOWN)
        if factor > 1.001:
            parts.append(f"setpts={factor:.4f}*PTS")
        held = length - clip * factor
        if held > 0.01:
            parts.append(f"tpad=stop_mode=clone:stop_duration={held + 0.1:.3f}")
    return ",".join(parts)


def _zoom_crop(zoom: float, face_y: float = 0.5, anchor: str = "centre") -> str:
    """Crop the frame by `zoom` (before scaling up). face_y: 0 top … 1 bottom."""
    if zoom <= 1.0001:
        return ""
    w, h = f"trunc(iw/{zoom:.4f}/2)*2", f"trunc(ih/{zoom:.4f}/2)*2"
    if anchor == "top-left":
        return f",crop={w}:{h}:0:0"
    return f",crop={w}:{h}:(iw-ow)/2:(ih-oh)*{face_y:.3f}"


def _flow_chains(i: int, shot: dict, L: float, start: float, segments: list[dict]) -> list[str]:
    W, H, FPS = config.VIDEO_W, config.VIDEO_H, config.VIDEO_FPS
    fill = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
    base = (f"[{i}:v]{_fit_filter(shot, L)},fps={FPS},trim=duration={L:.3f},setpts=PTS-STARTPTS"
            f"{_zoom_crop(config.FLOW_CROP_ZOOM if shot.get('source') == 'flow_clip' else 1.0, 0.5, config.FLOW_CROP_ANCHOR)}")
    if shot.get("part") == "kural":
        # Slow push-in 1.0 → KURAL_ZOOM_END on a 2x canvas (smooth, no zoompan jitter).
        frames = max(math.ceil(L * FPS), 1)
        z = config.KURAL_ZOOM_END - 1.0
        return [f"{base},scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,"
                f"crop={W * 2}:{H * 2},zoompan=z='1+{z:.3f}*on/{frames}':x='iw/2-(iw/zoom/2)'"
                f":y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},setsar=1,format=yuv420p[v{i}]"]
    split = punch_in_point(shot, start, L, segments)
    if split is None:
        return [f"{base},{fill},format=yuv420p[v{i}]"]
    tight = _zoom_crop(config.PUNCHIN_ZOOM, config.PUNCHIN_FACE_Y)
    return [f"{base},split=2[s{i}a][s{i}b]",
            f"[s{i}a]trim=end={split:.3f},setpts=PTS-STARTPTS,{fill},format=yuv420p[p{i}a]",
            f"[s{i}b]trim=start={split:.3f},setpts=PTS-STARTPTS{tight},{fill},format=yuv420p[p{i}b]",
            f"[p{i}a][p{i}b]concat=n=2:v=1:a=0[v{i}]"]


def _video_inputs(shots: list[dict], slots: list[float],
                  segments: list[dict] | None = None) -> tuple[list, list[str]]:
    W, H, FPS, ss = config.VIDEO_W, config.VIDEO_H, config.VIDEO_FPS, config.KENBURNS_SUPERSAMPLE
    T = config.XFADE_SECONDS
    segments = segments or []
    lengths = [s + T for s in slots[:-1]] + [slots[-1]]  # with a fade, shots overlap the next
    starts = [sum(slots[:i]) for i in range(len(slots))]
    inputs: list = []
    chains: list[str] = []
    for i, (shot, L) in enumerate(zip(shots, lengths)):
        if shot["kind"] == "video" and shot.get("fit"):
            # Flow scene clip: never loop it, never keep its audio. "max_seconds": use only
            # the start of it (e.g. the first 4 s of an earlier clip as the opener).
            cap = ["-t", f"{shot['max_seconds']:.3f}"] if shot.get("max_seconds") else []
            inputs += ["-an", *cap, "-i", shot["path"]]
            chains += _flow_chains(i, shot, L, starts[i], segments)
        elif shot["kind"] == "video":
            inputs += ["-an", "-stream_loop", "-1", "-ss", f"{shot.get('start', 0):.2f}",
                       "-i", shot["path"]]
            chains.append(
                f"[{i}:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                f"setsar=1,fps={FPS},trim=duration={L:.3f},setpts=PTS-STARTPTS,"
                f"format=yuv420p[v{i}]")
        else:
            frames = math.ceil(L * FPS) + 1
            inputs += ["-i", shot["path"]]
            chains.append(
                f"[{i}:v]scale={W * ss}:{H * ss}:force_original_aspect_ratio=increase,"
                f"crop={W * ss}:{H * ss},setsar=1,{_kenburns(i, frames, shot.get('motion'))},"
                f"trim=duration={L:.3f},setpts=PTS-STARTPTS,fps={FPS},format=yuv420p[v{i}]")
    for i in range(len(shots)):  # one timebase for every shot (zoompan/concat/trim differ)
        chains.append(f"[v{i}]fps={FPS},settb=1/{FPS},setpts=PTS-STARTPTS[n{i}]")
    if T <= 0:  # crisp hard cuts
        chains.append("".join(f"[n{i}]" for i in range(len(shots))) +
                      f"concat=n={len(shots)}:v=1:a=0[base]")
        return inputs, chains
    last, offset = "n0", 0.0
    for i in range(1, len(shots)):
        offset += slots[i - 1]
        chains.append(f"[{last}][n{i}]xfade=transition=fade:duration={T}"
                      f":offset={offset:.3f}[x{i}]")
        last = f"x{i}"
    chains.append(f"[{last}]null[base]")
    return inputs, chains


def _badge_filter(work_dir: Path) -> str | None:
    """Small bottom-right 'AI visuals' credit (FLOW_CORNER_BADGE=true)."""
    font = next((f for f in BADGE_FONTS if f.exists()), config.FONT_FILE)
    text_file = work_dir / "badge.txt"
    text_file.write_text(config.FLOW_CORNER_BADGE_TEXT, encoding="utf-8")
    return (f"drawtext=fontfile='{ffmpeg_filter_path(font)}'"
            f":textfile='{ffmpeg_filter_path(text_file)}'"
            ":fontsize=26:fontcolor=white@0.75:box=1:boxcolor=black@0.35:boxborderw=10"
            ":x=w-tw-36:y=h-th-60")


FX_PEAK = {"light_leak_gold": 0.8, "sparkles_gold": 0.3}  # when each overlay is brightest (s)


def fx_plan(fx: list | None, part_cuts: dict, segments: list[dict], total: float) -> list[dict]:
    """Glow overlays to blend in: [{"path", "start", "name"}].

    fx None = the default: a gold light leak peaking on the cut into the hook, sparkles as the
    punchline starts. A script may give its own list of {"file", "at", "offset"} ("at" = a
    narration part, which means the cut into it, or seconds); [] = none."""
    if not config.FX_OVERLAYS:
        return []
    if fx is None:
        fx = [{"file": "light_leak_gold", "at": "hook_line"},
              {"file": "sparkles_gold", "at": next((p for p in ("punchline", "closing_line")
                                                    if any(s["key"] == p for s in segments)), None)}]
    seg_start = {s["key"]: s["start"] for s in segments}
    out = []
    for item in fx:
        name = str(item.get("file", "")).removesuffix(".mp4")
        path = config.FX_DIR / f"{name}.mp4"
        at = item.get("at")
        if isinstance(at, (int, float)):
            t = float(at)
        elif at in part_cuts:
            t = part_cuts[at]
        elif at in seg_start:
            t = seg_start[at]
        else:
            continue
        if not path.exists():
            log.warning("Overlay %s missing — run: python tools/make_fx.py", path.name)
            continue
        start = t - FX_PEAK.get(name, 0.0) + float(item.get("offset", 0.0))
        start = min(max(start, 0.0), max(total - 1.0, 0.0))
        out.append({"path": path, "start": round(start, 3), "name": name})
    return out


def _fx_chains(fx: list[dict], first_idx: int, total: float) -> tuple[list, list]:
    """Inputs + filter chains that screen-blend the overlays onto [base] → [basefx]."""
    W, H, FPS = config.VIDEO_W, config.VIDEO_H, int(config.VIDEO_FPS)
    inputs, chains, labels = [], [], []
    for k, item in enumerate(fx):
        inputs += ["-i", item["path"]]
        chains.append(f"[{first_idx + k}:v]fps={FPS},scale={W // 2}:{H // 2},format=gbrp,"
                      f"setpts=PTS-STARTPTS,tpad=start_duration={item['start']:.3f}:color=black,"
                      f"tpad=stop=-1:color=black,trim=duration={total:.3f},settb=1/{FPS}[fx{k}]")
        labels.append(f"fx{k}")
    while len(labels) > 1:  # overlays that overlap simply add their light
        a, b = labels.pop(0), labels.pop(0)
        chains.append(f"[{a}][{b}]blend=all_mode=screen[{a}{b}]")
        labels.insert(0, f"{a}{b}")
    chains.append(f"[{labels[0]}]scale={W}:{H},format=gbrp[fxall]")
    chains.append(f"[base]format=gbrp[basergb]")
    chains.append(f"[basergb][fxall]blend=all_mode=screen:all_opacity={config.FX_OPACITY},"
                  f"format=yuv420p[basefx]")
    return inputs, chains


def _build_command(timings: dict, manifest: dict, voice: Path, ass_path: Path,
                   out_path: Path, bgm_file: Path | None = None, fx: list | None = None) -> list:
    shots = manifest["shots"]
    total = timings["duration"] + config.TAIL_SECONDS
    slots, part_cuts = cut_plan(shots, timings["segments"], total)
    inputs, chains = _video_inputs(shots, slots, timings["segments"])
    next_idx = len(shots)
    base = "base"
    overlays = fx_plan(fx, part_cuts, timings["segments"], total)
    if overlays:
        fx_in, fx_chains = _fx_chains(overlays, next_idx, total)
        inputs += fx_in
        chains += fx_chains
        next_idx += len(overlays)
        base = "basefx"
        log.info("Overlays: %s", ", ".join(f"{o['name']} @ {o['start']:.1f}s" for o in overlays))

    # Light dim while the Kural is on screen, then captions (the Kural card lives in the .ass).
    kural_seg = next((s for s in timings["segments"] if s["key"] == "kural"), None)
    post = []
    if kural_seg and config.KURAL_DIM_OPACITY > 0:
        post.append(f"drawbox=x=0:y=0:w=iw:h=ih:color=black@{config.KURAL_DIM_OPACITY}:t=fill"
                    f":enable='lte(t,{kural_seg['end']:.2f})'")  # from frame 1, like the card
    subs = f"subtitles=filename='{ffmpeg_filter_path(ass_path)}'"
    if config.FONTS_DIR.is_dir():
        subs += f":fontsdir='{ffmpeg_filter_path(config.FONTS_DIR)}'"
    post.append(subs)
    if config.FLOW_CORNER_BADGE and any(sh.get("source") == "flow_override" for sh in shots):
        post.append(_badge_filter(ass_path.parent))
    post.append("setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv")
    chains.append(f"[{base}]{','.join(post)}[vout]")

    a_in, a_chains = _audio_graph(timings, voice, bgm_file, overlays, part_cuts, total, next_idx)
    gain = _mix_gain(timings, voice, bgm_file, overlays, part_cuts, total)
    if abs(gain) >= 0.1:
        a_chains[-1] = a_chains[-1].replace("alimiter=", f"volume={gain:.2f}dB,alimiter=")
    inputs += a_in
    chains += a_chains

    return [
        config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", ";".join(chains),
        "-map", "[vout]", "-map", "[aout]",
        "-t", f"{total:.3f}", "-r", config.VIDEO_FPS,
        "-c:v", "libx264", "-preset", config.X264_PRESET, "-crf", config.X264_CRF,
        "-pix_fmt", "yuv420p", "-profile:v", "high",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart",
        out_path,
    ]


def _mix_gain(timings: dict, voice: Path, bgm_file, overlays: list, part_cuts: dict,
              total: float) -> float:
    """dB to add so the finished mix (voice + music + sounds) lands at MIX_TARGET_LUFS:
    the audio alone is mixed once (a few seconds) and measured."""
    import re

    a_in, a_chains = _audio_graph(timings, voice, bgm_file, overlays, part_cuts, total, 0)
    a_chains[-1] = a_chains[-1].replace("[aout]", "[pre];[pre]ebur128=framelog=quiet[aout]")
    try:
        proc = run_cmd([config.FFMPEG_BIN, "-hide_banner", "-nostats", *a_in, "-filter_complex",
                        ";".join(a_chains), "-map", "[aout]", "-t", f"{total:.3f}", "-f", "null", "-"],
                       "measure mix loudness")
        measured = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", proc.stderr)[-1])
    except Exception as exc:  # noqa: BLE001 — never block a render on a measurement
        log.warning("Mix loudness measurement failed (%s) — no correction", exc)
        return 0.0
    gain = max(min(config.MIX_TARGET_LUFS - measured, 6.0), -6.0)
    log.info("Mix: %.1f LUFS → %+.1f dB to %.0f LUFS", measured, gain, config.MIX_TARGET_LUFS)
    return gain


def _audio_graph(timings: dict, voice: Path, bgm_file, overlays: list, part_cuts: dict,
                 total: float, next_idx: int) -> tuple[list, list]:
    """Inputs + chains for the sound (inputs numbered from next_idx) ending in [aout]."""
    inputs, chains = [], []
    # Audio: voice (high-pass + -14 LUFS, padded to full length) + optional BGM + SFX.
    fmt = "aresample=48000,aformat=channel_layouts=stereo"
    inputs += ["-i", voice]
    chains.append(f"[{next_idx}:a]{voice_filter(voice)},apad=whole_dur={total:.3f}[voice]")
    next_idx += 1
    mix = ["voice"]

    if bgm_file and Path(bgm_file).exists():
        log.info("BGM: %s", Path(bgm_file).name)
        inputs += ["-stream_loop", "-1", "-i", bgm_file]
        fade_out = max(total - config.BGM_FADE_OUT, 0)
        chains.append(f"[{next_idx}:a]{fmt},atrim=0:{total:.3f},asetpts=PTS-STARTPTS,"
                      f"volume='{bgm_curve(timings['segments'])}':eval=frame,"
                      f"afade=t=in:st=0:d={config.BGM_FADE_IN},"
                      f"afade=t=out:st={fade_out:.3f}:d={config.BGM_FADE_OUT}[bgm]")
        next_idx += 1
        if config.BGM_DUCKING:
            chains.append("[voice]asplit=2[vmain][vsc]")
            chains.append("[bgm][vsc]sidechaincompress=threshold=0.03:ratio=4:attack=15:release=350[bgmd]")
            mix = ["vmain", "bgmd"]
        else:
            mix.append("bgm")
    else:
        log.info("No BGM file in %s — voice only", config.BGM_DIR)

    if config.CHIME_FILE.exists():  # at 0.0 s, with the Kural card (voice starts after a lead-in)
        inputs += ["-i", config.CHIME_FILE]
        chains.append(f"[{next_idx}:a]{fmt},volume={config.CHIME_VOLUME},atrim=0:{total:.3f}[chime]")
        next_idx += 1
        mix.append("chime")

    story_cut = next((part_cuts[p] for p in ("story_beat", "story_setup") if p in part_cuts), None)
    if config.WHOOSH_FILE.exists() and story_cut is not None:  # soft whoosh into the story
        inputs += ["-i", config.WHOOSH_FILE]
        ms = int(max(story_cut - 0.12, 0) * 1000)
        chains.append(f"[{next_idx}:a]{fmt},volume={config.WHOOSH_VOLUME},adelay={ms}:all=1,"
                      f"atrim=0:{total:.3f}[whoosh]")
        mix.append("whoosh")
        next_idx += 1

    # Impact as the headline word lands; a shimmer with each sparkle overlay.
    hits = []
    from tts_subs import headlines_of

    heads = headlines_of(timings) if config.HEADLINE else []
    if heads and config.IMPACT_FILE.exists():  # one word: a full hit; several pops: soft ones
        volume = config.IMPACT_VOLUME if len(heads) == 1 else config.HEADLINE_POP_VOLUME
        for k, head in enumerate(heads):
            hits.append((config.IMPACT_FILE, volume, head["start"] + 0.10, f"impact{k}"))
    for k, o in enumerate(overlays):
        if o["name"].startswith("sparkles") and config.SHIMMER_FILE.exists():
            hits.append((config.SHIMMER_FILE, config.SHIMMER_VOLUME, o["start"], f"shimmer{k}"))
    for path, volume, at, label in hits:
        inputs += ["-i", path]
        chains.append(f"[{next_idx}:a]{fmt},volume={volume},adelay={int(max(at, 0) * 1000)}:all=1,"
                      f"atrim=0:{total:.3f}[{label}]")
        mix.append(label)
        next_idx += 1

    if len(mix) == 1:
        chains.append(f"[{mix[0]}]alimiter=limit=0.87[aout]")
    else:
        chains.append("".join(f"[{m}]" for m in mix) +
                      f"amix=inputs={len(mix)}:duration=first:dropout_transition=0:normalize=0,"
                      "alimiter=limit=0.87[aout]")  # ≈ -1.2 dBFS: true peak stays ≤ -0.9
    return inputs, chains


def _integrated_lufs(voice: Path, chain: str) -> float:
    proc = run_cmd([config.FFMPEG_BIN, "-hide_banner", "-nostats", "-i", voice, "-af",
                    f"{chain},ebur128", "-f", "null", "-"], "measure voice loudness")
    import re

    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", proc.stderr)[-1])


def voice_filter(voice: Path) -> str:
    """Cached per voice file (the measurement takes a few seconds)."""
    voice = Path(voice)
    return _voice_filter(str(voice), voice.stat().st_mtime if voice.exists() else 0.0)


@lru_cache(maxsize=8)
def _voice_filter(voice_path: str, _mtime: float) -> str:
    """VOICE_MIX_FILTER (high-pass + loudnorm -14) followed by a measured correction gain and
    a true-peak limiter, so the narration really lands at VOICE_TARGET_LUFS.

    (Single-pass loudnorm falls short on TTS voices with sharp peaks; the correction is
    measured on this exact voice, then checked once more.)"""
    voice = Path(voice_path)
    fmt = "aresample=48000,aformat=channel_layouts=stereo"
    base = f"{config.VOICE_MIX_FILTER},{fmt}" if config.VOICE_MIX_FILTER else fmt
    limiter = f"alimiter=limit={10 ** (config.VOICE_TRUE_PEAK / 20):.3f}:level=false"
    try:
        gain = config.VOICE_TARGET_LUFS - _integrated_lufs(voice, base)
        chain = f"{base},volume={gain:.2f}dB,{limiter}"
        gain += config.VOICE_TARGET_LUFS - _integrated_lufs(voice, chain)  # limiter correction
        chain = f"{base},volume={gain:.2f}dB,{limiter}"
        log.info("Voice: %+.1f dB correction → %.0f LUFS", gain, config.VOICE_TARGET_LUFS)
        return chain
    except Exception as exc:  # noqa: BLE001 — never block a render on a measurement
        log.warning("Voice loudness measurement failed (%s) — using the filter as-is", exc)
        return base


def bgm_curve(segments: list[dict]) -> str:
    """ffmpeg volume expression (t in seconds): BGM_VOLUME → ramps down to BGM_DROP_VOLUME
    over the 0.5 s before the dialogue line → stays low under it → rises over 0.6 s to
    BGM_PUNCH_VOLUME when the punchline starts. Parts that don't exist are skipped."""
    start = {s["key"]: s["start"] for s in segments}
    base, drop, punch = config.BGM_VOLUME, config.BGM_DROP_VOLUME, config.BGM_PUNCH_VOLUME
    d = start.get("dialogue_line")
    p = start.get("punchline", start.get("closing_line"))
    pieces: list[tuple[float, str]] = []  # (until t, expression)
    low = base
    if d is not None:
        a = max(d - 0.5, 0.0)
        pieces += [(a, f"{base}"), (d, f"{base}+({drop}-{base})*(t-{a:.3f})/{d - a:.3f}")]
        low = drop
    if p is not None:
        pieces += [(p, f"{low}"), (p + 0.6, f"{low}+({punch}-{low})*(t-{p:.3f})/0.6")]
        tail = f"{punch}"
    else:
        tail = f"{low}"
    expr = tail
    for until, value in reversed(pieces):
        expr = f"if(lt(t\\,{until:.3f})\\,{value}\\,{expr})"
    return expr


def contact_sheet(video: Path, out_jpg: Path, duration: float, cols: int = 4,
                  rows: int = 2, times: list[float] | None = None) -> Path | None:
    """A cols×rows grid of frames across the video with the safe-zone guides drawn on:
    green = caption box (≤760 px wide, bottom at MarginV), cyan = header top line,
    yellow = Kural width, magenta = Reels/Shorts central 1080x1440 band (mode both)."""
    import io

    from PIL import Image, ImageDraw

    W, H = config.VIDEO_W, config.VIDEO_H
    n = cols * rows
    times = list(times)[:n] if times else [0.1 + (duration - 0.4) * i / (n - 1) for i in range(n)]
    cap_l = (W - config.CAPTION_MAX_WIDTH) // 2
    cap_r = W - cap_l
    cap_b = H - config.SUB_MARGIN_V
    kur_l = (W - config.KURAL_MAX_WIDTH) // 2
    thumb_w, thumb_h = W // 4, H // 4
    sheet = Image.new("RGB", (cols * thumb_w, rows * thumb_h), "black")
    for i, t in enumerate(times):
        proc = subprocess.run([config.FFMPEG_BIN, "-hide_banner", "-loglevel", "error", "-ss",
                               f"{t:.2f}", "-i", str(video), "-frames:v", "1", "-f", "image2pipe",
                               "-vcodec", "png", "-"], capture_output=True, timeout=60)
        if proc.returncode or not proc.stdout:
            log.warning("Contact sheet: no frame at %.1fs", t)
            continue
        frame = Image.open(io.BytesIO(proc.stdout)).convert("RGBA")
        over = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(over)
        green, cyan, yellow, magenta = (60, 255, 90, 200), (60, 220, 255, 200), (255, 220, 60, 150), (255, 60, 220, 170)
        d.line([(cap_l, config.HEADER_Y), (cap_l, cap_b)], fill=green, width=4)
        d.line([(cap_r, config.HEADER_Y), (cap_r, cap_b)], fill=green, width=4)
        d.line([(cap_l, cap_b), (cap_r, cap_b)], fill=green, width=4)
        d.line([(0, config.HEADER_Y), (W, config.HEADER_Y)], fill=cyan, width=4)
        d.line([(kur_l, H // 2 - 200), (kur_l, H // 2 + 200)], fill=yellow, width=3)
        d.line([(W - kur_l, H // 2 - 200), (W - kur_l, H // 2 + 200)], fill=yellow, width=3)
        if config.SAFE_ZONE_MODE == "both":
            band = (H - 1440) // 2
            d.rectangle([(2, band), (W - 3, H - band)], outline=magenta, width=4)
        frame = Image.alpha_composite(frame, over).convert("RGB")
        label = ImageDraw.Draw(frame)
        label.rectangle([(0, 0), (190, 56)], fill=(0, 0, 0))
        label.text((14, 8), f"{t:5.1f}s", fill=(255, 255, 255), font_size=40)
        sheet.paste(frame.resize((thumb_w, thumb_h)), ((i % cols) * thumb_w, (i // cols) * thumb_h))
    sheet.save(out_jpg, "JPEG", quality=88)
    log.info("Contact sheet: %s", out_jpg)
    return out_jpg


def render_video(timings: dict, manifest: dict, work_dir: Path, out_path: Path,
                 bgm_file: Path | None = None, fx: list | None = None) -> Path:
    """Render the final MP4 (written to a .partial file, then renamed). fx: the script's
    overlay list (None = default overlays, [] = none)."""
    voice = work_dir / timings["voice"]
    ass_path = work_dir / "captions.ass"
    if not config.FONT_FILE.exists():
        log.warning("Font %s missing — Tamil may not shape correctly", config.FONT_FILE)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    partial = out_path.with_name(out_path.stem + ".partial.mp4")
    cmd = _build_command(timings, manifest, voice, ass_path, partial, bgm_file, fx)
    log.info("Rendering %s (%.1fs, %d shots)…", out_path.name,
             timings["duration"] + config.TAIL_SECONDS, len(manifest["shots"]))
    run_cmd(cmd, "ffmpeg render", timeout=3600)
    os.replace(partial, out_path)
    log.info("Rendered %s (%.1f MB)", out_path, out_path.stat().st_size / 1e6)
    return out_path


def sanity_check(path: Path) -> dict:
    """Verify the MP4 exists, is 1080x1920, has audio, and is 20–59 s long."""
    path = Path(path)
    if not path.exists() or path.stat().st_size == 0:
        raise ValueError(f"Output video missing or empty: {path}")
    info = ffprobe_json(path)
    video = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    audio = next((s for s in info["streams"] if s.get("codec_type") == "audio"), None)
    duration = float(info["format"].get("duration", 0))
    problems = []
    if not video:
        problems.append("no video stream")
    elif (video.get("width"), video.get("height")) != (config.VIDEO_W, config.VIDEO_H):
        problems.append(f"resolution {video.get('width')}x{video.get('height')}")
    if not audio:
        problems.append("no audio stream")
    if not config.SANITY_MIN_SECONDS <= duration <= config.SANITY_MAX_SECONDS:
        problems.append(f"duration {duration:.1f}s outside "
                        f"{config.SANITY_MIN_SECONDS:.0f}-{config.SANITY_MAX_SECONDS:.0f}s")
    if problems:
        raise ValueError(f"Sanity check failed for {path.name}: {', '.join(problems)}")
    log.info("Sanity check OK: %dx%d, %.1fs, audio present",
             video["width"], video["height"], duration)
    return {"duration": duration, "width": video["width"], "height": video["height"]}
