"""Talking Valluvar episode: Flow clips where the characters SAY their lines (Veo voice + lip-sync)
→ one finished Short with our captions, Kural card, pop-ups, sound effects and music.

    python src\\valluvar_engine\\talk.py literature\\valluvar\\kural_1_valluvar_talk_episode.json

  1. each clip is cut to its speech (a short breath kept before and after) — whisper finds the words
  2. the clips' own dialogue is the voice track (no TTS): lips and words always match
  3. captions / Kural card / pop-ups are timed to those spoken words (overlay.html, as build.py)
  4. a "cutaway" lets a voice continue over other footage (the sepia flashback)
  5. sound effects + soft flute under the dialogue (ducked), -14 LUFS, QC, frames sheet
Nothing is uploaded.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
from utils import media_duration, read_json, run_cmd, write_json_atomic  # noqa: E402

import build as vb  # noqa: E402  (overlay, compose, sfx, mix)

log = logging.getLogger("valluvar.talk")
FPS = 30
PRE, POST = 0.30, 0.45          # breath kept before the first word / after the last word
SR = 48000


def _clean(t: str) -> str:
    return " ".join(t.replace("|", " ").split())


def words_for(clip: Path, shot: dict, work: Path) -> dict:
    """Whisper the clip once (cached), match the script words to what was heard."""
    from align import _whisper, match_words

    text = " ".join(_clean(ln["ta"]) for ln in shot["lines"])
    cache = work / f"words_{shot['key']}.json"
    sig = [text, clip.stat().st_size]
    got = read_json(cache)
    if not got or got.get("sig") != sig:
        wav = work / f"{shot['key']}.16k.wav"
        run_cmd([config.FFMPEG_BIN, "-y", "-v", "error", "-i", clip, "-ac", 1, "-ar", 16000, wav], "clip audio")
        # Listen twice: with the script as a hint it can "hear" what it expects and skip real
        # words, so the hint-free pass is trusted unless it caught too little of the line.
        best = None
        for hint in (False, True):
            heard = _whisper(wav, text, no_prompt=not hint)
            times, share = match_words(text.split(), heard)
            log.info("%-9s %s pass: %3.0f%% — %s", shot["key"], "hinted" if hint else "plain",
                     share * 100, " ".join(w["w"] for w in heard)[:90])
            if best is None or (best["share"] < 0.7 and share > best["share"]):
                best = {"sig": sig, "times": times, "share": share, "heard": " ".join(w["w"] for w in heard),
                        "pass": "hinted" if hint else "plain"}
        wav.unlink(missing_ok=True)
        got = best
        write_json_atomic(cache, got)
    log.info("%-9s using the %s pass (%3.0f%%), speech %.2f-%.2f s", shot["key"], got.get("pass"),
             got["share"] * 100, got["times"][0][0], got["times"][-1][1])
    return got


def plan(ep: dict, work: Path) -> dict:
    """Cut points, the timeline for overlay.html, and the base-video pieces."""
    from motion_engine.build import _at, _parts

    clips = config.ROOT / ep["clips_dir"]
    t0, pieces, audio, caps, pops = 0.0, [], [], [], []
    panel = chapter = glow = label = None
    parts = {}
    for sh in ep["shots"]:
        src = clips / f"scene_{sh['clip']}.mp4"
        dur = media_duration(src)
        w = words_for(src, sh, work)
        times = w["times"]
        a = max(times[0][0] - PRE, 0.0) if sh.get("in") is None else sh["in"]
        b = min(times[-1][1] + POST, dur) if sh.get("out") is None else sh["out"]
        d = b - a
        # absolute word times, per line
        toks = [_clean(ln["ta"]).split() for ln in sh["lines"]]
        flat, k, lw = [], 0, []
        for tk in toks:
            ws = [[tok, round(t0 + s - a, 3), round(t0 + e - a, 3)] for tok, (s, e) in zip(tk, times[k:k + len(tk)])]
            lw.append(ws)
            flat += ws
            k += len(tk)
        end = t0 + d
        parts[sh["key"]] = [round(t0, 3), round(end, 3)]
        audio.append({"src": str(src), "in": a, "dur": d})
        cut = sh.get("cutaway")
        if cut:
            ct = _at(flat, cut["at"], -0.12) - t0
            pieces.append({"src": str(src), "from": a, "dur": ct})
            pieces.append({"src": str(config.ROOT / cut["src"]), "from": cut.get("from", 0.0), "dur": d - ct,
                           "grade": cut.get("grade")})
            if cut.get("label"):
                label = {"text": cut["label"], "start": round(t0 + ct, 3), "end": round(end - 0.1, 3)}
        else:
            pieces.append({"src": str(src), "from": a, "dur": d})
        if sh.get("kind") == "kural":
            role = {ln.get("role"): ws for ln, ws in zip(sh["lines"], lw)}
            chapter = {"start": role["chapter"][0][1], "end": role["chapter"][-1][2]}
            panel = {"start": round(role["kural1"][0][1] - 0.15, 3), "end": round(end + 0.6, 3),
                     "lines": [role["kural1"], role["kural2"]], "en_at": round(role["kural2"][-1][2] + 0.2, 3)}
            for ln, ws in zip(sh["lines"], lw):      # the chapter line still gets a caption
                if ln.get("role") == "chapter" and ws:
                    caps.append({"who": ln["speaker"], "words": ws, "en": ln.get("en", ""),
                                 "start": round(ws[0][1] - 0.12, 3), "end": round(ws[-1][2] + 0.3, 3)})
        else:
            for ln, ws in zip(sh["lines"], lw):
                k = 0
                for ta, en in _parts(ln):
                    n = len(_clean(ta).split())
                    pw = ws[k:k + n]
                    k += n
                    if pw:
                        nxt = ws[k][1] - 0.05 if k < len(ws) else min(pw[-1][2] + 0.6, end - 0.05)
                        caps.append({"who": ln["speaker"], "words": pw, "en": en,
                                     "start": round(pw[0][1] - 0.12, 3), "end": round(nxt, 3)})
        for p in sh.get("pops", []):
            pops.append({"text": p["text"], "t": _at(flat, p.get("at")), "dur": p.get("dur", 1.5),
                         "kind": p.get("kind", "")})
        if sh.get("glow_a"):
            g = sh["glow_a"]
            gt = vb._at_word(flat, g.get("at"), g.get("nth", 1))
            glow = {"t": gt, "end": round(min(gt + g.get("hold", 3.0), end - 0.1), 3), "y": g.get("y", 250),
                    "scale": g.get("scale", 0.6)}
        t0 = end
    for x, y in zip(caps, caps[1:]):
        x["end"] = min(x["end"], y["start"])
    # end card: the question stays on screen, words light up one by one
    ec = ep["endcard"]
    toks = _clean(ec["ta"]).split()
    span = min(2.6, ec["seconds"] - 0.8)
    ewords = [[tk, round(t0 + 0.45 + span * i / len(toks), 3), round(t0 + 0.45 + span * (i + 1) / len(toks), 3)]
              for i, tk in enumerate(toks)]
    total = round(t0 + ec["seconds"], 3)
    pieces.append({"src": None, "dur": ec["seconds"]})
    shots, acc = [], 0.0                                  # for the sfx: a whoosh on every cut
    for p in pieces:
        shots.append({"key": "", "start": round(acc, 3), "end": round(acc + p["dur"], 3)})
        acc += p["dur"]
    tl = {"duration": total, "fps": FPS, "shots": shots, "parts": parts, "caps": caps, "pops": pops,
          "panel": panel, "chapter": chapter, "glowA": glow, "label": label,
          "endcard": {"start": round(t0 - 0.05, 3), "words": ewords, "en": ec["en"]},
          "kural": ep["kural"], "brand": ep["brand"]}
    return {"tl": tl, "pieces": pieces, "audio": audio}


def base_video(pieces: list[dict], total: float, out: Path) -> Path:
    inputs, chains = [], []
    for i, p in enumerate(pieces):
        d = p["dur"]
        if p["src"] is None:
            inputs += ["-f", "lavfi", "-t", f"{d:.3f}", "-i", f"color=c=0x1A0E0A:s=1080x1920:r={FPS}"]
            chains.append(f"[{i}:v]format=yuv420p,setsar=1[v{i}]")
            continue
        avail = media_duration(Path(p["src"])) - p["from"]
        slow = min(max(d / avail, 1.0), 1.5)
        frames = max(int(d * FPS), 1)
        grade = {"sepia": ",hue=s=0.25,colorbalance=rs=0.20:gs=0.08:bs=-0.20:rm=0.12:gm=0.04:bm=-0.14:rh=0.06:bh=-0.10,"
                          "eq=contrast=0.95:brightness=0.03,noise=alls=7:allf=t,vignette=PI/5"}.get(p.get("grade"), "")
        inputs += ["-ss", f"{p['from']:.3f}", "-i", p["src"]]
        chains.append(f"[{i}:v]setpts=PTS*{slow:.4f},fps={FPS},tpad=stop_mode=clone:stop_duration=2,"
                      f"trim=duration={d:.3f},setpts=PTS-STARTPTS,scale=2160:3840:flags=lanczos,"
                      f"zoompan=z='1+0.03*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps={FPS}"
                      f"{grade},scale=out_color_matrix=bt709:out_range=tv,setsar=1,format=yuv420p[v{i}]")
    chains.append("".join(f"[v{i}]" for i in range(len(pieces))) + f"concat=n={len(pieces)}:v=1:a=0[out]")
    run_cmd([config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", *inputs, "-filter_complex",
             ";".join(chains), "-map", "[out]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "12",
             "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
             "-t", f"{total:.3f}", str(out)], "talk base video")
    return out


def dialogue(audio: list[dict], total: float, out: Path) -> Path:
    """The clips' own speech, cut like the picture, short fades at every join."""
    inputs, chains = [], []
    for i, a in enumerate(audio):
        inputs += ["-ss", f"{a['in']:.3f}", "-t", f"{a['dur']:.3f}", "-i", a["src"]]
        chains.append(f"[{i}:a]aresample={SR},aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS,"
                      f"afade=t=in:d=0.05,afade=t=out:st={max(a['dur'] - 0.08, 0):.3f}:d=0.08[a{i}]")
    chains.append("".join(f"[a{i}]" for i in range(len(audio))) + f"concat=n={len(audio)}:v=0:a=1,"
                  f"apad=whole_dur={total:.3f}[out]")
    run_cmd([config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", *inputs, "-filter_complex",
             ";".join(chains), "-map", "[out]", "-t", f"{total:.3f}", "-c:a", "pcm_s16le", str(out)],
            "talk dialogue")
    return out


