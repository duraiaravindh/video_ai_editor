"""CLI orchestrator: lockfile, resumable per-Kural state machine, dry-run.

Usage (from the project folder):
    python src\\main.py --dry-run --kural 1   # build kural_1.mp4, no upload
    python src\\main.py                       # next pending Kural, upload Unlisted
    python src\\main.py --count 2             # two Kurals this run
    python src\\main.py --auth                # one-time YouTube OAuth in the browser
    python src\\main.py --reset --kural 1     # forget cached work for Kural 1
    python src\\main.py --test-tts --kural 1  # ONLY the Gemini voice → output\\kural_1_tts_test.wav

Literature episodes (hand-written script + own clips, e.g. Silappatikaram):
    python src\\main.py --dry-run --lit literature\\silappatikaram\\short1.json

Google Flow (story scene clips):
    python src\\main.py --flow-login                 # sign in yourself, in a separate Chrome profile
    python src\\main.py --flow-characters            # descriptions to create the 4 characters in Flow
    python src\\main.py --flow-dry-run --kural 2     # set + verify settings, type prompt 1, no Generate
    python src\\main.py --flow-inspect               # Playwright inspector, to fix selectors
    python src\\main.py --dry-run --use-flow --kural 2
    add --allow-broll-fallback to fill missing scenes from assets/broll_library/
"""
from __future__ import annotations

import argparse
import logging
import os
import re
import shutil
import sys
import time
from datetime import datetime

import config
from utils import NonRetryableError, check_binaries, read_json, setup_logging, write_json_atomic

log = logging.getLogger("main")

STAGES = ["pending", "script_ok", "audio_ok", "visuals_ok", "rendered_ok", "uploaded"]
SCHEDULE_KEY = "_last_publish_at"  # progress.json: the latest scheduled publish time (UTC)
RECENT_KEY = "_broll_recent"  # progress.json: library files used by recent videos, oldest first


def _rel_path(path: str) -> str:
    try:
        return str(os.path.relpath(path, config.ROOT)).replace("\\", "/")
    except ValueError:  # different drive
        return str(path).replace("\\", "/")


# --------------------------------------------------------------------------- dataset
def _pick(rec: dict, *keys: str, default=None):
    for key in keys:
        if rec.get(key) not in (None, ""):
            return rec[key]
    return default


def load_dataset() -> dict[int, dict]:
    """Load thirukkural.json (list or {"kurals": [...]}) and normalise common field names."""
    raw = read_json(config.DATASET_FILE)
    if raw is None:
        raise NonRetryableError(f"Dataset not found: {config.DATASET_FILE}")
    records = raw.get("kurals", raw.get("kural", [])) if isinstance(raw, dict) else raw
    dataset = {}
    for rec in records:
        num = int(_pick(rec, "number", "id", "Number", "kural_no"))
        dataset[num] = {
            "number": num,
            "line1": str(_pick(rec, "line1", "Line1")).strip(),
            "line2": str(_pick(rec, "line2", "Line2")).strip(),
            "meaning": _pick(rec, "meaning", "mv", "Meaning", "sp", "mk", default=""),
            "chapter": _pick(rec, "chapter", "adhikaram", "chapter_ta", default=""),
            "section": _pick(rec, "section", "paal", default=""),
            "translation": _pick(rec, "translation", "Translation", "explanation", default=""),
        }
    return dataset


# --------------------------------------------------------------------------- lockfile
def _pid_alive(pid: int) -> bool:
    """Is this process still running? (Read-only check: never signals the process.)"""
    if os.name == "nt":
        import ctypes
        k32 = ctypes.windll.kernel32
        handle = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(handle, ctypes.byref(code))
        k32.CloseHandle(handle)
        return bool(ok) and code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def acquire_lock() -> bool:
    lock = config.LOCK_FILE
    lock.parent.mkdir(parents=True, exist_ok=True)
    if lock.exists():
        age_hours = (time.time() - lock.stat().st_mtime) / 3600
        found = re.search(r"pid=(\d+)", lock.read_text(encoding="utf-8", errors="replace"))
        if found and not _pid_alive(int(found.group(1))):
            log.warning("Removing lock left by run %s (that process is no longer running)", found.group(1))
        elif age_hours < config.LOCK_STALE_HOURS:
            return False
        else:
            log.warning("Removing stale lock (%.1f h old, probably a crashed run)", age_hours)
        lock.unlink(missing_ok=True)
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(f"pid={os.getpid()} started={datetime.now().isoformat(timespec='seconds')}\n")
    return True


def release_lock() -> None:
    config.LOCK_FILE.unlink(missing_ok=True)


# --------------------------------------------------------------------------- state
def load_progress() -> dict:
    return read_json(config.PROGRESS_FILE, {}) or {}


