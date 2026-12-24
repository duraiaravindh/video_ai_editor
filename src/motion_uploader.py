"""Batch-upload the remaining Athigaram 1 motion Shorts for scheduled release."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import config
from utils import NonRetryableError, read_json, write_json_atomic

log = logging.getLogger("motion_uploader")

KURAL_NUMBERS = tuple(range(3, 11))
IST = timezone(timedelta(hours=5, minutes=30))
WINDOW_START_HOUR = 11
WINDOW_END_HOUR = 17
UPLOAD_STATE_FILE = config.MOTION_UPLOADS_FILE


def parse_youtube_metadata(text: str) -> dict:
    """Read the English YouTube section from a motion social-copy file."""
    match = re.search(r"(?ms)^YOUTUBE\s*\n(.*?)(?=^INSTAGRAM\s*$)", text)
    if not match:
        raise NonRetryableError("Social copy must contain YOUTUBE and INSTAGRAM sections")

    section = match.group(1).strip()
    title_match = re.search(r"(?m)^Title:\s*(.*?)\s*$", section)
    description_match = re.search(r"(?ms)^Description:\s*\n(.*)\Z", section)
    if not title_match or not description_match:
        raise NonRetryableError("YouTube social copy needs Title: and Description: fields")

    title = title_match.group(1).strip()
    description = description_match.group(1).strip()
    if not title or not description:
        raise NonRetryableError("YouTube title and description cannot be empty")
    if re.search(r"[\u0B80-\u0BFF]", title + description):
        raise NonRetryableError("YouTube social copy must be English-only")
    if len(title) > 100 or len(description) > 5000:
        raise NonRetryableError("YouTube title or description exceeds the API length limit")

    tags = list(dict.fromkeys(re.findall(r"(?<!\w)#([A-Za-z0-9_]+)", description)))
    if not tags:
        raise NonRetryableError("YouTube description must include at least one hashtag")
    if sum(map(len, tags)) > 500:
        raise NonRetryableError("YouTube tags exceed the API length limit")
    return {"title": title, "description": description, "tags": tags}


def release_slots(kurals: tuple[int, ...] = KURAL_NUMBERS, now: datetime | None = None) -> dict:
    """Spread a chapter's Shorts evenly from 11:00 to 17:00 IST, with a 24-hour upload buffer."""
    if not kurals:
        return {}
    now = now or datetime.now(IST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=IST)
    else:
        now = now.astimezone(IST)

    first = now.replace(hour=WINDOW_START_HOUR, minute=0, second=0, microsecond=0)
    deadline = now + timedelta(hours=24)
    while first < deadline:
        first += timedelta(days=1)

    span_minutes = (WINDOW_END_HOUR - WINDOW_START_HOUR) * 60
    denominator = max(len(kurals) - 1, 1)
    slots = {}
    for index, num in enumerate(kurals):
        offset = int(span_minutes * index / denominator + 0.5)
        slot = first + timedelta(minutes=offset)
        slots[str(num)] = slot.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return slots


def _load_state() -> dict:
    state = read_json(UPLOAD_STATE_FILE, {}) or {}
    if not isinstance(state, dict) or not isinstance(state.get("uploads", {}), dict):
        raise NonRetryableError(f"Invalid motion upload state: {UPLOAD_STATE_FILE}")
    state.setdefault("uploads", {})
    return state


