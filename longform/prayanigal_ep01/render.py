"""Render the Prayanigal long-form motion comic in its own 16:9 workspace."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import logging
import math
import re
import subprocess
import wave
from collections import defaultdict, deque
from pathlib import Path

import edge_tts

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[1]
SOURCE = ROOT / "source_script.md"
OUTPUT = ROOT / "rendered"
AUDIO = ROOT / "audio"
TEMPLATE = ROOT / "template.html"
FPS = 24
WIDTH, HEIGHT = 1920, 1080
SAMPLE_RATE = 48000
INTRO_SECONDS = 2.5
OUTRO_SECONDS = 3.0
LINE_GAP_SECONDS = 0.35
SILENCE_SUBTITLES = {
    (2, "Narrator", 0): "Paranjothi hid a smile as he picked up his spear.",
}
SECTION_HEADINGS = (
    "Tamil Narrator Voice-Over",
    "Tamil Character Dialogues",
    "English Subtitles",
    "Camera Movements & Animation Instructions",
    "Background Music & Sound Effects",
)
log = logging.getLogger("longform")


def _run(command: list[str], purpose: str) -> subprocess.CompletedProcess:
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()[-2000:]
        raise RuntimeError(f"{purpose} failed (exit {result.returncode}): {detail}")
    return result


def _section_lines(block: str, heading: str) -> list[str]:
    lines = block.splitlines()
    marker = f"- **{heading}:**"
    try:
        start = lines.index(marker) + 1
    except ValueError:
        return []
    end = len(lines)
    markers = {f"- **{name}:**" for name in SECTION_HEADINGS if name != heading}
    for index in range(start, len(lines)):
        if lines[index].strip() in markers:
            end = index
            break
    return lines[start:end]


def _speaker_key(name: str) -> str:
    normalized = name.strip().lower()
    if normalized == "narrator":
        return "Narrator"
    return normalized[:1].upper() + normalized[1:]


def parse_script(text: str) -> tuple[str, list[dict]]:
    title_match = re.search(r"(?m)^### Episode \d+:\s*(.+)$", text)
    title = title_match.group(1).strip() if title_match else "Long-form literature episode"
    scene_headers = list(re.finditer(r"(?m)^### Scene\s+(\d+):\s*(.+)$", text))
    if not scene_headers:
        raise ValueError("The script must contain one or more '### Scene N:' sections.")

    segments: list[dict] = []
    for scene_index, header in enumerate(scene_headers):
        end = scene_headers[scene_index + 1].start() if scene_index + 1 < len(scene_headers) else len(text)
        block = text[header.end():end]
        scene_num = int(header.group(1))
        heading = header.group(2).strip()

        narrator_lines = []
        for line in _section_lines(block, "Tamil Narrator Voice-Over"):
            match = re.match(r"^\s*-\s*\*\(Creative Adaptation\)\*\s*(.*?)\s*$", line)
            if match and match.group(1).strip():
                narrator_lines.append(match.group(1).strip())

        dialogue_lines = []
        for line in _section_lines(block, "Tamil Character Dialogues"):
            match = re.match(r'^\s*-\s*\*\*([A-Z][A-Z ]*)\s+\[Original\]:\*\*\s*"(.*)"\s*$', line)
            if match:
                dialogue_lines.append((_speaker_key(match.group(1)), match.group(2).strip()))

        english_by_speaker: dict[str, deque[str]] = defaultdict(deque)
        for line in _section_lines(block, "English Subtitles"):
            match = re.match(r"^\s*-\s*\*([^*]+):\*\s*(.*?)\s*$", line)
            if match and match.group(2).strip():
                english_by_speaker[_speaker_key(match.group(1))].append(match.group(2).strip())

        ordered = [("Narrator", line) for line in narrator_lines] + dialogue_lines
        shot_by_scene = 0
        for speaker, tamil in ordered:
            speaker_index = sum(1 for item in segments if item["scene"] == scene_num and item["speaker"] == speaker)
            english = english_by_speaker[speaker].popleft() if english_by_speaker[speaker] else ""
            english = english or SILENCE_SUBTITLES.get((scene_num, speaker, speaker_index), "")
            segments.append({
                "scene": scene_num,
                "scene_title": heading,
                "shot": shot_by_scene,
                "speaker": speaker,
                "tamil": tamil,
                "english": english,
            })
            shot_by_scene += 1

    if not segments:
        raise ValueError("No Tamil narration or dialogue was found in the script.")
    return title, segments


def preflight() -> tuple[str, list[dict]]:
    if not SOURCE.is_file():
        raise FileNotFoundError(f"Missing episode script: {SOURCE}")
    title, segments = parse_script(SOURCE.read_text(encoding="utf-8"))
    scenes = sorted({item["scene"] for item in segments})
    missing = [item for item in segments if not item["english"]]
    log.info("Episode: %s", title)
    log.info("Scenes: %d | spoken lines: %d | lines with English subtitles: %d",
             len(scenes), len(segments), len(segments) - len(missing))
    for item in missing:
        log.warning("No English subtitle for scene %d %s line: %s",
                    item["scene"], item["speaker"], item["tamil"][:70])
    return title, segments


def _voice_settings(speaker: str) -> tuple[str, str]:
    if speaker == "Naganandi":
        return "-5%", "-7Hz"
    if speaker == "Paranjothi":
        return "+4%", "+4Hz"
    return "-2%", "+0Hz"


async def _synthesize_line(text: str, speaker: str, destination: Path) -> None:
    rate, pitch = _voice_settings(speaker)
    communicator = edge_tts.Communicate(
        text=text,
        voice="ta-IN-ValluvarNeural",
        rate=rate,
        pitch=pitch,
        boundary="SentenceBoundary",
    )
    temporary = destination.with_suffix(".part")
    with temporary.open("wb") as audio_file:
        async for chunk in communicator.stream():
            if chunk.get("type") == "audio":
                audio_file.write(chunk["data"])
    if not temporary.is_file() or temporary.stat().st_size < 1000:
        temporary.unlink(missing_ok=True)
        raise RuntimeError(f"Tamil TTS returned no audio for {speaker}: {text[:80]}")
    temporary.replace(destination)


def _cache_path(segment: dict, index: int) -> Path:
    signature = hashlib.sha256(
        f"{segment['speaker']}\0{segment['tamil']}".encode("utf-8")
    ).hexdigest()[:12]
    return AUDIO / "segments" / f"{index:03d}_{signature}.mp3"


def _decode_audio(mp3_path: Path, wav_path: Path) -> int:
    _run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(mp3_path),
        "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le", str(wav_path),
    ], f"Decode {mp3_path.name}")
    with wave.open(str(wav_path), "rb") as audio:
        if audio.getnchannels() != 1 or audio.getframerate() != SAMPLE_RATE or audio.getsampwidth() != 2:
            raise RuntimeError(f"Unexpected audio format in {wav_path}")
        return audio.getnframes()


async def _create_audio(segments: list[dict]) -> tuple[Path, float]:
    segment_dir = AUDIO / "segments"
    segment_dir.mkdir(parents=True, exist_ok=True)
    prepared = []
    for index, segment in enumerate(segments, start=1):
        mp3_path = _cache_path(segment, index)
        if not mp3_path.exists():
            log.info("Creating Tamil voice %d/%d (%s)", index, len(segments), segment["speaker"])
            await _synthesize_line(segment["tamil"], segment["speaker"], mp3_path)
            await asyncio.sleep(0.25)
        wav_path = mp3_path.with_suffix(".wav")
        frames = _decode_audio(mp3_path, wav_path)
        prepared.append((segment, wav_path, frames))

    voice_path = AUDIO / "narration.wav"
    intro_frames = round(INTRO_SECONDS * SAMPLE_RATE)
    outro_frames = round(OUTRO_SECONDS * SAMPLE_RATE)
    gap_frames = round(LINE_GAP_SECONDS * SAMPLE_RATE)
    cursor_frames = intro_frames

    with wave.open(str(voice_path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(SAMPLE_RATE)
        output.writeframes(b"\0\0" * intro_frames)
        for index, (segment, wav_path, frames) in enumerate(prepared):
            segment["start"] = round(cursor_frames / SAMPLE_RATE, 3)
            segment["end"] = round((cursor_frames + frames) / SAMPLE_RATE, 3)
            with wave.open(str(wav_path), "rb") as source:
                output.writeframes(source.readframes(source.getnframes()))
            cursor_frames += frames
            if index != len(prepared) - 1:
                output.writeframes(b"\0\0" * gap_frames)
                cursor_frames += gap_frames
        output.writeframes(b"\0\0" * outro_frames)
    return voice_path, (cursor_frames + outro_frames) / SAMPLE_RATE


def _srt_time(seconds: float) -> str:
    milliseconds = round(seconds * 1000)
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    whole_seconds, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{milliseconds:03}"


def _write_subtitles(segments: list[dict], destination: Path) -> None:
    blocks = []
    number = 1
    for segment in segments:
        if not segment["english"]:
            continue
        blocks.append(
            f"{number}\n{_srt_time(segment['start'])} --> {_srt_time(segment['end'])}\n"
            f"{segment['english']}\n"
        )
        number += 1
    destination.write_text("\n".join(blocks), encoding="utf-8")


def _timeline(segments: list[dict], duration: float) -> dict:
    return {
        "duration": duration,
        "cues": [{
            "start": item["start"],
            "end": item["end"],
            "scene": item["scene"],
            "shot": item["shot"],
            "english": item["english"],
        } for item in segments],
    }


def _new_page():
    from playwright.sync_api import Error as PlaywrightError, sync_playwright

    playwright = sync_playwright().start()
    try:
        browser = playwright.chromium.launch(headless=True)
    except PlaywrightError:
        candidates = []
        candidates.extend((Path.home() / ".agent-browser" / "browsers").glob("chrome-*/chrome.exe"))
        appdata = Path.home() / "AppData" / "Local"
        candidates.extend(appdata.glob("ms-playwright/chromium-*/chrome-win*/chrome.exe"))
        candidates.extend(appdata.glob("ms-playwright/chromium_headless_shell-*/chrome-headless-shell-win64/chrome-headless-shell.exe"))
        browser = None
        for executable in sorted(candidates, key=lambda item: item.stat().st_mtime, reverse=True):
            try:
                browser = playwright.chromium.launch(headless=True, executable_path=str(executable))
                break
            except PlaywrightError:
                continue
        if browser is None:
            try:
                browser = playwright.chromium.launch(headless=True, channel="chrome")
            except PlaywrightError as fallback_error:
                playwright.stop()
                raise RuntimeError(
                    "No usable Chromium was found. Install Playwright Chromium or Google Chrome."
                ) from fallback_error
    page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(TEMPLATE.as_uri(), wait_until="load")
    page.wait_for_function("document.fonts.status === 'loaded'", timeout=30000)
    page.wait_for_function("typeof window.renderAt === 'function'", timeout=30000)
    return playwright, browser, page, errors


def render_preview() -> Path:
    _, segments = parse_script(SOURCE.read_text(encoding="utf-8"))
    scenes = sorted({item["scene"] for item in segments})
    if not scenes:
        raise ValueError("No scenes found for preview.")
    timeline = {
        "duration": float(len(scenes) + 2),
        "cues": [],
    }
    for index, scene in enumerate(scenes):
        first = next(item for item in segments if item["scene"] == scene)
        timeline["cues"].append({
            "start": float(index + 1), "end": float(index + 2),
            "scene": scene, "shot": first["shot"], "english": first["english"],
        })
    OUTPUT.mkdir(parents=True, exist_ok=True)
    frames_dir = OUTPUT / "preview_frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    playwright, browser, page, errors = _new_page()
    try:
        page.evaluate("data => window.init(data)", timeline)
        for index, cue in enumerate(timeline["cues"]):
            page.evaluate("time => window.renderAt(time)", cue["start"] + 0.5)
            page.screenshot(path=str(frames_dir / f"scene_{cue['scene']:02d}.jpg"),
                            type="jpeg", quality=92)
        if errors:
            raise RuntimeError("Browser render error: " + " | ".join(errors[:3]))
    finally:
        browser.close()
        playwright.stop()

    from PIL import Image, ImageDraw

    tiles = []
    for cue in timeline["cues"]:
        image = Image.open(frames_dir / f"scene_{cue['scene']:02d}.jpg").convert("RGB")
        image.thumbnail((640, 360))
        tile = Image.new("RGB", (640, 390), "#24140E")
        tile.paste(image, ((640 - image.width) // 2, 0))
        draw = ImageDraw.Draw(tile)
        draw.text((20, 365), f"Scene {cue['scene']}", fill="#FFF4E0")
        tiles.append(tile)
    columns = 2
    rows = math.ceil(len(tiles) / columns)
    sheet = Image.new("RGB", (columns * 640, rows * 390), "#24140E")
    for index, tile in enumerate(tiles):
        sheet.paste(tile, ((index % columns) * 640, (index // columns) * 390))
    destination = OUTPUT / "visual_preview.jpg"
    sheet.save(destination, quality=92)
    log.info("Visual preview saved: %s", destination)
    return destination


def _render_video(timeline: dict, destination: Path) -> None:
    from playwright.sync_api import Error as PlaywrightError

    total_frames = math.ceil(timeline["duration"] * FPS)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination
    command = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(FPS), "-i", "pipe:0",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(temporary),
    ]
    ffmpeg = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    playwright = browser = page = None
    succeeded = False
    try:
        playwright, browser, page, errors = _new_page()
        page.evaluate("data => window.init(data)", timeline)
        for frame_num in range(total_frames):
            at = frame_num / FPS
            page.evaluate("time => window.renderAt(time)", at)
            frame = page.screenshot(type="jpeg", quality=88)
            try:
                ffmpeg.stdin.write(frame)
            except (BrokenPipeError, OSError) as exc:
                raise RuntimeError("FFmpeg stopped while receiving rendered frames.") from exc
            if frame_num and frame_num % (FPS * 30) == 0:
                log.info("Rendered %.1f / %.1f seconds", at, timeline["duration"])
            if errors:
                raise RuntimeError("Browser render error: " + " | ".join(errors[:3]))
        if ffmpeg.stdin:
            ffmpeg.stdin.close()
        result = ffmpeg.wait()
        error_output = ffmpeg.stderr.read().decode("utf-8", errors="replace") if ffmpeg.stderr else ""
        if result:
            raise RuntimeError(f"FFmpeg video render failed (exit {result}): {error_output[-2000:]}")
        succeeded = True
    except PlaywrightError as exc:
        raise RuntimeError(f"Chromium render failed: {exc}") from exc
    finally:
        if browser:
            browser.close()
        if playwright:
            playwright.stop()
        if ffmpeg.stdin and not ffmpeg.stdin.closed:
            ffmpeg.stdin.close()
        if not succeeded and ffmpeg.poll() is None:
            ffmpeg.terminate()
            ffmpeg.wait()
    if not temporary.is_file() or temporary.stat().st_size < 100_000:
        raise RuntimeError(f"FFmpeg did not create a valid video stream: {temporary}")


def _mux_audio(video_only: Path, voice: Path, final: Path, duration: float) -> None:
    music = PROJECT / "assets" / "bgm" / "flute_soft.mp3"
    if not music.is_file():
        raise FileNotFoundError(f"Missing background music: {music}")
    fade_start = max(0, duration - 5)
    command = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video_only), "-i", str(voice), "-stream_loop", "-1", "-i", str(music),
        "-filter_complex",
        f"[1:a]highpass=f=80,loudnorm=I=-16:TP=-1.5:LRA=11[voice];"
        f"[2:a]volume=0.08,afade=t=in:st=0:d=2,afade=t=out:st={fade_start:.3f}:d=5[music];"
        "[voice][music]amix=inputs=2:duration=first:dropout_transition=2,alimiter=limit=0.90[a]",
        "-map", "0:v:0", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-t", f"{duration:.3f}", "-movflags", "+faststart", str(final),
    ]
    _run(command, "Mux narration and background music")


def _verify_video(path: Path) -> dict:
    result = _run([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,width,height,codec_name:format=duration",
        "-of", "json", str(path),
    ], "Probe final video")
    metadata = json.loads(result.stdout)
    video = next((stream for stream in metadata["streams"] if stream.get("codec_type") == "video"), None)
    audio = next((stream for stream in metadata["streams"] if stream.get("codec_type") == "audio"), None)
    duration = float(metadata["format"]["duration"])
    if not video or (video.get("width"), video.get("height")) != (WIDTH, HEIGHT):
        raise RuntimeError("Final video is not 1920x1080.")
    if not audio:
        raise RuntimeError("Final video has no audio stream.")
    if duration < 60:
        raise RuntimeError(f"Final video is unexpectedly short ({duration:.1f} seconds).")
    _run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "null", "-"], "Decode final video")
    return {"width": WIDTH, "height": HEIGHT, "duration_seconds": round(duration, 2),
            "video_codec": video.get("codec_name"), "audio_codec": audio.get("codec_name")}


def render() -> Path:
    title, segments = preflight()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    AUDIO.mkdir(parents=True, exist_ok=True)
    voice, duration = asyncio.run(_create_audio(segments))
    timeline = _timeline(segments, duration)
    subtitles = OUTPUT / "prayanigal_ep01_en.srt"
    _write_subtitles(segments, subtitles)
    manifest = {
        "title": title,
        "source_script": str(SOURCE.relative_to(PROJECT)),
        "style": "Kadhai Paalam 2D flat vector",
        "format": {"width": WIDTH, "height": HEIGHT, "fps": FPS},
        "duration_seconds": duration,
        "subtitles": str(subtitles.relative_to(PROJECT)),
        "segments": segments,
    }
    (OUTPUT / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUTPUT / "receipt.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    video_only = OUTPUT / "prayanigal_ep01.video_only.mp4"
    final = OUTPUT / "prayanigal_ep01.mp4"
    _render_video(timeline, video_only)
    _mux_audio(video_only, voice, final, duration)
    report = _verify_video(final)
    (OUTPUT / "qc.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    video_only.unlink(missing_ok=True)
    log.info("Long-form video ready: %s (%s s, %dx%d)", final, report["duration_seconds"], WIDTH, HEIGHT)
    return final


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a separate 16:9 Prayanigal motion-comic episode.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preflight", action="store_true", help="parse the source and report narration/subtitle coverage")
    mode.add_argument("--preview", action="store_true", help="render a five-scene visual contact sheet (no TTS)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s | %(message)s")
    if args.preflight:
        preflight()
    elif args.preview:
        preflight()
        render_preview()
    else:
        render()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
