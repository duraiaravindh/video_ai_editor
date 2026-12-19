"""Shot list: one shot per story scene (5), each fitted to its narration beat.

  1. assets/flow_override/kural_<N>/scene<i>.mp4   Google Flow clips (made by flow_bot or by hand)
  1b. Free-tier hybrid (FLOW_HYBRID): scene 1 = the opener still (assets/opener/) with a slow
     1.00→1.07 push-in, scene 5 = a cropped frame from scene 4 with a gentle pull-back — 0
     video credits. A scene<i>.png|jpg you drop in the Kural's folder wins over both.
  2. Only with --allow-broll-fallback, for missing scenes:
     assets/broll_library/<mood>/*.mp4|*.jpg       mood folder from scene.fallback_broll_category,
                                                   distinct per video, least-recently-used first
     then generated stills: Pollinations (off unless USE_POLLINATIONS_FALLBACK=true)
     → Pexels → plain colour card.

Without the flag, a missing Flow clip stops the Kural (MissingFlowClipsError), so a
Flow failure never silently publishes generic, mismatched footage.

Writes visuals.json in the Kural's temp folder.
"""
from __future__ import annotations

import hashlib
import logging
import re
import time
import zlib
from pathlib import Path
from urllib.parse import quote

import requests

import config
from utils import (NonRetryableError, is_valid_clip, media_duration, read_json, retry, run_cmd,
                   write_json_atomic)

log = logging.getLogger("visuals")

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}
USER_AGENT = "thirukkural-shorts/1.0"
_last_remote_call = 0.0


# --------------------------------------------------------------------------- local media
def _media_files(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir()
                  if p.is_file() and p.suffix.lower() in IMAGE_EXTS | VIDEO_EXTS)


def library_categories() -> list[str]:
    """Sub-folders of assets/broll_library that contain at least one image or clip."""
    if not config.BROLL_DIR.is_dir():
        return []
    return sorted(d.name for d in config.BROLL_DIR.iterdir() if d.is_dir() and _media_files(d))


def visuals_signature(num: int) -> str:
    """Fingerprint of the Flow folder + B-roll library, so adding clips triggers a re-cut."""
    lines = [f"hybrid={config.FLOW_HYBRID}"]
    for folder in (config.flow_override_dir(num), config.BROLL_DIR, config.OPENER_DIR):
        if folder.is_dir():
            for path in sorted(folder.rglob("*")):
                if path.is_file():
                    stat = path.stat()
                    lines.append(f"{path.relative_to(config.ROOT)}|{stat.st_size}|{int(stat.st_mtime)}")
    return hashlib.md5("\n".join(lines).encode("utf-8")).hexdigest()


def _shot(path: Path, source: str, start: float = 0.0, credit: str | None = None) -> dict:
    kind = "video" if path.suffix.lower() in VIDEO_EXTS else "image"
    return {"path": str(path), "kind": kind, "source": source, "start": round(start, 2), "credit": credit}


def _clip_start(path: Path, length: float, seed: float) -> float:
    """Deterministic start offset inside a longer clip, so reused clips show new moments."""
    try:
        room = media_duration(path) - length - 0.2
    except Exception:  # noqa: BLE001
        return 0.0
    return (seed * 2.3) % room if room > 0.5 else 0.0


def _match_category(wanted: str, available: list[str]) -> str | None:
    wanted = wanted.strip().lower()
    for cat in available:
        if cat.lower() == wanted:
            return cat
    for cat in available:
        if wanted in cat.lower() or cat.lower() in wanted:
            return cat
    return None


def _rel(path: Path) -> str:
    return str(path.relative_to(config.ROOT)).replace("\\", "/")


def _library_shots(num: int, needed: int, wanted: list[str], length: float,
                   recent: list[str]) -> list[dict]:
    """Pick `needed` distinct files following the mood tags.

    Within a mood folder, files never used before come first, then the ones used
    longest ago (per `recent`, oldest first), so consecutive Shorts look fresh.
    No file repeats inside one video unless the whole library is smaller than the shot count.
    """
    cats = library_categories()
    if not cats or needed <= 0:
        return []
    pools = {c: _media_files(config.BROLL_DIR / c) for c in cats}
    wanted = wanted or config.MOOD_TAGS
    age = {rel: i for i, rel in enumerate(recent)}  # higher index = used more recently

    def freshness(path: Path, rotate: int) -> tuple:
        rel = _rel(path)
        return (rel in age, age.get(rel, -1), (zlib.crc32(rel.encode()) + rotate) % 997)

    used: set[Path] = set()
    shots = []
    for i in range(needed):
        cat = _match_category(wanted[i % len(wanted)], cats) or cats[(num + i) % len(cats)]
        candidates = [p for p in pools[cat] if p not in used]
        if not candidates:  # mood folder exhausted → any unused file from another mood
            candidates = [p for c in cats for p in pools[c] if p not in used]
        if not candidates:  # whole library smaller than the shot count → allow repeats
            candidates = pools[cat]
        pick = min(candidates, key=lambda p: freshness(p, num))
        used.add(pick)
        start = _clip_start(pick, length, num * 1.7 + i) if pick.suffix.lower() in VIDEO_EXTS else 0.0
        shots.append(_shot(pick, f"broll:{pick.parent.name}", start))
    return shots


