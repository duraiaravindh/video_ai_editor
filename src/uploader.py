"""YouTube Data API v3 resumable upload (Desktop OAuth: client_secrets.json → token.json)."""
from __future__ import annotations

import logging
import time
from pathlib import Path

import config
from utils import NonRetryableError, retry

log = logging.getLogger("uploader")


def get_credentials(interactive: bool = False):
    """Load token.json, refreshing it if needed. Only opens a browser when interactive."""
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    creds = None
    if config.TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(config.TOKEN_FILE), config.YT_SCOPES)
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            config.TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
            return creds
        except RefreshError as exc:
            log.warning("Saved YouTube token could not be refreshed: %s", exc)
    if not interactive:
        raise NonRetryableError(
            "No valid YouTube token. Run once interactively:  python src\\main.py --auth"
        )
    if not config.CLIENT_SECRETS_FILE.exists():
        raise NonRetryableError(f"Missing {config.CLIENT_SECRETS_FILE.name} (Desktop OAuth client)")
    flow = InstalledAppFlow.from_client_secrets_file(str(config.CLIENT_SECRETS_FILE), config.YT_SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent")
    config.TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
    log.info("YouTube authorisation saved to %s", config.TOKEN_FILE.name)
    return creds


def _is_retryable(exc: BaseException) -> bool:
    import httplib2
    from googleapiclient.errors import HttpError, ResumableUploadError

    if isinstance(exc, (HttpError, ResumableUploadError)):
        status = getattr(getattr(exc, "resp", None), "status", None)
        return status in (429, 500, 502, 503, 504)
    return isinstance(exc, (ConnectionError, TimeoutError, OSError, httplib2.HttpLib2Error))


UPLOAD_PARTS = "snippet,status,paidProductPlacementDetails"


def _upload_once(youtube, path: Path, body: dict) -> str:
    from googleapiclient.http import MediaFileUpload

    media = MediaFileUpload(str(path), mimetype="video/mp4", chunksize=config.YT_CHUNK_SIZE,
                            resumable=True)
    request = youtube.videos().insert(part=UPLOAD_PARTS, body=body, media_body=media)
    response = None
    while response is None:
        status, response = request.next_chunk(num_retries=3)
        if status:
            log.info("Upload progress: %d%%", int(status.progress() * 100))
    video_id = response.get("id")
    if not video_id:
        raise RuntimeError(f"Upload finished without a video id: {response}")
    return video_id


def next_publish_slot(last: str | None, now=None) -> str | None:
    """The next daily YT_PUBLISH_TIME_IST slot as an RFC 3339 UTC time, at least 1 hour from
    now and one day after the last scheduled Short (`last`, the same format). None = off."""
    from datetime import datetime, timedelta, timezone

    if not config.YT_PUBLISH_TIME_IST:
        return None
    try:
        hh, mm = (int(x) for x in config.YT_PUBLISH_TIME_IST.split(":"))
    except ValueError:
        log.warning("YT_PUBLISH_TIME_IST=%r is not HH:MM — scheduling is off", config.YT_PUBLISH_TIME_IST)
        return None
    ist = timezone(timedelta(hours=5, minutes=30))
    now = now or datetime.now(ist)
    slot = now.astimezone(ist).replace(hour=hh, minute=mm, second=0, microsecond=0)
    while slot < now + timedelta(hours=1):
        slot += timedelta(days=1)
    if last:
        prev = datetime.fromisoformat(last.replace("Z", "+00:00")).astimezone(ist)
        while slot < prev + timedelta(hours=23):
            slot += timedelta(days=1)
    return slot.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_body(title: str, description: str, tags: list[str], publish_at: str | None = None) -> dict:
    """videos.insert body. Every compliance field is sent explicitly — never left to defaults:
      * privacyStatus: omitting it no longer means private/unlisted (it can default to public)
      * paidProductPlacementDetails.hasPaidProductPlacement: omitting it no longer declares
        "no paid placement"
      * containsSyntheticMedia: AI voice + AI/animated visuals → True
      * publish_at: scheduled publishing — YouTube requires privacyStatus "private" with
        status.publishAt; the video turns public by itself at that time"""
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": tags,
            "categoryId": config.YT_CATEGORY_ID,
            "defaultLanguage": config.YT_LANGUAGE,
            "defaultAudioLanguage": config.YT_LANGUAGE,
        },
        "status": {
            "privacyStatus": config.YT_PRIVACY,  # "unlisted" unless YT_PRIVACY says otherwise
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": config.YT_SYNTHETIC_MEDIA,  # True by default
        },
        "paidProductPlacementDetails": {
            "hasPaidProductPlacement": False,
        },
    }
    if publish_at:
        body["status"]["privacyStatus"] = "private"
        body["status"]["publishAt"] = publish_at
    return body