def save_progress(progress: dict) -> None:
    write_json_atomic(config.PROGRESS_FILE, progress)


def _entry(progress: dict, num: int) -> dict:
    return progress.setdefault(str(num), {"stage": "pending", "status": "pending", "fail_count": 0})


def _mark(progress: dict, num: int, **fields) -> None:
    entry = _entry(progress, num)
    entry.update(fields)
    if "stage" in fields:
        entry["status"] = fields["stage"]
    entry["updated"] = datetime.now().isoformat(timespec="seconds")
    save_progress(progress)


def kural_ready(num: int) -> bool:
    """Prepared for hands-free assembly: a current-format script and all 5 valid Flow clips."""
    from script_gen import is_current_format
    from visuals import missing_flow_scenes

    script = read_json(config.kural_temp_dir(num) / "script.json")
    return bool(is_current_format(script)) and not missing_flow_scenes(num, script)


def pick_kurals(dataset: dict, progress: dict, count: int, ready_only: bool = False,
                skip_rendered: bool = False) -> list[int]:
    picked = []
    for num in sorted(dataset):
        entry = progress.get(str(num), {})
        if entry.get("stage") == "uploaded":
            continue
        if entry.get("fail_count", 0) >= config.MAX_FAILS_PER_KURAL:
            continue
        if skip_rendered and entry.get("stage") == "rendered_ok" and \
                config.output_video_path(num).exists() and kural_ready(num):
            continue  # already prepared and waiting for upload
        if ready_only and not kural_ready(num):
            continue
        picked.append(num)
        if len(picked) >= count:
            break
    return picked


# --------------------------------------------------------------------------- literature
def load_literature(path: str) -> tuple[dict, dict]:
    """A literature episode file → (verse record shaped like a Kural, script).

    The file holds the hand-written script (never sent to Gemini for rewriting), the verse
    lines for the card, the card's badge, the episode's own cast voices and an id number
    (2001+, outside the 1-1330 Kurals) that names its temp/, output/ and flow_override/ folders."""
    from pathlib import Path

    from story_bible import add_episode_characters

    file = Path(path)
    if not file.is_absolute():
        file = config.ROOT / file
    data = read_json(file)
    if not data:
        raise NonRetryableError(f"Literature file not found or empty: {file}")
    num = int(data["number"])
    if num <= 1330:
        raise NonRetryableError(f"{file.name}: number must be above 1330 (it names the work folders)")
    lines = [l.strip() for l in data["verse_lines"] if l.strip()]
    record = {"number": num, "line1": lines[0], "line2": " ".join(lines[1:]), "lines": lines,
              "meaning": data.get("meaning", ""), "chapter": "", "section": data.get("work", ""),
              "translation": "", "badge": data.get("badge", data.get("work", "")), "literature": True}
    add_episode_characters(data.get("characters", {}))
    script = dict(data["script"])
    if data.get("theme"):
        from story_bible import add_episode_theme

        add_episode_theme(script.get("theme_id", ""), data["theme"])
    script["kural"] = "\n".join(lines)
    return record, script


def stage_literature(record: dict, script: dict, progress: dict) -> None:
    """Save the episode's script as temp/kural_<N>/script.json; an edited script resets the
    episode so the voice and video are made again."""
    path = config.kural_temp_dir(record["number"]) / "script.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if read_json(path) != script:
        write_json_atomic(path, script)
        _mark(progress, record["number"], stage="script_ok")
        log.info("Literature script saved to %s", _rel_path(path))


# --------------------------------------------------------------------------- pipeline
def ensure_script(kural: dict) -> dict:
    """Saved script.json if it is in the current format, else a fresh one (for --flow-dry-run)."""
    from script_gen import generate_script, is_current_format

    path = config.kural_temp_dir(kural["number"]) / "script.json"
    saved = read_json(path) if path.exists() else None
    if is_current_format(saved):
        return saved
    path.parent.mkdir(parents=True, exist_ok=True)
    script = generate_script(kural)
    write_json_atomic(path, script)
    return script