def run(episode: Path) -> int:
    from qc import report as qc_report
    from renderer import contact_sheet

    ep = json.loads(Path(episode).read_text(encoding="utf-8"))
    work = config.TEMP_DIR / f"valluvar_{ep['number']}"
    work.mkdir(parents=True, exist_ok=True)
    missing = [s["clip"] for s in ep["shots"]
               if not (config.ROOT / ep["clips_dir"] / f"scene_{s['clip']}.mp4").exists()]
    if missing:
        log.error("Flow clips missing: %s — nothing built", missing)
        return 1
    pl = plan(ep, work)
    tl = pl["tl"]
    write_json_atomic(work / "timeline.json", tl)
    log.info("Duration %.1f s: %s", tl["duration"], ", ".join(f"{k} {a:.1f}-{b:.1f}" for k, (a, b) in tl["parts"].items()))
    out = config.OUTPUT_DIR / f"{ep['output_name']}.mp4"
    base = base_video(pl["pieces"], tl["duration"], work / "base.mp4")
    video = vb.compose(base, tl, work / "video.mp4")
    voice = dialogue(pl["audio"], tl["duration"], work / "dialogue.wav")
    sfx = vb.build_sfx(tl, work / "sfx.wav")
    mixed = vb.mix(voice, sfx, tl, work / "mix.wav")
    run_cmd([config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", "-i", video, "-i", mixed,
             "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-bsf:v",
             "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:"
             "video_full_range_flag=0", "-colorspace", "bt709", "-color_primaries", "bt709",
             "-color_trc", "bt709", "-color_range", "tv", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
             "-t", f"{tl['duration']:.3f}", "-movflags", "+faststart", str(out)], "mux talk video")
    times = [round((a + b) / 2, 2) for a, b in list(tl["parts"].values())[:7]] + [round(tl["duration"] - 0.6, 2)]
    contact_sheet(out, config.OUTPUT_DIR / f"{ep['output_name']}_frames.jpg", tl["duration"], times=times)
    ok = qc_report(out)
    for f in (base, video, voice, sfx, mixed):
        Path(f).unlink(missing_ok=True)
    log.info("Talking Valluvar Short ready: %s (%.1f s) — QC %s", out, media_duration(out), "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
                        handlers=[logging.StreamHandler(sys.stdout),
                                  logging.FileHandler(config.ROOT / "state" / "pipeline.log", encoding="utf-8")])
    sys.exit(run(Path(a.episode)))
