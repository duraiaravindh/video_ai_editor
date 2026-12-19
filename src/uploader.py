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


def build_body(title: str, description: str, tags: list[str]) -> dict:
    """videos.insert body. Every compliance field is sent explicitly — never left to defaults:
      * privacyStatus: omitting it no longer means private/unlisted (it can default to public)
      * paidProductPlacementDetails.hasPaidProductPlacement: omitting it no longer declares
        "no paid placement"
      * containsSyntheticMedia: AI voice + AI/animated visuals → True"""
    return {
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


def upload_video(path: Path, title: str, description: str, tags: list[str],
                 thumbnail: Path | None = None) -> str:
    """Upload as Unlisted (configurable, always explicit). Returns the YouTube video id."""
    from googleapiclient.discovery import build

    youtube = build("youtube", "v3", credentials=get_credentials(), cache_discovery=False)
    body = build_body(title, description, tags)
    video_id = retry(_upload_once, youtube, Path(path), body, what="YouTube upload",
                     retry_if=_is_retryable)
    log.info("Uploaded: https://youtube.com/shorts/%s (privacy=%s, synthetic media=%s, paid "
             "placement=False)", video_id, body["status"]["privacyStatus"],
             body["status"]["containsSyntheticMedia"])
    log.info("Note: videos.list may not return containsSyntheticMedia on read-back even when "
             "YouTube Studio shows 'Altered content: Yes' — check Studio, not the API.")
    if thumbnail and Path(thumbnail).exists():
        set_thumbnail(youtube, video_id, Path(thumbnail))
    return video_id
