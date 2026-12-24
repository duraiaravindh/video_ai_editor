"""Sound for the motion Shorts (--visuals motion): micro sound effects and ambience made in
Python (numpy, ₹0, nothing downloaded), plus the final mix.

  whoosh   on every horizontal page-swipe (pans right → left with the swipe)
  pop      speech bubbles, badges          pluck   each decode arrow, the lens
  ding     each checklist tick             beeps   the alarm clock
  rain     ambience bed for the storm      thunder with each lightning flash
  chime / impact / shimmer: the soft files already in assets/sfx/

mix(): voice (80 Hz high-pass, loudness-corrected) + flute bed (ducked under the voice, dips
for the rain, fades over the last 0.8 s) + the effects track → one -14 LUFS stereo WAV.
"""
from __future__ import annotations

import logging
import re
import subprocess
import wave
from pathlib import Path

import numpy as np

import config
from utils import run_cmd

log = logging.getLogger("sfx")
SR = 48000
RNG = np.random.default_rng(605)


# --------------------------------------------------------------------------- building blocks
def _t(dur: float) -> np.ndarray:
    return np.arange(int(dur * SR)) / SR


def _onepole(x: np.ndarray, cutoff: np.ndarray | float) -> np.ndarray:
    """One-pole low-pass with a (possibly moving) cutoff in Hz."""
    c = np.broadcast_to(np.asarray(cutoff, dtype=np.float64), x.shape)
    a = 1 - np.exp(-2 * np.pi * c / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += a[i] * (x[i] - acc)
        y[i] = acc
    return y


def _load(path: Path) -> np.ndarray | None:
    """An audio file → mono float32 at 48 kHz (None if missing)."""
    if not Path(path).exists():
        return None
    proc = subprocess.run([config.FFMPEG_BIN, "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR),
                           "-f", "f32le", "-"], capture_output=True, timeout=60)
    return np.frombuffer(proc.stdout, np.float32).copy() if proc.returncode == 0 else None


def whoosh(dur: float = 0.6) -> np.ndarray:
    """Filtered-noise swoosh; returns stereo (n, 2) panning right → left."""
    t = _t(dur)
    k = t / dur
    cutoff = 300 + 4200 * np.sin(np.pi * np.clip(k * 1.1, 0, 1)) ** 2
    x = _onepole(RNG.standard_normal(len(t)), cutoff)
    x -= _onepole(x, 180.0)                                     # take the rumble out
    env = np.sin(np.pi * np.clip(k, 0, 1)) ** 1.6
    x = x * env / (np.abs(x).max() + 1e-9)
    pan = np.clip(1 - k, 0, 1)                                  # 1 = right
    return np.stack([x * np.sqrt(1 - pan), x * np.sqrt(pan)], axis=1) * 0.9


def pop(freq: float = 700.0, dur: float = 0.16) -> np.ndarray:
    t = _t(dur)
    f = freq * (1 + 1.2 * np.exp(-t * 55))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 30)
    x[:60] += np.linspace(0.6, 0, 60) * RNG.standard_normal(60) * 0.3
    return x * 0.8


def pluck(freq: float = 660.0, dur: float = 0.5) -> np.ndarray:
    """Karplus-Strong plucked string."""
    n, period = int(dur * SR), int(SR / freq)
    buf = RNG.uniform(-1, 1, period)
    out = np.empty(n)
    for i in range(n):
        out[i] = buf[i % period]
        buf[i % period] = 0.996 * 0.5 * (buf[i % period] + buf[(i + 1) % period])
    return out * np.exp(-_t(dur) * 3.5) * 0.7


def ding(freq: float = 1320.0, dur: float = 0.6) -> np.ndarray:
    t = _t(dur)
    x = sum(a * np.sin(2 * np.pi * freq * m * t) * np.exp(-t * d)
            for m, a, d in ((1, 1.0, 6), (2.0, 0.35, 9), (3.01, 0.15, 14)))
    return x * 0.45


def beeps(dur: float) -> np.ndarray:
    t = _t(dur)
    gate = ((t % 0.5) < 0.09) | (((t % 0.5) > 0.16) & ((t % 0.5) < 0.25))
    x = (np.sin(2 * np.pi * 2300 * t) + 0.3 * np.sin(2 * np.pi * 6900 * t)) * gate
    return _onepole(x, 6000.0) * 0.5