def process_kural(kural: dict, progress: dict, dry_run: bool, use_flow: bool = False,
                  allow_broll: bool = False, flow_budget: dict | None = None,
                  rerender: bool = False, force_peak: bool = False,
                  force_scenes: tuple[int, ...] = ()) -> bool:
    """Run (or resume) every step for one Kural. Returns True on success.

    rerender: rebuild captions + video from the saved script, voice and clips (no credits)."""
    from renderer import contact_sheet, pick_bgm, render_video, sanity_check
    from script_gen import generate_script, is_current_format
    from tts_subs import (ScriptLengthError, audio_source_signature, build_ass, synthesize_voice,
                          voice_limits, write_reading_script)
    from visuals import prepare_visuals, visuals_stale

    num = kural["number"]
    work = config.kural_temp_dir(num)
    work.mkdir(parents=True, exist_ok=True)
    entry = _entry(progress, num)
    script_path, timings_path = work / "script.json", work / "timings.json"
    ass_path, voice_path = work / "captions.ass", work / "voice.wav"
    visuals_path, out_path = work / "visuals.json", config.output_video_path(num)

    def done(stage: str, *files) -> bool:
        return (STAGES.index(entry.get("stage", "pending")) >= STAGES.index(stage)
                and all(f.exists() for f in files))

    log.info("===== Kural #%d (stage: %s)%s =====", num, entry.get("stage"),
             " [dry run]" if dry_run else "")
    step = "script"
    redo = False  # once a step re-runs, every later step must re-run too
    try:
        feedback, regenerations = None, 0
        # Scenes that are already filmed must keep their script scenes: a regenerated script
        # (e.g. too long) only gets new spoken lines, never a new story for old clips.
        first = read_json(script_path) if script_path.exists() else None
        keep = first if first and first.get("scenes") and has_flow_clips(num) else None
        while True:
            step = "script"
            saved_script = read_json(script_path) if script_path.exists() else None
            if redo or not is_current_format(saved_script) or not done("script_ok", script_path):
                if saved_script and not is_current_format(saved_script):
                    log.info("Saved script uses the old format — regenerating")
                script = generate_script(kural, feedback, keep=keep)
                write_json_atomic(script_path, script)
                _mark(progress, num, stage="script_ok")
                redo = True
            else:
                script = saved_script
                log.info("Script: reusing saved script.json")
            reading = write_reading_script(kural, script)
            log.info("Lines to record (optional): %s", reading)
            kural = {**kural, "headline": script.get("headline"),  # big hook word (captions)
                     "headline_pops": script.get("headline_pops"),
                     "headline_style": script.get("headline_style")}

            step = "audio"
            saved = read_json(timings_path) if timings_path.exists() else None
            source_changed = not saved or saved.get("source_sig") != audio_source_signature(num)
            if redo or source_changed or not done("audio_ok", timings_path, ass_path, voice_path):
                try:
                    timings = synthesize_voice(kural, script, work)
                except ScriptLengthError as exc:
                    if kural.get("literature"):  # hand-written: never rewritten by Gemini
                        raise NonRetryableError(f"{exc} — shorten or lengthen the episode's "
                                                f"script, or widen its voice_limits") from exc
                    if regenerations >= config.MAX_SCRIPT_REGENERATIONS:
                        raise
                    regenerations += 1
                    vmin, vmax = voice_limits(script)
                    target = "shorter" if exc.duration > vmax else "longer"
                    feedback = (f"The narration took {exc.duration:.0f} seconds; it must be {target} "
                                f"so the whole spoken script is {vmin:.0f}-{vmax:.0f} seconds.")
                    log.warning("%s — regenerating script (%d/%d)", exc, regenerations,
                                config.MAX_SCRIPT_REGENERATIONS)
                    script_path.unlink(missing_ok=True)
                    _mark(progress, num, stage="pending")
                    redo = True
                    continue
                build_ass(kural, timings, ass_path)
                _mark(progress, num, stage="audio_ok")
                redo = True
            else:
                timings = saved
                log.info("Audio: reusing voice.wav + captions.ass (%s)", timings.get("source"))
                if rerender:
                    build_ass(kural, timings, ass_path)
            break

        if use_flow:
            step = "flow"
            from flow_bot import FlowAbort, generate_missing_scenes

            try:
                generate_missing_scenes(kural, script, flow_budget if flow_budget is not None
                                        else {"left": config.MAX_FLOW_CLIPS_PER_RUN},
                                        force_peak=force_peak, force_scenes=force_scenes)
            except FlowAbort as exc:
                if not allow_broll:
                    raise
                log.warning("Flow stopped (%s) — continuing with --allow-broll-fallback", exc)

        step = "visuals"
        manifest = read_json(visuals_path) if visuals_path.exists() else None
        # Rebuilt when new Flow/B-roll clips appear, a colour card was used, or a B-roll
        # fallback shot is no longer allowed.
        if redo or visuals_stale(manifest, num, allow_broll) or not done("visuals_ok", visuals_path):
            # Recent B-roll picks across videos (oldest first), minus this Kural's own old picks.
            own = {_rel_path(s["path"]) for s in (manifest or {}).get("shots", [])}
            recent = [p for p in progress.get(RECENT_KEY, []) if p not in own]
            manifest = prepare_visuals(kural, script, work,
                                       timings["duration"] + config.TAIL_SECONDS, recent,
                                       allow_broll_fallback=allow_broll)
            picks = [_rel_path(s["path"]) for s in manifest["shots"] if s["source"].startswith("broll:")]
            progress[RECENT_KEY] = ([p for p in recent if p not in picks] + picks)[-config.BROLL_RECENT_WINDOW:]
            _mark(progress, num, stage="visuals_ok")
            redo = True
        else:
            log.info("Visuals: reusing visuals.json")

        step = "render"
        if redo or rerender or not done("rendered_ok", out_path):
            bgm = pick_bgm(script.get("theme_id"))
            render_video(timings, manifest, work, out_path, bgm_file=bgm, fx=script.get("fx"))
            try:
                contact_sheet(out_path, frames_path(num), timings["duration"] + config.TAIL_SECONDS)
            except Exception as exc:  # noqa: BLE001 — an audit aid, never a failure
                log.warning("Contact sheet failed: %s", exc)
            write_receipt(kural, script, timings, manifest, out_path, bgm)
            try:
                log.info("Instagram/Facebook captions: %s", _rel_path(write_social_captions(script, out_path)))
            except Exception as exc:  # noqa: BLE001 — a posting aid, never a failure
                log.warning("Social captions failed: %s", exc)
            _mark(progress, num, stage="rendered_ok", output=str(out_path))
        else:
            log.info("Render: reusing %s", out_path.name)

        step = "sanity"
        sanity_check(out_path)
        if redo or rerender:  # full quality report (warnings only) → output/<video>_qc.txt
            from qc import report as qc_report

            qc_report(out_path)

        step = "upload"
        if entry.get("video_id"):
            log.info("Already uploaded as %s — skipping upload", entry["video_id"])
            _mark(progress, num, stage="uploaded", fail_count=0, error=None)
            return True
        if dry_run:
            log.info("DRY RUN: skipping upload. Review %s", out_path)
            _mark(progress, num, stage="rendered_ok", fail_count=0, error=None)
            return True

        from uploader import upload_video

        description = script["description"]
        credits = sorted({s["credit"] for s in manifest["shots"] if s.get("credit")})
        if credits:
            description += "\n\n" + "\n".join(credits)
        thumb = out_path.with_name(f"kural_{num}_thumb.jpg")
        from uploader import next_publish_slot

        publish_at = next_publish_slot(progress.get(SCHEDULE_KEY))
        video_id = upload_video(out_path, script["title"], description, script["tags"],
                                thumbnail=thumb if thumb.exists() else None, publish_at=publish_at)
        if publish_at:
            progress[SCHEDULE_KEY] = publish_at  # the next Short goes one day later
        write_receipt(kural, script, timings, manifest, out_path, None, video_id=video_id)
        _mark(progress, num, stage="uploaded", video_id=video_id, fail_count=0, error=None,
              uploaded_at=datetime.now().isoformat(timespec="seconds"))
        return True

    except Exception as exc:  # noqa: BLE001 — record failure, keep the run alive
        if isinstance(exc, NonRetryableError):
            log.error("Kural #%d failed at '%s': %s", num, step, exc)
        else:
            log.exception("Kural #%d failed at '%s': %s", num, step, exc)
        _mark(progress, num, status="failed", failed_step=step, error=str(exc)[:500],
              fail_count=entry.get("fail_count", 0) + 1)
        return False