def _assets(num: int) -> tuple[Path, Path, dict]:
    video = config.OUTPUT_DIR / f"kural_{num}_motion.mp4"
    social = config.OUTPUT_DIR / f"kural_{num}_motion_social.txt"
    receipt_path = config.OUTPUT_DIR / f"kural_{num}_motion.json"
    qc_path = config.OUTPUT_DIR / f"kural_{num}_motion_qc.txt"

    if not video.is_file() or video.stat().st_size == 0:
        raise NonRetryableError(f"Missing or empty motion video: {video}")
    if not social.is_file():
        raise NonRetryableError(f"Missing YouTube/Instagram social copy: {social}")
    receipt = read_json(receipt_path)
    if not receipt or receipt.get("qc_pass") is not True:
        raise NonRetryableError(f"Missing passing motion QC receipt: {receipt_path}")
    if not qc_path.is_file():
        raise NonRetryableError(f"Missing motion QC report: {qc_path}")
    qc_lines = [line.strip() for line in qc_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not qc_lines or any(not line.startswith("PASS ") for line in qc_lines):
        raise NonRetryableError(f"Motion QC report does not pass: {qc_path}")

    metadata = parse_youtube_metadata(social.read_text(encoding="utf-8"))
    return video, receipt_path, metadata


def _uploaded(state: dict, num: int) -> bool:
    entry = state["uploads"].get(str(num), {})
    if not isinstance(entry, dict):
        raise NonRetryableError(f"Invalid upload record for Kural {num}")
    if entry.get("video_id"):
        return True

    receipt_path = config.OUTPUT_DIR / f"kural_{num}_motion.json"
    receipt = read_json(receipt_path, {}) or {}
    if receipt.get("video_id"):
        state["uploads"][str(num)] = {
            "video_id": receipt["video_id"],
            "publish_at": receipt.get("publish_at"),
            "uploaded_at": receipt.get("uploaded_at"),
        }
        return True
    return False


def _plan(state: dict, now: datetime | None = None) -> tuple[list[tuple[int, Path, Path, dict]], dict]:
    pending = []
    for num in KURAL_NUMBERS:
        if not _uploaded(state, num):
            video, receipt_path, metadata = _assets(num)
            pending.append((num, video, receipt_path, metadata))

    if not pending:
        return [], {}

    saved = state.get("publish_at")
    if not isinstance(saved, dict) or any(str(num) not in saved for num, *_ in pending):
        has_scheduled_upload = any(
            isinstance(entry, dict) and entry.get("publish_at")
            for entry in state["uploads"].values()
        )
        if has_scheduled_upload:
            raise NonRetryableError(
                "Some Kurals are already scheduled, but the remaining publish slots are missing. "
                "Review motion_uploads.json and YouTube Studio before continuing."
            )
        return pending, release_slots(tuple(num for num, *_ in pending), now)

    current = now or datetime.now(IST)
    if current.tzinfo is None:
        current = current.replace(tzinfo=IST)
    else:
        current = current.astimezone(IST)
    expired = [num for num, *_ in pending
               if datetime.fromisoformat(saved[str(num)].replace("Z", "+00:00")) <= current]
    if expired:
        if state["uploads"]:
            raise NonRetryableError(
                f"Scheduled slots expired for Kurals {expired}, while other uploads may already "
                "be public. Review YouTube Studio before continuing."
            )
        return pending, release_slots(KURAL_NUMBERS, now)
    return pending, saved


def upload_motion_kural(num: int) -> int:
    """Upload one motion Short as Unlisted for a safe end-to-end publishing test."""
    if num not in KURAL_NUMBERS:
        raise NonRetryableError(f"Single motion upload supports Kurals {KURAL_NUMBERS[0]}–{KURAL_NUMBERS[-1]}")

    state = _load_state()
    if _uploaded(state, num):
        log.info("Kural %d is already uploaded; skipping duplicate", num)
        return 0
    if config.YT_PRIVACY != "unlisted":
        raise NonRetryableError(
            "The Kural pilot must be Unlisted. Set YT_PRIVACY=unlisted in .env before continuing."
        )

    video, receipt_path, metadata = _assets(num)
    from uploader import get_credentials, upload_video

    get_credentials(interactive=False)
    video_id = upload_video(video, metadata["title"], metadata["description"], metadata["tags"])
    uploaded_at = datetime.now().isoformat(timespec="seconds")
    state["uploads"][str(num)] = {
        "video_id": video_id,
        "uploaded_at": uploaded_at,
        "privacy": "unlisted",
    }
    write_json_atomic(UPLOAD_STATE_FILE, state)

    receipt = read_json(receipt_path, {}) or {}
    receipt.update(video_id=video_id, uploaded_at=uploaded_at, privacy="unlisted")
    write_json_atomic(receipt_path, receipt)
    log.info("Kural %d uploaded Unlisted: https://youtube.com/shorts/%s", num, video_id)
    return 0


def _log_plan(pending: list[tuple[int, Path, Path, dict]], slots: dict) -> None:
    if not pending:
        log.info("No remaining motion Shorts to upload; Kurals 1–2 are excluded.")
        return
    log.info("Planned Athigaram 1 motion uploads (Kural 1–2 excluded):")
    for num, video, _, metadata in pending:
        utc = datetime.fromisoformat(slots[str(num)].replace("Z", "+00:00"))
        local = utc.astimezone(IST).strftime("%Y-%m-%d %I:%M %p IST")
        log.info("  Kural %d | %s | %s | %s", num, local, metadata["title"], video.name)


def plan_motion_batch(now: datetime | None = None) -> int:
    """Preflight the remaining motion videos and print their scheduled release times."""
    state = _load_state()
    pending, slots = _plan(state, now)
    _log_plan(pending, slots)
    return 0


def upload_motion_batch(now: datetime | None = None) -> int:
    """Upload Kurals 3–10 as private videos scheduled in the next 11:00–17:00 IST window."""
    state = _load_state()
    pending, slots = _plan(state, now)
    _log_plan(pending, slots)
    if not pending:
        return 0

    from uploader import get_credentials, upload_video

    get_credentials(interactive=False)
    state["publish_at"] = slots
    write_json_atomic(UPLOAD_STATE_FILE, state)

    for num, video, receipt_path, metadata in pending:
        publish_at = slots[str(num)]
        video_id = upload_video(video, metadata["title"], metadata["description"], metadata["tags"],
                                publish_at=publish_at)
        record = {
            "video_id": video_id,
            "publish_at": publish_at,
            "uploaded_at": datetime.now().isoformat(timespec="seconds"),
        }
        state["uploads"][str(num)] = record
        write_json_atomic(UPLOAD_STATE_FILE, state)

        receipt = read_json(receipt_path, {}) or {}
        receipt.update(video_id=video_id, publish_at=publish_at,
                       uploaded_at=record["uploaded_at"], privacy="private")
        write_json_atomic(receipt_path, receipt)
        log.info("Kural %d queued: https://youtube.com/shorts/%s", num, video_id)
    return 0
