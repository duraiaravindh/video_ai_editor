"""Make the channel's music and sound effects from scratch (no downloads, no licences needed).

  assets/bgm/flute_soft.mp3      48 s: a tanpura drone (Sa-Pa, D) under a slow bamboo-flute line in
                                 raga Mohanam (S R G P D), soft room reverb. The pipeline plays it at
                                 BGM_VOLUME, dips it before the dialogue line and lifts it under the punchline.
  assets/sfx/kural_chime.mp3     a small temple bell, struck once, as the Kural appears (0.0 s)
  assets/sfx/whoosh_soft.mp3     a soft airy whoosh for the cut into the story
  assets/sfx/impact_soft.mp3     a soft hit under the headline word        (python tools/make_sounds.py fx)
  assets/sfx/shimmer_gold.mp3    gold-sparkle glints under the sparkle overlay

Run:  python tools/make_sounds.py        (needs numpy and ffmpeg on PATH)
Everything is synthesised from sine waves and noise with a fixed random seed: same files every run.
"""
from __future__ import annotations

import subprocess
import tempfile
import wave
from pathlib import Path

import sys

import numpy as np

SR = 44100
ROOT = Path(__file__).resolve().parents[1]
RNG = np.random.default_rng(7)


def write_mp3(x: np.ndarray, out: Path, peak_db: float = -1.0) -> None:
    x = x / (np.max(np.abs(x)) + 1e-9) * 10 ** (peak_db / 20)
    stereo = np.stack([x, x], axis=1) if x.ndim == 1 else x
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "t.wav"
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((np.clip(stereo, -1, 1) * 32767).astype("<i2").tobytes())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-c:a", "libmp3lame", "-b:a", "192k", str(out)], check=True)
    print("wrote", out.relative_to(ROOT), f"({len(stereo) / SR:.1f} s)")


def reverb(x: np.ndarray, seconds: float = 1.8, mix: float = 0.28) -> np.ndarray:
    n = int(SR * seconds)
    t = np.arange(n) / SR
    ir = RNG.standard_normal(n) * np.exp(-t / (seconds / 6.9))
    ir = np.convolve(ir, np.ones(8) / 8, mode="same")          # darker tail
    ir /= np.sqrt(np.sum(ir ** 2))
    L = len(x) + n
    nfft = 1 << (L - 1).bit_length()
    wet = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)[: len(x)]
    return (1 - mix) * x + mix * wet / (np.max(np.abs(wet)) + 1e-9) * np.max(np.abs(x))


# ---------------------------------------------------------------- music
SA = 146.83   # D3
def tanpura(dur: float) -> np.ndarray:
    out = np.zeros(int(SR * (dur + 6)))
    cycle = [SA * 1.5, SA * 2, SA * 2, SA]          # Pa, Sa', Sa', low Sa
    step, t0 = 0.62, 0.0
    i = 0
    while t0 < dur:
        f0 = cycle[i % 4]
        n = int(SR * 5.5); t = np.arange(n) / SR
        tone = np.zeros(n)
        for h in range(1, 14):
            buzz = 1 + 0.6 * np.sin(2 * np.pi * (0.35 + 0.05 * h) * t + h)   # the jawari shimmer
            tone += (1 / h ** 0.75) * buzz * np.sin(2 * np.pi * f0 * h * t * (1 + 0.0004 * np.sin(2 * np.pi * 0.2 * t)))
        tone *= np.exp(-t / 2.2) * np.minimum(1, t / 0.01)
        s = int(SR * t0); out[s:s + n] += tone * (0.9 if i % 4 == 3 else 0.7)
        t0 += step; i += 1
    return out[: int(SR * dur)]


MOHANAM = {"S": 1.0, "R": 9 / 8, "G": 5 / 4, "P": 3 / 2, "D": 5 / 3}
def note_hz(n: str) -> float:
    octv = n.count("'") - n.count(",")
    return SA * 2 * MOHANAM[n.strip("',")] * 2 ** octv     # flute an octave above the drone's Sa