def rain(dur: float) -> np.ndarray:
    n = int(dur * SR)
    hiss = _onepole(RNG.standard_normal(n), 3800.0)
    hiss -= _onepole(hiss, 400.0)
    drops = np.zeros(n)
    for i in RNG.integers(0, n - 400, int(dur * 70)):
        drops[i:i + 300] += np.exp(-np.arange(300) / 40) * RNG.uniform(0.2, 1.0) * RNG.choice([-1, 1])
    x = hiss / (np.abs(hiss).max() + 1e-9) * 0.55 + _onepole(drops, 2500.0) * 0.5
    fade = np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / (0.6 * SR))
    return x * fade


def thunder(dur: float = 2.8) -> np.ndarray:
    t = _t(dur)
    brown = np.cumsum(RNG.standard_normal(len(t)))
    brown -= _onepole(brown, 20.0)
    x = _onepole(brown, 260.0)
    x = x / (np.abs(x).max() + 1e-9)
    env = np.minimum(t / 0.06, 1) * np.exp(-t * 1.6) * (1 + 0.5 * np.sin(2 * np.pi * 3 * t) * np.exp(-t * 2))
    return x * env * 0.9


# --------------------------------------------------------------------------- effects track
def build_sfx(tl: dict, out_wav: Path) -> Path:
    total = float(tl["duration"])
    buf = np.zeros((int(total * SR) + SR, 2))

    def add(sig: np.ndarray | None, at: float, gain: float) -> None:
        if sig is None or at >= total:
            return
        s = sig if sig.ndim == 2 else np.stack([sig, sig], axis=1)
        i = max(int(at * SR), 0)
        n = min(len(s), len(buf) - i)
        buf[i:i + n] += s[:n] * gain

    chime, impact, shimmer = (_load(config.CHIME_FILE), _load(config.IMPACT_FILE), _load(config.SHIMMER_FILE))
    sw = whoosh()
    for a in tl["acts"][1:]:
        add(sw, a["start"] - 0.3, 0.55)
    story = [s for s in tl["scenes"] if s["id"] != "hook"]
    cut = whoosh(0.32)
    for s in story[1:]:                                        # a soft swish on each scene cut
        add(cut, s["start"] - 0.16, 0.2)
    card = tl["card"]
    add(pop(560), card["announce"]["start"] - 0.05, 0.25)
    add(chime, card["lines"][0]["start"] - 0.35, 0.55)
    add(pop(840), card["teaser"]["start"] - 0.1, 0.25)
    scenes = {s["id"]: s for s in tl["scenes"]}
    for c in tl["cues"]:
        k, t = c["type"], c["t"]
        if k == "bubble":
            add(pop(640 + 140 * c.get("stack", 0)), t - 0.02, 0.42)
        elif k == "sparkle":
            add(shimmer, t, 0.35)
        elif k == "lens":
            add(pluck(587), t, 0.35)
            add(pop(980), t + 0.12, 0.2)
        elif k == "question":
            add(pluck(392), t - 0.1, 0.35)
        elif k == "alarm":
            add(beeps(c.get("dur", 1.5)), t, 0.16)
        elif k == "lightning":
            add(thunder(), t + 0.12, 0.6)
        elif k == "battery":
            add(pop(900), t, 0.32)
        elif k == "confetti":                                    # party pop + sparkle
            add(pop(520), t - 0.02, 0.4)
            add(pop(780), t + 0.08, 0.3)
            add(shimmer, t + 0.1, 0.4)
        elif k == "rejects":                                     # a low buzz per ✗, then the stamp
            for i in range(3):
                add(pluck(147 + 10 * i), t + i * 0.35, 0.4)
            add(impact, t + 1.1, 0.4)
        elif k == "enter":
            add(whoosh(0.4), t - 0.1, 0.25)
        elif k == "hearts":
            for i, f in enumerate((1047, 1319, 1568)):
                add(ding(f), t + i * 0.12, 0.22)
        elif k == "checks":
            for i in range(4):                                   # one tick per row (rows every 0.32 s)
                add(ding(1175 + 110 * i), t + i * 0.32, 0.28)
            add(shimmer, t + 1.45, 0.3)                           # the "ரெடி!" badge
    if "storm" in scenes:
        s = scenes["storm"]
        add(rain(s["end"] - s["start"] + 0.6), s["start"] - 0.3, 0.30)
    for i, r in enumerate(tl["decode"]["rows"]):
        add(pluck([523, 587, 659, 784][i % 4]), r["t"] - 0.05, 0.34)
    add(impact, tl["decode"]["plaque"]["t"] - 0.1, 0.5)
    add(shimmer, tl["acts"][-1]["start"] + 0.2, 0.35)
    add(pop(700), tl["outro"]["question"]["start"] - 0.1, 0.3)

    buf = buf[:int(total * SR)]
    peak = np.abs(buf).max()
    if peak > 0.95:
        buf *= 0.95 / peak
    pcm = (np.clip(buf, -1, 1) * 32767).astype("<i2")
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    log.info("Sound effects: %d cues + %d swipes + rain/thunder → %s", len(tl["cues"]), len(tl["acts"]) - 1,
             out_wav.name)
    return out_wav