def _thumbnail_file(path: Path) -> Path:
    """The thumbnail as a JPEG small enough for thumbnails.set (re-compressed if needed)."""
    if path.stat().st_size <= config.YT_THUMB_MAX_BYTES:
        return path
    from PIL import Image

    small = path.with_name(path.stem + "_upload.jpg")
    img = Image.open(path).convert("RGB")
    for quality in (90, 82, 74, 66, 58):
        img.save(small, "JPEG", quality=quality, optimize=True)
        if small.stat().st_size <= config.YT_THUMB_MAX_BYTES:
            break
        img = img.resize((int(img.width * 0.85), int(img.height * 0.85)))
    return small


def set_thumbnail(youtube, video_id: str, thumb: Path) -> bool:
    """Custom thumbnail after upload. Waits for YouTube to finish processing by retrying
    (30 s → 60 s → 120 s → 240 s). Never fails the upload: a problem is only logged
    (custom thumbnails need a phone-verified channel)."""
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    if thumb.stat().st_size > 50 * 1024 * 1024:
        log.warning("Thumbnail %s is over 50 MB — skipped", thumb.name)
        return False
    upload = _thumbnail_file(thumb)
    for wait in (30, 60, 120, 240):
        time.sleep(wait)
        try:
            youtube.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(
                str(upload), mimetype="image/jpeg")).execute()
            log.info("Custom thumbnail set from %s", thumb.name)
            return True
        except HttpError as exc:
            status = getattr(exc.resp, "status", None)
            if status == 403:
                log.warning("Thumbnail refused (403) — custom thumbnails need a verified channel "
                            "(youtube.com/verify). The video itself is uploaded fine.")
                return False
            log.info("Thumbnail not accepted yet (HTTP %s) — video probably still processing", status)
        except Exception as exc:  # noqa: BLE001
            log.info("Thumbnail attempt failed (%s)", exc)
    log.warning("Could not set the custom thumbnail — set it in YouTube Studio if you want it")
    return False


def channel_info(youtube=None) -> dict:
    """The channel the saved login uploads to: {"id", "title", "handle"}."""
    from googleapiclient.discovery import build

    youtube = youtube or build("youtube", "v3", credentials=get_credentials(), cache_discovery=False)
    items = youtube.channels().list(part="snippet", mine=True).execute().get("items", [])
    if not items:
        raise NonRetryableError("This Google login has no YouTube channel")
    sn = items[0]["snippet"]
    return {"id": items[0]["id"], "title": sn.get("title", ""), "handle": sn.get("customUrl", "")}


def check_channel(youtube=None) -> dict:
    """Stop unless the login's channel is config.YT_EXPECTED_CHANNEL (e.g. @kadhai_paalam)."""
    want = config.YT_EXPECTED_CHANNEL.lstrip("@").lower()
    try:
        ch = channel_info(youtube)
    except NonRetryableError:
        raise
    except Exception as exc:  # noqa: BLE001 - e.g. an old token without the readonly scope
        raise NonRetryableError(
            f"Could not confirm the YouTube channel ({str(exc)[:160]}). "
            "Sign in again:  python src\\main.py --auth") from exc
    if want and ch["handle"].lstrip("@").lower() != want:
        raise NonRetryableError(
            f"WRONG CHANNEL: signed in as '{ch['title']}' ({ch['handle'] or 'no handle'}), expected "
            f"{config.YT_EXPECTED_CHANNEL}. Nothing uploaded. Run  python src\\main.py --auth  "
            "and pick the right channel.")
    return ch


def upload_video(path: Path, title: str, description: str, tags: list[str],
                 thumbnail: Path | None = None, publish_at: str | None = None) -> str:
    """Upload as Unlisted (configurable, always explicit), or private + scheduled to go public
    at publish_at. Returns the YouTube video id."""
    from googleapiclient.discovery import build

    youtube = build("youtube", "v3", credentials=get_credentials(), cache_discovery=False)
    ch = check_channel(youtube)                     # never upload to the wrong channel
    log.info("Channel check OK: %s (%s)", ch["title"], ch["handle"])
    body = build_body(title, description, tags, publish_at)
    video_id = retry(_upload_once, youtube, Path(path), body, what="YouTube upload",
                     retry_if=_is_retryable)
    log.info("Uploaded: https://youtube.com/shorts/%s (privacy=%s, synthetic media=%s, paid "
             "placement=False)", video_id, body["status"]["privacyStatus"],
             body["status"]["containsSyntheticMedia"])
    if publish_at:
        log.info("Scheduled: YouTube will make it PUBLIC at %s (UTC) — change it in YouTube Studio "
                 "if needed", publish_at)
    log.info("Note: videos.list may not return containsSyntheticMedia on read-back even when "
             "YouTube Studio shows 'Altered content: Yes' — check Studio, not the API.")
    if thumbnail and Path(thumbnail).exists():
        set_thumbnail(youtube, video_id, Path(thumbnail))
    return video_id