# a calm phrase book: (note, beats); "-" is a rest. One beat = 0.75 s.
PHRASES = [
    [("G", 1), ("P", 1), ("D", 2), ("P", 1), ("G", 1), ("R", 2), ("-", 2)],
    [("S", 1), ("R", 1), ("G", 2), ("P", 1.5), ("G", 0.5), ("R", 2), ("-", 2)],
    [("P", 1), ("D", 1), ("S'", 2), ("D", 1), ("P", 1), ("G", 2), ("-", 2)],
    [("G", 1), ("R", 1), ("S", 1), ("D,", 1), ("S", 3), ("-", 3)],
]
def flute(dur: float) -> np.ndarray:
    out = np.zeros(int(SR * (dur + 2)))
    beat, t0, prev = 0.75, 2.5, None
    k = 0
    while t0 < dur - 3:
        for n, b in PHRASES[k % len(PHRASES)]:
            d = b * beat
            if n != "-":
                f = note_hz(n); m = int(SR * (d + 0.25)); t = np.arange(m) / SR
                f_from = prev if prev else f
                glide = f + (f_from - f) * np.exp(-t / 0.06)                   # a little meend into the note
                vib = 1 + 0.006 * np.sin(2 * np.pi * 5.2 * t) * np.minimum(1, t / 0.5)
                ph = 2 * np.pi * np.cumsum(glide * vib) / SR
                env = np.minimum(1, t / 0.09) * np.clip((d + 0.2 - t) / 0.25, 0, 1)
                breath = np.convolve(RNG.standard_normal(m), np.ones(30) / 30, mode="same") * 0.04
                tone = (np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.07 * np.sin(3 * ph) + breath) * env
                s = int(SR * t0); out[s:s + m] += tone[: len(out) - s]
                prev = f
            t0 += d
        k += 1
    return out[: int(SR * dur)]


def bgm(dur: float = 48.0) -> np.ndarray:
    x = 0.55 * tanpura(dur) / 6 + 0.5 * flute(dur)
    x = reverb(x, 2.2, 0.32)
    fade = int(SR * 2.0); x[:fade] *= np.linspace(0, 1, fade); x[-fade:] *= np.linspace(1, 0, fade)
    return x


# ---------------------------------------------------------------- effects
def bell(dur: float = 3.8) -> np.ndarray:
    t = np.arange(int(SR * dur)) / SR; f0 = 587.3   # D5
    x = np.zeros_like(t)
    for r, a, tau in [(0.5, 0.5, 2.5), (1.0, 1.0, 1.8), (1.19, 0.55, 1.2), (1.56, 0.45, 1.0), (2.0, 0.35, 0.9), (2.51, 0.25, 0.6), (2.66, 0.2, 0.5), (3.01, 0.15, 0.4), (4.1, 0.1, 0.25)]:
        x += a * np.sin(2 * np.pi * f0 * r * t + r) * np.exp(-t / tau) * (1 + 0.15 * np.sin(2 * np.pi * 3.1 * r * t))
    strike = RNG.standard_normal(len(t)) * np.exp(-t / 0.004) * 0.3
    return reverb(x + strike, 1.5, 0.25)


def whoosh(dur: float = 0.8) -> np.ndarray:
    n = int(SR * dur); noise = RNG.standard_normal(n); frame, hop = 2048, 512
    out = np.zeros(n + frame); win = np.hanning(frame); freqs = np.fft.rfftfreq(frame, 1 / SR)
    for i, s in enumerate(range(0, n - frame, hop)):
        u = s / max(1, n - frame); fc = 350 + 2400 * u ** 1.5
        band = np.exp(-0.5 * ((freqs - fc) / (0.6 * fc)) ** 2)
        out[s:s + frame] += np.fft.irfft(np.fft.rfft(noise[s:s + frame] * win) * band, frame) * win
    out = out[:n]; t = np.arange(n) / n
    return out * np.sin(np.pi * t) ** 2


def impact(dur: float = 1.6) -> np.ndarray:
    """A soft cinematic hit for a headline word: a low drum-like thump (pitch falling 95→48 Hz),
    a short bright click on top, then a little room."""
    n = int(SR * dur); t = np.arange(n) / SR
    f = 48 + 47 * np.exp(-t * 18)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 5.5)
    click = RNG.standard_normal(n) * np.exp(-t * 90) * 0.35
    return reverb(body + click, 1.2, 0.18)


def shimmer(dur: float = 2.4) -> np.ndarray:
    """Gold-sparkle glints: a few high soft bell partials scattered in time, gently reverberant."""
    n = int(SR * dur); out = np.zeros(n); t = np.arange(n) / SR
    for k in range(14):
        at = int(SR * (0.05 + 1.6 * RNG.random())); hz = 2200 + 2600 * RNG.random()
        seg = t[: n - at]
        out[at:] += (np.sin(2 * np.pi * hz * seg) + 0.4 * np.sin(2 * np.pi * hz * 2.76 * seg)) * np.exp(-seg * 7) * 0.25
    return reverb(out * np.sin(np.pi * t / dur) ** 0.5, 2.0, 0.35)


if __name__ == "__main__" and "fx" in sys.argv[1:]:   # only the effect sounds added later
    write_mp3(impact(), ROOT / "assets" / "sfx" / "impact_soft.mp3", -2.0)
    write_mp3(shimmer(), ROOT / "assets" / "sfx" / "shimmer_gold.mp3", -4.0)
elif __name__ == "__main__":
    write_mp3(bgm(), ROOT / "assets" / "bgm" / "flute_soft.mp3", -3.0)
    write_mp3(bell(), ROOT / "assets" / "sfx" / "kural_chime.mp3", -2.0)
    write_mp3(whoosh(), ROOT / "assets" / "sfx" / "whoosh_soft.mp3", -3.0)