# --------------------------------------------------------------------------- generated fallback
def _space_requests() -> None:
    """Keep at least IMAGE_REQUEST_SPACING seconds between Pollinations requests."""
    global _last_remote_call
    wait = config.IMAGE_REQUEST_SPACING - (time.monotonic() - _last_remote_call)
    if wait > 0:
        time.sleep(wait)
    _last_remote_call = time.monotonic()


def _image_ext(data: bytes) -> str | None:
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def _save_image(data: bytes, dest_stem: Path) -> Path:
    ext = _image_ext(data)
    if not ext:
        raise ValueError("response is not a JPEG/PNG/WebP image")
    if len(data) < config.MIN_IMAGE_BYTES:
        raise ValueError(f"image too small ({len(data)} bytes) — likely an error placeholder")
    dest = dest_stem.with_suffix(ext)
    dest.write_bytes(data)
    return dest


def _retry_after(resp: requests.Response) -> int | None:
    header = resp.headers.get("Retry-After", "")
    if header.isdigit():
        return int(header)
    match = re.search(r"[Rr]etry after (\d+)\s*s", resp.text)
    return int(match.group(1)) if match else None


def _fetch_pollinations(prompt: str, seed: int, dest_stem: Path) -> Path:
    _space_requests()
    full_prompt = f"{prompt.strip().rstrip('.')}, {config.STYLE_LOCK}"
    url = config.POLLINATIONS_URL_TEMPLATE.format(
        prompt=quote(full_prompt, safe=""), width=config.VIDEO_W, height=config.VIDEO_H,
        seed=seed, model=config.POLLINATIONS_MODEL,
    )
    headers = {"User-Agent": USER_AGENT}
    if config.POLLINATIONS_API_KEY:
        headers["Authorization"] = f"Bearer {config.POLLINATIONS_API_KEY}"
    resp = requests.get(url, headers=headers, timeout=config.HTTP_TIMEOUT)
    if resp.status_code in (402, 429):
        # Free-tier limit, e.g. "Free limit reached: 1 image every 45 seconds ... Retry after 39s"
        wait = _retry_after(resp)
        if wait is not None and wait <= 180:
            log.info("Pollinations rate limit — waiting %ds", wait + 2)
            time.sleep(wait + 2)
            resp = requests.get(url, headers=headers, timeout=config.HTTP_TIMEOUT)
    if resp.status_code in (401, 402, 403):
        raise NonRetryableError(f"Pollinations refused the request (HTTP {resp.status_code}) — "
                                "check POLLINATIONS_API_KEY / POLLINATIONS_URL_TEMPLATE")
    resp.raise_for_status()
    return _save_image(resp.content, dest_stem)


def _fetch_pexels(query: str, pick: int, dest_stem: Path) -> tuple[Path, str]:
    if not config.PEXELS_API_KEY:
        raise NonRetryableError("PEXELS_API_KEY not set")
    resp = requests.get(
        "https://api.pexels.com/v1/search",
        params={"query": query, "orientation": "portrait", "per_page": 15},
        headers={"Authorization": config.PEXELS_API_KEY, "User-Agent": USER_AGENT},
        timeout=config.HTTP_TIMEOUT,
    )
    if resp.status_code in (401, 403):
        raise NonRetryableError(f"Pexels rejected the API key (HTTP {resp.status_code})")
    resp.raise_for_status()
    photos = resp.json().get("photos") or []
    if not photos:
        raise NonRetryableError(f"Pexels has no results for '{query}'")
    photo = photos[pick % len(photos)]
    src = photo["src"].get("large2x") or photo["src"]["original"]
    img = requests.get(src, headers={"User-Agent": USER_AGENT}, timeout=config.HTTP_TIMEOUT)
    img.raise_for_status()
    credit = f"Photo by {photo.get('photographer', 'unknown')} on Pexels"
    return _save_image(img.content, dest_stem), credit


def _colour_card(dest_stem: Path, index: int) -> Path:
    colours = ["0x3b2414", "0x4a2c12", "0x2e1f12", "0x553311"]
    dest = dest_stem.with_suffix(".png")
    run_cmd([config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
             "-i", f"color=c={colours[index % len(colours)]}:s={config.VIDEO_W}x{config.VIDEO_H}",
             "-frames:v", 1, dest], "colour card")
    return dest