def write_social_captions(script: dict, out_path) -> "os.PathLike":
    """output/<video>_social.txt — ready-to-paste captions to post the SAME video by hand as an
    Instagram Reel and a Facebook Reel (free; nothing is posted automatically)."""
    import re

    title = re.sub(r"\s*#\w+", "", script.get("title", "")).strip(" |")
    body = "\n".join(l for l in script.get("description", "").splitlines()
                     if not re.fullmatch(r"\s*(#\S+\s*)+", l)).strip()
    body = re.sub(r"\n{3,}", "\n\n", body)
    tags = []
    for t in script.get("tags", []):
        tag = "#" + re.sub(r"[\s#.,!?'\"|:;()\[\]{}/\\-]", "", t)  # keeps Tamil vowel signs (not \w)
        if len(tag) > 2 and tag.lower() not in {x.lower() for x in tags} and tag.lower() != "#shorts":
            tags.append(tag)
    insta = " ".join((tags + ["#Reels", "#Tamil"])[:12])
    fb = " ".join((tags + ["#Reels"])[:5])
    text = "\n".join([
        "Post the same video file by hand. Copy everything between the lines.",
        "If Instagram/Facebook asks, turn ON the 'AI info' / 'Made with AI' label.",
        "", "================ INSTAGRAM REEL ================",
        title, "", body, "", insta,
        "", "================ FACEBOOK REEL ================",
        title, "", body, "", fb, ""])
    path = out_path.with_name(out_path.stem + "_social.txt")
    path.write_text(text, encoding="utf-8")
    return path


