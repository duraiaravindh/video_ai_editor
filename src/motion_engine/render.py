"""HTML/CSS/SVG → MP4 for the motion template.

Playwright's own headless Chromium (the copy already installed for Playwright; never the
Flow Chrome profile) opens template.html once, then for every frame t = i / 30 it calls
renderAt(t) and takes a JPEG screenshot that is piped straight into FFmpeg — no frame
files on disk. One page, one frame at a time (concurrency 1). Encoder: the AMD hardware
H.264 encoder (h264_amf) when it works, else libx264 -preset veryfast.
"""
from __future__ import annotations

import logging
import subprocess
import time
from pathlib import Path

import config

log = logging.getLogger("motion")
ENGINE = Path(__file__).resolve().parent
TEMPLATE = ENGINE / "template.html"
FPS = 30
# Chromium's JPEGs are full-range BT.601; the Short is TV-range BT.709.
COLOUR = ("scale=in_range=full:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,"
          "format=yuv420p")
TAGS = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
X264 = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-profile:v", "high"]
AMF = ["-c:v", "h264_amf", "-quality", "quality", "-rc", "cqp", "-qp_i", "18", "-qp_p", "20",
       "-profile:v", "high"]


def pick_encoder() -> tuple[str, list[str]]:
    """('h264_amf', args) if the AMD encoder takes a 1080x1920 test frame, else libx264."""
    test = [config.FFMPEG_BIN, "-v", "error", "-hide_banner", "-f", "lavfi", "-i",
            "color=c=0x3B2114:s=1080x1920:r=30:d=0.2", "-vf", "format=yuv420p", *AMF, "-f", "null", "-"]
    try:
        if subprocess.run(test, capture_output=True, timeout=60).returncode == 0:
            return "h264_amf", AMF
    except Exception:  # noqa: BLE001
        pass
    return "libx264", X264


def _installed_chromium() -> Path | None:
    """The headless Chromium Playwright already downloaded (newest build), if any."""
    root = Path.home() / "AppData" / "Local" / "ms-playwright"
    found = sorted(root.glob("chromium_headless_shell-*/chrome-headless-shell-win64/chrome-headless-shell.exe"))
    found += sorted(root.glob("chromium-*/chrome-win*/chrome.exe"))
    return found[-1] if found else None


def _launch(pw):
    """Reuse a browser already on this PC: Playwright's own Chromium, else installed Chrome
    (a fresh throwaway session — never the Flow profile). Nothing is downloaded."""
    try:
        return pw.chromium.launch(headless=True)
    except Exception as exc:  # noqa: BLE001 — Playwright wants a different build: use what we have
        exe = _installed_chromium()
        if exe:
            log.info("Using the installed Chromium %s", exe.parent.parent.name)
            return pw.chromium.launch(headless=True, executable_path=str(exe))
        log.info("Using installed Google Chrome (%s)", str(exc).splitlines()[0][:80])
        return pw.chromium.launch(headless=True, channel="chrome")


class Page:
    """template.html loaded with the episode timeline, ready to draw any moment."""

    def __init__(self, timeline: dict):
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        self.browser = _launch(self._pw)
        self.page = self.browser.new_page(viewport={"width": config.VIDEO_W, "height": config.VIDEO_H},
                                          device_scale_factor=1)
        self.errors: list[str] = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.on("console", lambda m: m.type == "error" and self.errors.append(m.text))
        self.page.goto(TEMPLATE.as_uri())
        self.page.evaluate("tl => window.init(tl)", timeline)
        self.page.wait_for_function("window.__ready === true", timeout=30000)
        self._check()

    def _check(self) -> None:
        if self.errors:
            raise RuntimeError("Motion template error: " + " | ".join(self.errors[:3]))

    def frame(self, t: float, quality: int = 92) -> bytes:
        self.page.evaluate("t => window.renderAt(t)", t)
        shot = self.page.screenshot(type="jpeg", quality=quality)
        self._check()
        return shot

    def close(self) -> None:
        try:
            self.browser.close()
        finally:
            self._pw.stop()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def stills(timeline: dict, times: list[float], out_dir: Path, prefix: str = "still") -> list[Path]:
    """PNG-quality JPEG stills at the given times (for quick visual checks)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    with Page(timeline) as pg:
        for t in times:
            p = out_dir / f"{prefix}_{t:06.2f}.jpg"
            p.write_bytes(pg.frame(t, 95))
            paths.append(p)
    return paths


def render(timeline: dict, out_mp4: Path, software: bool = False) -> Path:
    """Every frame → FFmpeg (video only). Returns out_mp4."""
    total = float(timeline["duration"])
    n = int(round(total * FPS))
    name, enc = ("libx264", X264) if software else pick_encoder()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    part = out_mp4.with_name(out_mp4.stem + ".partial.mp4")
    cmd = [config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", "-f", "image2pipe",
           "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-", "-vf", COLOUR, *enc, "-r", str(FPS),
           "-pix_fmt", "yuv420p", *TAGS, "-an", str(part)]
    log.info("Rendering %d frames (%.1f s) with Chromium → FFmpeg %s…", n, total, name)
    t0 = time.monotonic()
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        with Page(timeline) as pg:
            for i in range(n):
                ff.stdin.write(pg.frame(i / FPS))
                if i and i % 300 == 0:
                    el = time.monotonic() - t0
                    log.info("  frame %d/%d (%.0f s so far, ~%.0f s left)", i, n, el, el / i * (n - i))
    finally:
        ff.stdin.close()
        err = ff.stderr.read().decode("utf-8", "replace")
        ff.wait()
    if ff.returncode:
        part.unlink(missing_ok=True)
        if name == "h264_amf":  # hardware encoder failed mid-way: once more in software
            log.warning("h264_amf failed (%s) — rendering again with libx264", err[-200:])
            return render(timeline, out_mp4, software=True)
        raise RuntimeError(f"FFmpeg failed: {err[-400:]}")
    part.replace(out_mp4)
    log.info("Video frames done in %.0f s (%s)", time.monotonic() - t0, name)
    return out_mp4