def _generate_one(index: int, kural: dict, script: dict, work_dir: Path) -> dict:
    num, stem = kural["number"], work_dir / f"gen{index + 1}"
    prompts = script.get("image_prompts") or []
    if config.USE_POLLINATIONS_FALLBACK and prompts:
        try:
            path = retry(_fetch_pollinations, prompts[index % len(prompts)], num * 10 + index, stem,
                         what=f"Pollinations image {index + 1}")
            log.info("Image %d: Pollinations", index + 1)
            return _shot(path, "pollinations")
        except Exception as exc:  # noqa: BLE001
            log.warning("Image %d: Pollinations failed (%s)", index + 1, exc)
    queries = script.get("pexels_queries") or ["sunrise window desk", "quiet city street"]
    try:
        path, credit = retry(_fetch_pexels, queries[index % len(queries)], num + index, stem,
                             what=f"Pexels image {index + 1}")
        log.info("Image %d: Pexels (%s)", index + 1, credit)
        return _shot(path, "pexels", credit=credit)
    except Exception as exc:  # noqa: BLE001
        log.warning("Image %d: Pexels failed (%s) — using a plain colour card", index + 1, exc)
    return _shot(_colour_card(stem, index), "colour_card")


def _generated_shots(kural: dict, script: dict, work_dir: Path) -> list[dict]:
    """Up to GENERATED_IMAGE_COUNT stills, cached in generated.json between runs."""
    cache_path = work_dir / "generated.json"
    cached = read_json(cache_path, []) or []
    images = []
    for i in range(config.GENERATED_IMAGE_COUNT):
        prev = cached[i] if i < len(cached) else None
        if prev and prev["source"] != "colour_card" and Path(prev["path"]).exists():
            images.append(prev)
        else:
            images.append(_generate_one(i, kural, script, work_dir))
        write_json_atomic(cache_path, images)
    return images


# --------------------------------------------------------------------------- main entry
class MissingFlowClipsError(NonRetryableError):
    """Flow scene clips are missing and B-roll fallback was not allowed."""


def flow_scene_path(num: int, scene_num: int) -> Path:
    return config.flow_override_dir(num) / f"scene{scene_num}.mp4"


def missing_flow_scenes(num: int, script: dict) -> list[dict]:
    """Scenes with neither a valid assets/flow_override/kural_<N>/scene<i>.mp4 nor (hybrid
    mode) a 0-credit still that can stand in for it."""
    scenes = script["scenes"]
    return [s for s in scenes
            if not is_valid_clip(flow_scene_path(num, s["scene_num"]), config.FLOW_MIN_CLIP_BYTES)
            and not _still_source(num, s, scenes)]


# --------------------------------------------------------------------------- hybrid stills (0 credits)
def opener_image(num: int) -> Path | None:
    """The Kural opener still: assets/opener/kural_<N>.png|jpg (e.g. a free Nano Banana still)
    if present, else the shared Thiruvalluvar sunburst opener."""
    folder = config.OPENER_DIR
    for name in (f"kural_{num}", "thiruvalluvar_sunburst"):
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            if (folder / f"{name}{ext}").exists():
                return folder / f"{name}{ext}"
    return None


def _own_still(num: int, scene_num: int) -> Path | None:
    """A still you dropped in yourself: flow_override/kural_<N>/scene<i>.png|jpg."""
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        path = config.flow_override_dir(num) / f"scene{scene_num}{ext}"
        if path.exists() and path.stat().st_size > 10_000:
            return path
    return None


def _still_source(num: int, scene: dict, scenes: list[dict]) -> tuple[str, Path] | None:
    """(kind, source) for a 0-credit still standing in for this scene, or None."""
    if not config.FLOW_HYBRID or scene["narration_part"] not in config.FLOW_STILL_PARTS:
        return None
    own = _own_still(num, scene["scene_num"])
    if own:
        return "own_still", own
    if scene["narration_part"] == "kural":
        opener = opener_image(num)
        return ("opener_still", opener) if opener else None
    # Closing: a warm frame from the scene before it (the dialogue scene), cropped in.
    before = [s for s in scenes if s["scene_num"] < scene["scene_num"]]
    for prev in sorted(before, key=lambda s: -s["scene_num"]):
        clip = flow_scene_path(num, prev["scene_num"])
        if is_valid_clip(clip, config.FLOW_MIN_CLIP_BYTES):
            return "closing_still", clip
    return None


