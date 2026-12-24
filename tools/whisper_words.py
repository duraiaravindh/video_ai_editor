"""Word timestamps for a voice file with faster-whisper (MIT; model Systran/faster-whisper-*).
Runs in the tools environment (~/.video-skill, Python 3.12), called by src/align.py:

    python whisper_words.py <audio.wav> <out.json> [--lang ta] [--model small] [--prompt prompt.txt]

out.json: [{"w": word, "s": start, "e": end}, ...] in seconds. The prompt (the script's own text)
helps the recogniser spell the words the way the captions do.
"""
import argparse
import json
import subprocess

import numpy as np
from faster_whisper import WhisperModel


def load_audio(path: str, ffmpeg: str) -> np.ndarray:
    """16 kHz mono float32 via FFmpeg (avoids PyAV, whose version can clash with faster-whisper)."""
    raw = subprocess.run([ffmpeg, "-v", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("out")
    ap.add_argument("--lang", default="ta")
    ap.add_argument("--model", default="small")
    ap.add_argument("--prompt")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--guard", action="store_true",
                    help="also drop words heard over long silences (hallucination guard)")
    ap.add_argument("--no-prompt", action="store_true", help="listen without the script as a hint")
    a = ap.parse_args()
    prompt = open(a.prompt, encoding="utf-8").read()[-800:] if a.prompt and not a.no_prompt else None
    model = WhisperModel(a.model, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(load_audio(a.audio, a.ffmpeg), language=a.lang, word_timestamps=True, beam_size=2,
                                   condition_on_previous_text=False, initial_prompt=prompt,
                                   temperature=0.0,  # no random re-tries: same answer every run
                                   # skip the silent lead-in / chime: over silence the model
                                   # otherwise "reads out" its prompt (invented words)
                                   vad_filter=True, vad_parameters={"min_silence_duration_ms": 300,
                                                                    "speech_pad_ms": 150},
                                   hallucination_silence_threshold=0.5 if a.guard else None)
    words = [{"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3)}
             for seg in segments for w in (seg.words or []) if w.word.strip()]
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(words, fh, ensure_ascii=False)


if __name__ == "__main__":
    main()
