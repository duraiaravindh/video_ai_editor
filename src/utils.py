"""Shared helpers: UTF-8 logging, retry with backoff, subprocess/ffprobe, atomic JSON."""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Callable

import config

log = logging.getLogger("utils")


class NonRetryableError(Exception):
    """Raise inside a retried function to stop retrying immediately."""


# --------------------------------------------------------------------------- logging
def setup_logging(verbose: bool = False) -> None:
    """Log to stdout and state/pipeline.log, both UTF-8 so Tamil text never crashes."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(name)-10s | %(message)s", "%Y-%m-%d %H:%M:%S"
    )
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(logging.DEBUG if verbose else logging.INFO)

    file_handler = RotatingFileHandler(
        config.LOG_FILE, maxBytes=2_000_000, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(fmt)
    root.addHandler(file_handler)

    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(fmt)
    root.addHandler(console)

    for noisy in ("googleapiclient.discovery_cache", "urllib3", "httpx", "httpx2", "httpcore",
                  "google_genai", "asyncio", "aiohttp"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


# --------------------------------------------------------------------------- retry
def retry(
    fn: Callable[..., Any],
    *args: Any,
    what: str = "operation",
    delays: tuple[float, ...] | None = None,
    retry_if: Callable[[BaseException], bool] | None = None,
    **kwargs: Any,
) -> Any:
    """Call fn, retrying with exponential-style waits (default 10s → 30s → 60s).

    NonRetryableError (or any error rejected by retry_if) is re-raised at once.
    """
    delays = config.RETRY_DELAYS if delays is None else delays
    attempts = len(delays) + 1
    for attempt in range(1, attempts + 1):
        try:
            return fn(*args, **kwargs)
        except NonRetryableError:
            raise
        except Exception as exc:  # noqa: BLE001 — we re-raise after the last attempt
            if retry_if is not None and not retry_if(exc):
                raise
            if attempt == attempts:
                log.error("%s failed after %d attempts: %s", what, attempts, exc)
                raise
            wait = delays[attempt - 1]
            log.warning("%s failed (attempt %d/%d): %s — retrying in %ss",
                        what, attempt, attempts, exc, wait)
            time.sleep(wait)
    raise RuntimeError("unreachable")


# --------------------------------------------------------------------------- subprocess
def run_cmd(cmd: list[Any], what: str = "command", cwd: Path | None = None,
            timeout: float | None = None) -> subprocess.CompletedProcess:
    """Run a command (no shell), raising RuntimeError with the stderr tail on failure."""
    cmd = [str(c) for c in cmd]
    log.debug("Running: %s", subprocess.list2cmdline(cmd))
    kwargs: dict[str, Any] = {}
    if os.name == "nt":  # no console pop-ups when launched by Task Scheduler
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, **kwargs)
    if proc.returncode != 0:
        tail = "\n".join((proc.stderr or "").strip().splitlines()[-25:])
        raise RuntimeError(f"{what} failed (exit {proc.returncode}):\n{tail}")
    return proc


def check_binaries() -> None:
    """Fail fast if ffmpeg/ffprobe are missing or lack the filters we need."""
    for binary in (config.FFMPEG_BIN, config.FFPROBE_BIN):
        if not shutil.which(binary):
            raise NonRetryableError(f"'{binary}' not found in PATH. Install FFmpeg and add it to PATH.")
    filters = run_cmd([config.FFMPEG_BIN, "-hide_banner", "-filters"], "ffmpeg -filters").stdout
    missing = [f for f in ("subtitles", "zoompan", "xfade", "sidechaincompress", "amix")
               if f" {f} " not in filters]
    if missing:
        raise NonRetryableError(
            f"Your ffmpeg build lacks filters {missing}. Install a full build (e.g. gyan.dev) with libass."
        )


def ffprobe_json(path: Path) -> dict:
    out = run_cmd([config.FFPROBE_BIN, "-v", "error", "-print_format", "json",
                   "-show_format", "-show_streams", str(path)], f"ffprobe {Path(path).name}").stdout
    return json.loads(out)


def media_duration(path: Path) -> float:
    return float(ffprobe_json(path)["format"]["duration"])


def is_valid_clip(path: Path, min_bytes: int = 100_000) -> bool:
    """True if `path` is a real video: exists, > min_bytes, has a video stream (ffprobe), > 1 s."""
    path = Path(path)
    try:
        if not path.is_file() or path.stat().st_size <= min_bytes:
            return False
        info = ffprobe_json(path)
        has_video = any(s.get("codec_type") == "video" for s in info.get("streams", []))
        return has_video and float(info.get("format", {}).get("duration", 0)) > 1.0
    except Exception:  # noqa: BLE001 — corrupt/partial file
        return False


def ffmpeg_filter_path(path: Path) -> str:
    """Escape a Windows path for use inside a quoted filter option, e.g.
    subtitles=filename='C\\:/Users/me/temp/captions.ass'.

    Backslashes become '/', the drive colon is escaped for the option parser, and a
    literal apostrophe is written as close-quote, escaped quote, reopen-quote.
    """
    text = str(Path(path).resolve()).replace("\\", "/")
    text = text.replace(":", "\\:")
    return text.replace("'", r"'\\\''")


# --------------------------------------------------------------------------- JSON
def read_json(path: Path, default: Any = None) -> Any:
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return default


def write_json_atomic(path: Path, data: Any) -> None:
    """Write JSON via temp file + rename so a crash never leaves a half-written file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    for attempt in range(5):  # OneDrive/antivirus can briefly lock files on Windows
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.5)