# --------------------------------------------------------------------------- final mix
def _bgm_curve(tl: dict) -> str:
    """Flute bed volume: 0.11, dips to 0.04 under the rain, 0.08 under the decode."""
    base, parts = 0.11, []
    storm = next((s for s in tl["scenes"] if s["id"] == "storm"), None)
    if storm:
        parts.append((storm["start"] - 0.3, storm["end"] + 0.2, 0.04))
    dec = next(a for a in tl["acts"] if a["id"] == "decode")
    parts.append((dec["start"], dec["end"], 0.08))
    expr = f"{base}"
    for a, b, v in reversed(parts):
        expr = f"if(between(t\\,{a:.3f}\\,{b:.3f})\\,{v}\\,{expr})"
    return expr


def _graph(voice: Path, sfx: Path, tl: dict) -> tuple[list, list]:
    from renderer import voice_filter

    total = float(tl["duration"])
    fmt = "aresample=48000,aformat=channel_layouts=stereo"
    inputs = ["-i", str(voice), "-i", str(sfx)]
    chains = [f"[0:a]{voice_filter(voice)},{fmt},apad=whole_dur={total:.3f}[voice]",
              f"[1:a]{fmt},apad=whole_dur={total:.3f}[sfx]"]
    mix = ["vmain", "sfx"]
    if config.BGM_FILE.exists():
        inputs += ["-stream_loop", "-1", "-i", str(config.BGM_FILE)]
        chains.append(f"[2:a]{fmt},atrim=0:{total:.3f},asetpts=PTS-STARTPTS,volume='{_bgm_curve(tl)}':eval=frame,"
                      f"afade=t=in:st=0:d=0.8,afade=t=out:st={max(total - 0.8, 0):.3f}:d=0.8[bgm]")
        chains.append("[voice]asplit=2[vmain][vsc]")
        chains.append("[bgm][vsc]sidechaincompress=threshold=0.03:ratio=4:attack=15:release=350[bgmd]")
        mix.append("bgmd")
    else:
        chains.append("[voice]anull[vmain]")
    chains.append("".join(f"[{m}]" for m in mix) + f"amix=inputs={len(mix)}:duration=first:normalize=0[pre]")
    return inputs, chains


def mix(voice: Path, sfx: Path, tl: dict, out_wav: Path) -> Path:
    total = float(tl["duration"])
    inputs, chains = _graph(voice, sfx, tl)
    proc = run_cmd([config.FFMPEG_BIN, "-hide_banner", "-nostats", *inputs, "-filter_complex",
                    ";".join(chains) + ";[pre]ebur128=framelog=quiet[aout]", "-map", "[aout]",
                    "-t", f"{total:.3f}", "-f", "null", "-"], "measure motion mix")
    measured = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", proc.stderr)[-1])
    gain = max(min(config.MIX_TARGET_LUFS - measured, 8.0), -8.0)
    run_cmd([config.FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", *inputs, "-filter_complex",
             ";".join(chains) + f";[pre]volume={gain:.2f}dB,alimiter=limit=0.87:level=false[aout]", "-map", "[aout]",
             "-t", f"{total:.3f}", "-c:a", "pcm_s16le", "-ar", "48000", str(out_wav)], "motion mix")
    log.info("Mix: %.1f LUFS → %+.1f dB to %.0f LUFS", measured, gain, config.MIX_TARGET_LUFS)
    return out_wav
