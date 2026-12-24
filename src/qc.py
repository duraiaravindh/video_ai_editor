"""Final quality check of a finished Short (brought over from the Namma Kadhai Reels editor's
engine/check_video.py, tuned for cartoon clips). Reports only what a program can verify.

Checks: size, fps, frame count, yuv420p, BT.709 colour tags, audio track, loudness about
-14 LUFS, true peak at or under -0.9 dBTP, and FROZEN stretches (a clip slowed down past its
end and held on its last frame). Cartoon line boil holds a drawing for up to 4 frames on
purpose, so only a still stretch of QC_FREEZE_FRAMES (default 15 = 0.5 s) or more counts.

    python src/qc.py output/kural_2001.mp4          # prints the report
"""
from __future__ import annotations

import json
import logging
import re
import subprocess
import sys
from pathlib import Path

import config

log = logging.getLogger("qc")


def _probe(path: Path) -> dict:
    out = subprocess.run([config.FFPROBE_BIN, "-v", "error", "-count_packets", "-show_entries",
                          "stream=codec_type,codec_name,width,height,pix_fmt,r_frame_rate,nb_read_packets,"
                          "color_transfer,color_primaries,color_space:format=duration",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def _loudness(path: Path) -> tuple[float | None, float | None]:
    err = subprocess.run([config.FFMPEG_BIN, "-hide_banner", "-nostats", "-i", str(path), "-vn",
                          "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    i = re.findall(r"^\s+I:\s+(-?[\d.]+) LUFS", err, re.M)
    p = re.findall(r"^\s+Peak:\s+(-?[\d.]+) dBFS", err, re.M)
    return (float(i[-1]) if i else None), (float(p[-1]) if p else None)


def frozen_runs(path: Path, fps: float, min_frames: int) -> tuple[int, list[tuple[float, float]]]:
    """[(start s, length s)] of stretches where the picture doesn't change for min_frames+."""
    import numpy as np

    w, h = 320, 568
    proc = subprocess.Popen([config.FFMPEG_BIN, "-v", "error", "-i", str(path), "-an", "-vf",
                             f"scale={w}:{h}:flags=area,format=gray", "-fps_mode", "passthrough",
                             "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    size, prev, n, run, runs = w * h, None, 0, 0, []
    while True:
        b = proc.stdout.read(size)
        if len(b) < size:
            break
        f = np.frombuffer(b, np.uint8).astype(np.int16)
        if prev is not None:
            if np.abs(f - prev).mean() < 0.05:
                run += 1
            else:
                if run + 1 >= min_frames:
                    runs.append((round((n - run - 1) / fps, 1), round((run + 1) / fps, 1)))
                run = 0
        prev, n = f, n + 1
    if run + 1 >= min_frames:
        runs.append((round((n - run - 1) / fps, 1), round((run + 1) / fps, 1)))
    proc.wait()
    return n, runs


def check_video(path: Path) -> list[tuple[str, bool, str]]:
    """[(check, ok, detail)] for a finished Short."""
    path = Path(path)
    info = _probe(path)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    au = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    dur = float(info["format"]["duration"])
    num, den = map(int, v["r_frame_rate"].split("/"))
    fps = num / den
    res = [("size", (v["width"], v["height"]) == (config.VIDEO_W, config.VIDEO_H), f"{v['width']}x{v['height']}"),
           ("fps", abs(fps - config.VIDEO_FPS) < 0.01, f"{fps:.3f}")]
    nb = int(v.get("nb_read_packets", 0))
    res.append(("frame count", abs(nb - dur * fps) <= 2, f"{nb} for {dur:.2f} s"))
    res.append(("pixel format", v.get("pix_fmt") == "yuv420p", str(v.get("pix_fmt"))))
    tags = (v.get("color_primaries"), v.get("color_transfer"), v.get("color_space"))
    res.append(("colour tags", all(t == "bt709" for t in tags), "/".join(str(t) for t in tags)))
    res.append(("audio track", au is not None, au["codec_name"] if au else "missing"))
    if au:
        i, p = _loudness(path)
        res.append(("loudness", i is not None and -15.0 <= i <= -13.0, f"{i} LUFS (want about -14)"))
        res.append(("true peak", p is not None and p <= -0.9, f"{p} dBTP (want <= -0.9)"))
    n, runs = frozen_runs(path, fps, config.QC_FREEZE_FRAMES)
    res.append(("no frozen stretches", not runs,
                ", ".join(f"{s:.1f}s for {l:.1f}s" for s, l in runs[:8]) if runs else f"{n} frames scanned"))
    return res


def report(path: Path, write: bool = True) -> bool:
    """Log the checks (problems are warnings, never a failed run) and write <video>_qc.txt."""
    path = Path(path)
    try:
        res = check_video(path)
    except Exception as exc:  # noqa: BLE001 — a review aid, never a failure
        log.warning("Quality check could not run: %s", exc)
        return False
    width = max(len(r[0]) for r in res)
    lines = [f"{'PASS' if ok else 'WARN'}  {name.ljust(width)}  {detail}" for name, ok, detail in res]
    for line, (_, ok, _) in zip(lines, res):
        (log.info if ok else log.warning)("QC %s", line)
    if write:
        path.with_name(path.stem + "_qc.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return all(ok for _, ok, _ in res)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.exit(0 if report(Path(sys.argv[1]), write=False) else 1)
