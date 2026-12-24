"""Lip-sync for the cartoon dialogue scene (free, offline).

Reads the FINISHED voice (temp/kural_<N>/voice.wav + timings.json), takes the dialogue line's
stretch of it, and turns its loudness into a mouth-open value per video frame (0..1, 30 fps).
Frame 0 = the moment the dialogue scene starts in the Short. Writes a small TypeScript file
the Anidoodle film imports, so the speaker's mouth moves with the words.

    python tools/lipsync.py --kural 2001 --out C:/Users/durai/anidoodle/engine/src/canvas-core/lipsync/silambu1_s4.ts --name S4_MOUTH

Then render the film again, re-cut scene 4 and rebuild the Short with --rerender
(no new voice requests: the voice is reused).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from array import array
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
FPS, RATE = 30, 16000


def envelope(wav: Path, start: float, end: float, ffmpeg: str = "ffmpeg") -> list[float]:
    """Loudness per frame of wav[start:end] → smoothed mouth values 0..1."""
    raw = subprocess.run([ffmpeg, "-v", "error", "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}",
                          "-i", str(wav), "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    pcm = array("h", raw[: len(raw) // 2 * 2])
    step = RATE // FPS
    rms = []
    for i in range(0, len(pcm), step):
        win = pcm[i:i + step]
        rms.append((sum(s * s for s in win) / max(1, len(win))) ** 0.5)
    if not rms:
        return []
    loud = sorted(rms)[int(0.95 * (len(rms) - 1))] or 1.0
    gate = 0.12 * loud  # below this the mouth is shut (breaths, room tone)
    out, prev = [], 0.0
    for r in rms:
        target = 0.0 if r < gate else min(1.0, (r - gate) / (loud - gate))
        prev = target if target > prev else prev + (target - prev) * 0.45  # opens fast, closes softer
        out.append(round(prev, 2))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--kural", type=int, required=True, help="Kural / episode number (temp/kural_<N>)")
    ap.add_argument("--part", default="dialogue_line", help="which spoken part (default dialogue_line)")
    ap.add_argument("--out", required=True, help="TypeScript file to write")
    ap.add_argument("--name", default="MOUTH", help="exported constant name")
    a = ap.parse_args(argv)

    work = ROOT / "temp" / f"kural_{a.kural}"
    timings = json.loads((work / "timings.json").read_text(encoding="utf-8"))
    seg = next((s for s in timings["segments"] if s["key"] == a.part), None)
    if not seg:
        print(f"lipsync: no '{a.part}' part in {work / 'timings.json'}", file=sys.stderr)
        return 1
    voice = work / timings.get("voice", "voice.wav")
    end = seg.get("speech_end", seg["end"])
    import config  # the scene cut lands CUT_LEAD (+ half the fade) before the line starts

    lead = config.CUT_LEAD + max(config.XFADE_SECONDS, 0) / 2
    values = [0.0] * round(lead * FPS) + envelope(voice, seg["start"], end, config.FFMPEG_BIN)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        f"// Lip-sync: mouth-open per frame (30 fps) for kural_{a.kural} '{a.part}', made by\n"
        f"// thirukkural_prod/tools/lipsync.py from the {timings.get('source', '?')} voice "
        f"({len(values) / FPS:.2f} s). Frame 0 = the scene's first frame.\n"
        f"export const {a.name}: number[] = {json.dumps(values)};\n", encoding="utf-8")
    talking = sum(v > 0.1 for v in values)
    print(f"lipsync: {out} — {len(values)} frames, mouth open in {talking} "
          f"({timings.get('source', '?')} voice)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