def write_receipt(kural: dict, script: dict, timings: dict, manifest: dict, out_path,
                  bgm, video_id: str | None = None) -> None:
    """output/kural_<N>.json — what went into the video: script, prompts, models, clip hashes."""
    import hashlib

    from story_bible import script_parts
    from pathlib import Path

    path = Path(out_path).with_suffix(".json")
    receipt = read_json(path, {}) or {}
    if video_id:
        receipt.update(video_id=video_id, uploaded_at=datetime.now().isoformat(timespec="seconds"),
                       privacy=config.YT_PRIVACY)
        write_json_atomic(path, receipt)
        return
    shots = []
    for shot in manifest["shots"]:
        clip = Path(shot["path"])
        meta = read_json(clip.with_suffix(".json"), {}) or {}
        shots.append({"scene": shot.get("scene_num"), "part": shot.get("part"),
                      "source": shot["source"], "file": _rel_path(str(clip)),
                      "md5": hashlib.md5(clip.read_bytes()).hexdigest() if clip.exists() else None,
                      "model": meta.get("model"), "prompt": meta.get("prompt"),
                      "characters": meta.get("characters_attached"), "made": meta.get("made")})
    flow_clips = sum(1 for s in shots if s["source"] == "flow_override")
    receipt = {
        "kural": kural["number"], "title": script.get("title"), "theme": script.get("theme_id"),
        "cast": script.get("cast"),
        "spoken": {k: script.get(k) for k in script_parts(script)},
        "voice": timings.get("source"), "duration": round(timings["duration"] + config.TAIL_SECONDS, 2),
        "bgm": Path(bgm).name if bgm else None, "shots": shots,
        "ai_visuals": flow_clips > 0, "flow_clips": flow_clips,
        "captions": read_json(config.kural_temp_dir(kural["number"]) / "caption_bounds.json", {}),
        "frames": _rel_path(str(frames_path(kural["number"]))),
        "rendered_at": datetime.now().isoformat(timespec="seconds"),
        "video_md5": hashlib.md5(Path(out_path).read_bytes()).hexdigest(),
    }
    write_json_atomic(path, receipt)


def frames_path(num: int):
    return config.output_video_path(num).with_name(f"kural_{num}_frames.jpg")


def has_flow_clips(num: int) -> bool:
    return any((config.FLOW_OVERRIDE_DIR / f"kural_{num}").glob("scene*.mp4"))


def rescript_kural(kural: dict, progress: dict) -> bool:
    """New spoken lines (current format) for a Kural whose scenes are already filmed.

    Theme, cast and the 5 scenes stay exactly as they are; the old script is kept as
    script.before_rescript.json. Voice, captions and video are rebuilt on the next step."""
    from script_gen import generate_script

    num = kural["number"]
    path = config.kural_temp_dir(num) / "script.json"
    saved = read_json(path) if path.exists() else None
    if not saved or not saved.get("scenes"):
        log.error("Kural #%d has no saved script with scenes — nothing to rescript", num)
        return False
    backup = path.with_name("script.before_rescript.json")
    if not backup.exists():
        shutil.copy2(path, backup)
    script = generate_script(kural, keep=saved)
    write_json_atomic(path, script)
    _mark(progress, num, stage="script_ok")
    log.info("Kural #%d rescripted (old script kept as %s)", num, backup.name)
    return True


def retire_scene(num: int, scene: int) -> bool:
    """Move scene<N>.mp4 (+ .json) to flow_override/kural_<num>/replaced/ so the next Flow run
    re-shoots just that scene. Nothing is deleted."""
    folder = config.FLOW_OVERRIDE_DIR / f"kural_{num}"
    clip = folder / f"scene{scene}.mp4"
    if not clip.exists():
        log.info("scene%d.mp4 does not exist yet — it will simply be generated", scene)
        return True
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = folder / "replaced"
    dest.mkdir(exist_ok=True)
    for src in (clip, clip.with_suffix(".json")):
        if src.exists():
            os.replace(src, dest / f"{src.stem}_{stamp}{src.suffix}")
    log.info("Moved the old scene%d to %s — re-shooting only that scene", scene, dest)
    return True


