"""Make the overlay effect clips (original, generated in code; no stock footage, no rights issues).
Black background: the renderer blends them with "screen", so black leaves the picture untouched.

  assets/fx/light_leak_gold.mp4   2.0 s  a warm gold light leak that sweeps across, brightest at 0.8 s
  assets/fx/sparkles_gold.mp4     3.0 s  gold and white sparkles drifting up and twinkling

    python tools/make_fx.py
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
W, H, FPS = 540, 960, 30   # drawn at half size; the renderer scales up (soft light looks the same)
RNG = np.random.default_rng(7)


def write(frames, out: Path, n: int) -> None:
    import config

    out.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen([config.FFMPEG_BIN, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "16",
                             "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    for f in frames:
        proc.stdin.write(np.clip(f, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    proc.wait()
    print(f"wrote {out.relative_to(ROOT)} ({n / FPS:.1f} s)")


def light_leak(dur: float = 2.0, peak: float = 0.8):
    n = int(dur * FPS)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    for i in range(n):
        t = i / FPS
        env = np.exp(-((t - peak) / (0.38 if t < peak else 0.55)) ** 2)
        cx, cy = W * (-0.2 + 1.3 * t / dur), H * (0.25 + 0.15 * np.sin(t * 2))
        d = ((x - cx) / (W * 0.55)) ** 2 + ((y - cy) / (H * 0.45)) ** 2
        blob = np.exp(-d * 1.6)[..., None]
        streak = np.exp(-(((x - cx) * 0.8 + (y - cy) * 0.6) / (W * 0.12)) ** 2)[..., None] * 0.5
        col = np.array([255, 178, 70], np.float32) * blob + np.array([255, 236, 190], np.float32) * streak
        yield col * env * 0.95


def sparkles(dur: float = 3.0, count: int = 70):
    n = int(dur * FPS)
    px, py = RNG.uniform(0, W, count), RNG.uniform(H * 0.2, H * 1.0, count)
    vy, size = RNG.uniform(25, 70, count), RNG.uniform(1.2, 3.2, count)
    phase, born = RNG.uniform(0, 6.28, count), RNG.uniform(0, dur * 0.5, count)
    gold = RNG.random(count) < 0.7
    yy, xx = np.mgrid[-12:13, -12:13].astype(np.float32)
    for i in range(n):
        t = i / FPS
        img = np.zeros((H, W, 3), np.float32)
        fade = min(1.0, t / 0.3) * min(1.0, (dur - t) / 0.6)
        for k in range(count):
            age = t - born[k]
            if age < 0:
                continue
            tw = 0.55 + 0.45 * np.sin(phase[k] + t * 9)
            cx, cy = px[k] + 8 * np.sin(age * 2 + phase[k]), py[k] - vy[k] * age
            if not (12 <= cx < W - 13 and 12 <= cy < H - 13):
                continue
            r = size[k]
            core = np.exp(-(xx ** 2 + yy ** 2) / (2 * r * r))
            cross = (np.exp(-(yy ** 2) / 0.8) * np.exp(-np.abs(xx) / (r * 2.2)) +
                     np.exp(-(xx ** 2) / 0.8) * np.exp(-np.abs(yy) / (r * 2.2))) * 0.6
            glow = (core + cross)[..., None] * tw * fade
            col = np.array([255, 205, 90] if gold[k] else [255, 250, 235], np.float32)
            ix, iy = int(cx), int(cy)
            img[iy - 12:iy + 13, ix - 12:ix + 13] += glow * col
        yield img


if __name__ == "__main__":
    write(light_leak(), ROOT / "assets" / "fx" / "light_leak_gold.mp4", int(2.0 * FPS))
    write(sparkles(), ROOT / "assets" / "fx" / "sparkles_gold.mp4", int(3.0 * FPS))