def _closing_frame(clip: Path, work_dir: Path) -> Path:
    """A frame 1 s before the end of `clip`, cropped 1.12x toward the faces, at 1080x1920."""
    dest = work_dir / "closing_still.png"
    at = max(media_duration(clip) - 1.0, 0.0)
    z, W, H = config.PUNCHIN_ZOOM, config.VIDEO_W, config.VIDEO_H
    run_cmd([config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{at:.2f}",
             "-i", clip, "-frames:v", 1, "-vf",
             f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
             f"crop=trunc(iw/{z}/2)*2:trunc(ih/{z}/2)*2:(iw-ow)/2:(ih-oh)*{config.PUNCHIN_FACE_Y},"
             f"scale={W}:{H}:flags=lanczos", dest], "closing still")
    return dest


def _still_shot(num: int, scene: dict, scenes: list[dict], work_dir: Path) -> dict | None:
    found = _still_source(num, scene, scenes)
    if not found:
        return None
    kind, src = found
    path = _closing_frame(src, work_dir) if kind == "closing_still" else src
    shot = _shot(path, kind)
    # Kural opener: slow push-in 1.00 → 1.07; closing: gentle pull-back 1.07 → 1.00.
    shot["motion"] = "push_in" if scene["narration_part"] == "kural" else "pull_out"
    log.info("Scene %d: 0-credit %s (%s)", scene["scene_num"], kind.replace("_", " "), Path(src).name)
    return shot


def prepare_visuals(kural: dict, script: dict, work_dir: Path, duration: float,
                    recent: list[str] | None = None, allow_broll_fallback: bool = False) -> dict:
    """One shot per story scene, saved to visuals.json.

    Flow clips (scene1..5.mp4) are used as-is (audio stripped later, fitted to the
    narration beat by the renderer). A missing clip is an error unless
    `allow_broll_fallback`, in which case it is filled from the mood library
    (scene.fallback_broll_category), then generated stills.
    """
    work_dir.mkdir(parents=True, exist_ok=True)
    num = kural["number"]
    scenes = script["scenes"]
    per_shot = duration / len(scenes)

    shots: list[dict | None] = []
    for s in scenes:
        path = flow_scene_path(num, s["scene_num"])
        if is_valid_clip(path, config.FLOW_MIN_CLIP_BYTES):
            shot = _shot(path, "flow_override")
            shot["clip_duration"] = round(media_duration(path), 3)
            shot["fit"] = True  # trim / slow ≤1.2x / hold last frame to match the beat
            shots.append(shot)
        else:
            shots.append(_still_shot(num, s, scenes, work_dir))  # hybrid: 0-credit still or None

    missing = [s for s, shot in zip(scenes, shots) if shot is None]
    if missing:
        nums = ", ".join(f"scene{s['scene_num']}.mp4" for s in missing)
        if not allow_broll_fallback:
            raise MissingFlowClipsError(
                f"Kural {num}: missing Flow clips {nums} in {config.flow_override_dir(num)}. "
                "Run with --use-flow to generate them, or add --allow-broll-fallback to use "
                "the generic B-roll library instead.")
        log.warning("Kural %d: missing Flow clips %s — filling from B-roll (--allow-broll-fallback)",
                    num, nums)
        fill = _library_shots(num, len(missing), [s["fallback_broll_category"] for s in missing],
                              per_shot, recent or [])
        if len(fill) < len(missing):
            log.warning("B-roll library has nothing usable — falling back to %s",
                        "Pollinations/Pexels stills" if config.USE_POLLINATIONS_FALLBACK
                        else "Pexels stills or plain colour cards (Pollinations is off)")
            images = _generated_shots(kural, script, work_dir)
            fill += [dict(images[i % len(images)]) for i in range(len(missing) - len(fill))]
        it = iter(fill)
        shots = [shot if shot is not None else next(it) for shot in shots]

    for s, shot in zip(scenes, shots):
        shot["scene_num"] = s["scene_num"]
        shot["part"] = s["narration_part"]

    manifest = {"version": 3, "signature": visuals_signature(num), "shots": shots,
                "broll_fallback": bool(missing)}
    write_json_atomic(work_dir / "visuals.json", manifest)
    log.info("Visuals ready: %d scenes (%s)", len(shots),
             ", ".join(f"{s['scene_num']}:{s['source']}" for s in shots))
    return manifest


def visuals_stale(manifest: dict | None, num: int, allow_broll_fallback: bool = False) -> bool:
    """True if the shot list must be rebuilt (old format, missing files, placeholders,
    new clips, or a fallback shot that is no longer allowed)."""
    if not manifest or manifest.get("version") != 3:
        return True
    if manifest.get("signature") != visuals_signature(num):
        return True
    if not allow_broll_fallback and manifest.get("broll_fallback"):
        return True
    return any(s["source"] == "colour_card" or not Path(s["path"]).exists() for s in manifest["shots"])