def reset_kural(num: int, progress: dict) -> None:
    shutil.rmtree(config.kural_temp_dir(num), ignore_errors=True)
    config.output_video_path(num).unlink(missing_ok=True)
    old = progress.get(str(num), {})
    progress[str(num)] = {"stage": "pending", "status": "pending", "fail_count": 0}
    if old.get("video_id"):  # keep it so we never upload a duplicate
        progress[str(num)]["video_id"] = old["video_id"]
        log.warning("Kural #%d was already uploaded (%s); it will not be re-uploaded",
                    num, old["video_id"])
    save_progress(progress)
    flow_dir = config.FLOW_OVERRIDE_DIR / f"kural_{num}"
    if any(flow_dir.glob("scene*.mp4")):
        log.warning("Kept the Flow clips in %s — they belong to the OLD story. Move them out of "
                    "that folder if the new script should get new clips.", flow_dir)
    log.info("Kural #%d reset", num)


# --------------------------------------------------------------------------- CLI
def flow_settings_ok() -> bool:
    """FLOW_ENABLED + a Flow *project* link must be in .env before any Flow work."""
    problems = []
    if not config.FLOW_ENABLED:
        problems.append("FLOW_ENABLED=true")
    if not config.FLOW_PROJECT_URL:
        problems.append("FLOW_PROJECT_URL=<your Flow project link>")
    elif "/project/" not in config.FLOW_PROJECT_URL:
        problems.append("FLOW_PROJECT_URL pointing at a project (…/project/…), "
                        f"not {config.FLOW_PROJECT_URL}")
    if problems:
        log.error("Flow needs %s in .env%s. Run --flow-login, create or open your project in Flow, "
                  "and copy the address bar (https://flow.google.com/project/...).",
                  " and ".join(problems), config.ENV_HINT)
    return not problems


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Thirukkural YouTube Shorts pipeline")
    parser.add_argument("--kural", type=int, help="process this Kural number")
    parser.add_argument("--lit", metavar="FILE",
                        help="a literature episode file (literature/<work>/<episode>.json)")
    parser.add_argument("--count", type=int, default=1, help="Kurals per run in auto mode")
    parser.add_argument("--dry-run", action="store_true", help="render but do not upload")
    parser.add_argument("--auth", action="store_true", help="run YouTube OAuth and exit")
    parser.add_argument("--reset", action="store_true", help="clear cached work for --kural")
    parser.add_argument("--rerender", action="store_true",
                        help="rebuild captions + video from the saved voice and clips (no credits)")
    parser.add_argument("--rescript", action="store_true",
                        help="with --kural: new spoken lines for the already-filmed scenes (no credits)")
    parser.add_argument("--test-tts", action="store_true",
                        help="with --kural: make ONLY output/kural_<N>_tts_test.wav with Gemini TTS "
                             "(no video, no Flow credits) to check the 2-speaker Tamil voice")
    parser.add_argument("--verbose", action="store_true", help="debug logging")
    flow = parser.add_argument_group("Google Flow")
    flow.add_argument("--flow-login", action="store_true",
                      help="open Chrome (separate profile) to sign in to Flow yourself, then exit")
    flow.add_argument("--prepare", type=int, metavar="N",
                      help="batch: make Flow clips + render the next N Kurals (no upload); the "
                           "daily run then only uploads prepared ones")
    flow.add_argument("--regen-scene", type=int, metavar="N",
                      help="with --kural: re-shoot only scene N in Flow (one clip: "
                           f"{config.flow_clip_credits()} credits with {config.FLOW_MODEL}), then rebuild")
    flow.add_argument("--force-peak", action="store_true",
                      help="generate Flow video even at peak hours (19:30-22:30 IST), when Free "
                           "video generation may pause")
    flow.add_argument("--flow-setup", action="store_true",
                      help="create any missing @characters in your Flow project, then exit")
    flow.add_argument("--flow-characters", action="store_true",
                      help="write paste-ready descriptions for creating the characters in Flow")
    flow.add_argument("--flow-dry-run", action="store_true",
                      help="with --kural: print the Tamil→English Flow prompts, open Flow, set + "
                           "read back settings, attach the character chips and type the first "
                           "prompt — never clicks Generate (0 credits)")
    flow.add_argument("--visuals", choices=("anidoodle", "flow", "motion"), default="anidoodle",
                      help="flow: with --kural, make output/kural_<N>_flow_test.mp4 from Google "
                           "Flow clips + the Kural's finished voice (the cartoon Short is untouched); "
                           "motion: with --kural, render the ₹0 Kadhai Paalam motion-graphics Short "
                           "from motion/kural_<N>.json (0 Flow credits)")
    flow.add_argument("--preview", action="store_true",
                      help="with --visuals motion: only the 8-frame check sheet (seconds, no video)")
    flow.add_argument("--max-clips", type=int, default=3,
                      help="with --visuals flow: at most this many Flow clips this run (default 3)")
    flow.add_argument("--rebeat", action="store_true",
                      help="with --visuals flow / --flow-dry-run: ask Gemini for new English prompts")
    flow.add_argument("--flow-inspect", action="store_true",
                      help="open the Flow project with the Playwright inspector (page.pause)")
    flow.add_argument("--use-flow", action="store_true",
                      help="generate missing scene1..5.mp4 clips in Flow before rendering")
    flow.add_argument("--allow-broll-fallback", action="store_true",
                      help="fill missing Flow scenes from assets/broll_library/ instead of failing")
    motion_upload = parser.add_mutually_exclusive_group()
    motion_upload.add_argument("--plan-motion-batch", action="store_true",
                               help="preflight remaining Athigaram 1 motion Shorts and show release times")
    motion_upload.add_argument("--upload-motion-kural", type=int, metavar="N",
                               help="upload one motion Kural as Unlisted for a publishing test")
    motion_upload.add_argument("--upload-motion-batch", action="store_true",
                               help="upload Kurals 3–10 and schedule them across 11:00–17:00 IST")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)

    if args.auth:
        from uploader import get_credentials

        try:
            get_credentials(interactive=True)
            from uploader import check_channel
            ch = check_channel()
        except NonRetryableError as exc:
            log.error("%s", exc)
            return 1
        log.info("YouTube authorisation OK: channel '%s' (%s)", ch["title"], ch["handle"])
        return 0

    if args.flow_characters:
        from flow_bot import character_sheet

        path = character_sheet()
        print(path.read_text(encoding="utf-8"))
        log.info("Saved to %s", path)
        return 0

    if args.flow_setup:
        from flow_bot import flow_setup_characters

        if args.lit:  # an episode's own cast (e.g. @Thiruvalluvar) is created too
            load_literature(args.lit)

        if not flow_settings_ok():
            return 2
        try:
            made = flow_setup_characters()
        except NonRetryableError as exc:
            log.error("%s", exc)
            return 1
        log.info("Flow setup done%s", f" — created {', '.join(made)}" if made else " — nothing to create")
        return 0

    if args.flow_login or args.flow_inspect:
        from flow_bot import flow_inspect, flow_login

        try:
            flow_login() if args.flow_login else flow_inspect()
        except NonRetryableError as exc:
            log.error("%s", exc)
            return 1
        return 0

    if not acquire_lock():
        log.info("Another run holds %s — exiting", config.LOCK_FILE)
        return 0
    try:
        if args.plan_motion_batch or args.upload_motion_batch:
            from motion_uploader import plan_motion_batch, upload_motion_batch

            return (plan_motion_batch() if args.plan_motion_batch else upload_motion_batch())
        if args.upload_motion_kural is not None:
            from motion_uploader import upload_motion_kural

            return upload_motion_kural(args.upload_motion_kural)
        check_binaries()
        for folder in (config.TEMP_DIR, config.OUTPUT_DIR):
            folder.mkdir(parents=True, exist_ok=True)
        dataset = load_dataset()
        progress = load_progress()

        if args.visuals == "motion":  # Kadhai Paalam 2D motion graphics (own script, own output)
            if not args.kural:
                log.error("--visuals motion needs --kural N (a script in motion/kural_<N>.json)")
                return 2
            from motion_engine.build import run as motion_run
            return motion_run(args.kural, preview=args.preview)

        if args.lit:
            record, script = load_literature(args.lit)
            stage_literature(record, script, progress)
            if args.reset:
                reset_kural(record["number"], progress)
                stage_literature(record, script, progress)
            if args.flow_dry_run or args.visuals == "flow":  # Flow version of the episode
                if not flow_settings_ok():
                    return 2
                from flow_bot import profile_in_use
                from flow_variant import run as flow_run

                if profile_in_use():
                    log.error("The Flow Chrome window (state\\chrome_profile) is still open — close "
                              "it, wait a few seconds, and run the command again")
                    return 2
                return flow_run(record, flow_dry_run=args.flow_dry_run, max_clips=max(args.max_clips, 0),
                                regen=args.regen_scene, refresh_beats=args.rebeat)
            if not args.dry_run:
                log.error("Literature episodes are test builds for now — add --dry-run")
                return 2
            ok = process_kural(record, progress, True, rerender=args.rerender)
            log.info("Literature episode #%d: %s", record["number"], "ok" if ok else "FAILED")
            return 0 if ok else 1

        if args.reset:
            if not args.kural:
                log.error("--reset needs --kural N")
                return 2
            reset_kural(args.kural, progress)
            return 0

        if args.test_tts:
            if not args.kural or args.kural not in dataset:
                log.error("--test-tts needs --kural N (a Kural in %s)", config.DATASET_FILE.name)
                return 2
            from tts_subs import tts_test

            out = config.OUTPUT_DIR / f"kural_{args.kural}_tts_test.wav"
            result = tts_test(dataset[args.kural], ensure_script(dataset[args.kural]), out)
            log.info("TTS test ready: %s (%.1fs). What was spoken, line by line: %s",
                     out, result["duration"], result["report"])
            if result["speaker_tags_spoken"]:
                log.error("A speaker tag was sent as speech: %s", result["speaker_tags_spoken"])
                return 1
            log.info("Speaker tags spoken: none")
            return 0

        if args.flow_dry_run or args.visuals == "flow":
            if not args.kural or args.kural not in dataset:
                log.error("--flow-dry-run / --visuals flow need --kural N (a Kural in %s)",
                          config.DATASET_FILE.name)
                return 2
            if not flow_settings_ok():
                return 2
            from flow_bot import profile_in_use
            from flow_variant import run as flow_run

            if profile_in_use():
                log.error("The Flow Chrome window (state\\chrome_profile) is still open — close "
                          "that Chrome window, wait a few seconds, and run the command again")
                return 2
            return flow_run(dataset[args.kural], flow_dry_run=args.flow_dry_run,
                            max_clips=max(args.max_clips, 0), regen=args.regen_scene,
                            refresh_beats=args.rebeat)

        if (args.rescript or args.regen_scene) and (not args.kural or args.kural not in dataset):
            log.error("--rescript / --regen-scene need --kural N (a Kural in %s)",
                      config.DATASET_FILE.name)
            return 2
        if args.regen_scene:
            if not 1 <= args.regen_scene <= config.FLOW_SCENE_COUNT:
                log.error("--regen-scene must be 1-%d", config.FLOW_SCENE_COUNT)
                return 2
            if not flow_settings_ok():
                return 2
            from flow_bot import profile_in_use

            if profile_in_use():
                log.error("The Flow Chrome window (state\\chrome_profile) is still open — close it first")
                return 2
            retire_scene(args.kural, args.regen_scene)
            args.use_flow, args.dry_run = True, True
        if args.rescript and not rescript_kural(dataset[args.kural], progress):
            return 1

        if args.prepare:
            args.use_flow, args.dry_run = True, True
        if args.use_flow and not flow_settings_ok():
            return 2

        if args.prepare and not args.kural:
            targets = pick_kurals(dataset, progress, args.prepare, skip_rendered=True)
            if not targets:
                log.info("Nothing to prepare — every remaining Kural is already prepared")
                return 0
            log.info("Preparing Kurals %s (Flow clips + render, no upload)", targets)
        elif args.kural:
            if args.kural not in dataset:
                log.error("Kural #%d is not in %s", args.kural, config.DATASET_FILE.name)
                return 2
            targets = [args.kural]
        else:
            # Daily hands-free run (no --use-flow): only Kurals whose clips are already prepared.
            ready_only = not args.use_flow and not args.allow_broll_fallback
            targets = pick_kurals(dataset, progress, args.count, ready_only=ready_only)
            if not targets:
                log.info("Nothing to do — %s", "no prepared Kural is waiting (run --prepare N)"
                         if ready_only else "every Kural is uploaded or has failed too often")
                return 0

        cap = (min(args.prepare * config.FLOW_CLIPS_PER_KURAL, config.MAX_FLOW_CLIPS_PER_BATCH)
               if args.prepare else config.MAX_FLOW_CLIPS_PER_RUN)
        if args.regen_scene:
            cap = 1  # exactly one re-shoot
        budget = {"left": cap}  # Generate clicks for the whole run
        if args.use_flow:
            log.info("Flow: %s tier, %s, %ds clips, %d credits a clip, at most %d clip(s) this run "
                     "(≤ %d credits)%s", config.FLOW_TIER, config.FLOW_MODEL, config.FLOW_CLIP_DURATION,
                     config.flow_clip_credits(), cap, cap * config.flow_clip_credits(),
                     " — hybrid: scenes 1 and 5 are 0-credit stills" if config.FLOW_HYBRID else "")
        force = (args.regen_scene,) if args.regen_scene else ()
        results = [process_kural(dataset[n], progress, args.dry_run, args.use_flow,
                                 args.allow_broll_fallback, budget, args.rerender,
                                 args.force_peak, force) for n in targets]
        log.info("Run finished: %d ok, %d failed", results.count(True), results.count(False))
        return 0 if all(results) else 1
    except NonRetryableError as exc:
        log.error("%s", exc)
        return 1
    except Exception:  # noqa: BLE001
        log.exception("Unexpected error")
        return 1
    finally:
        release_lock()


if __name__ == "__main__":
    sys.exit(main())
