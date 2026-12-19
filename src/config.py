"""Central configuration: paths, constants, STYLE_LOCK, retry and rate-limit settings.

Everything tunable can be overridden from `.env` without touching code.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
ENV_HINT = ("" if (ROOT / ".env").exists() else
            " (no .env file found — the program reads .env only, never .env.example. "
            "Run: copy .env.example .env)")


def _env_str(name: str, default: str) -> str:
    value = os.getenv(name, "").strip()
    return value if value else default


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, "").strip() or default)
    except ValueError:
        return default


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name, "").strip().lower()
    if not value:
        return default
    return value in {"1", "true", "yes", "on"}


# --------------------------------------------------------------------------- paths
CLIENT_SECRETS_FILE = ROOT / "client_secrets.json"
TOKEN_FILE = ROOT / "token.json"
DATASET_FILE = ROOT / "thirukkural.json"

STATE_DIR = ROOT / "state"
PROGRESS_FILE = STATE_DIR / "progress.json"
LOCK_FILE = STATE_DIR / "run.lock"
LOG_FILE = STATE_DIR / "pipeline.log"

ASSETS_DIR = ROOT / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
FONT_FILE = FONTS_DIR / "NotoSansTamil-Bold.ttf"
BGM_FILE = ASSETS_DIR / "bgm" / "flute_soft.mp3"
CHIME_FILE = ASSETS_DIR / "sfx" / "kural_chime.mp3"  # optional, plays as the Kural starts
WHOOSH_FILE = ASSETS_DIR / "sfx" / "whoosh_soft.mp3"  # optional, soft whoosh on story-part cuts
FLOW_OVERRIDE_DIR = ASSETS_DIR / "flow_override"  # kural_<N>/*.mp4 — highest priority
BROLL_DIR = ASSETS_DIR / "broll_library"  # <mood>/*.mp4|jpg — opt-in fallback only
VOICE_OVERRIDE_DIR = ASSETS_DIR / "voice_override"  # kural_<N>.wav|mp3 — your own voice
THEME_BIBLE_FILE = ASSETS_DIR / "themes" / "theme_bible.json"
CHARACTER_BIBLE_FILE = ASSETS_DIR / "characters" / "character_bible.json"
BGM_DIR = ASSETS_DIR / "bgm"  # <theme audio_mood>.mp3 if present, else flute_soft.mp3

TEMP_DIR = ROOT / "temp"
OUTPUT_DIR = ROOT / "output"


def kural_temp_dir(num: int) -> Path:
    """Per-Kural working folder, so interrupted runs can resume without collisions."""
    return TEMP_DIR / f"kural_{num}"


def output_video_path(num: int) -> Path:
    return OUTPUT_DIR / f"kural_{num}.mp4"


def flow_override_dir(num: int) -> Path:
    return FLOW_OVERRIDE_DIR / f"kural_{num}"


# --------------------------------------------------------------------------- tools
FFMPEG_BIN = _env_str("FFMPEG_BIN", "ffmpeg")
FFPROBE_BIN = _env_str("FFPROBE_BIN", "ffprobe")

# --------------------------------------------------------------------------- Gemini
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = _env_str("GEMINI_MODEL", "gemini-3.8-flash")
GEMINI_FALLBACK_MODEL = _env_str("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
GEMINI_TEMPERATURE = _env_float("GEMINI_TEMPERATURE", 0.7)

# --------------------------------------------------------------------------- images
POLLINATIONS_API_KEY = os.getenv("POLLINATIONS_API_KEY", "").strip()
POLLINATIONS_URL_TEMPLATE = _env_str(
    "POLLINATIONS_URL_TEMPLATE",
    "https://image.pollinations.ai/prompt/{prompt}"
    "?width={width}&height={height}&seed={seed}&model={model}&nologo=true",
)
POLLINATIONS_MODEL = _env_str("POLLINATIONS_MODEL", "flux")
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY", "").strip()
# Seconds between remote image calls. Pollinations' keyless tier allows 1 image / 45 s.
IMAGE_REQUEST_SPACING = _env_float("IMAGE_REQUEST_SPACING", 5.0 if POLLINATIONS_API_KEY else 46.0)
MIN_IMAGE_BYTES = 15_000  # smaller responses are usually error placeholders
HTTP_TIMEOUT = 120
GENERATED_IMAGE_COUNT = 4  # only used when the B-roll library has nothing usable
# Pollinations is OFF unless you opt in (USE_POLLINATIONS_FALLBACK=true in .env).
USE_POLLINATIONS_FALLBACK = _env_bool("USE_POLLINATIONS_FALLBACK", False)

# Modern, people-free scenes only: AI people, silhouettes and writing come out broken.
STYLE_LOCK = (
    "clean modern minimalist scene, contemporary Tamil Nadu everyday setting, soft natural "
    "light, calm muted colours, uncluttered composition, empty scene, no people, no human "
    "figures, no silhouettes, no hands, no text, no letters, no logos, no signboards, no "
    "screens with writing, no watermark, 9:16 vertical framing"
)

# --------------------------------------------------------------------------- Google Flow
FLOW_ENABLED = _env_bool("FLOW_ENABLED", False)
def _clean_url(raw: str) -> str:
    """Accept a plain link; also rescue quoted or markdown-pasted ones ([text](https://...))."""
    import re as _re
    raw = raw.strip().strip('"').strip("'").strip()
    md = _re.fullmatch(r"\[[^\]]*\]\((https://[^)\s]+)\)(\S*)", raw)  # [text](url)rest
    if md:
        raw = md.group(1) + md.group(2)
    found = _re.findall(r"https://[^\s()\[\]<>\"']+", raw)
    return max(found, key=len).rstrip("/") if found else raw


FLOW_PROJECT_URL = _clean_url(os.getenv("FLOW_PROJECT_URL", ""))
FLOW_HOME_URL = "https://flow.google.com"
# ₹0 setup: a free Google account (no Flow subscription). FLOW_TIER=paid lifts the free caps.
FLOW_TIER = _env_str("FLOW_TIER", "free").lower()
if FLOW_TIER not in ("free", "paid"):
    FLOW_TIER = "free"
FREE_TIER = FLOW_TIER == "free"
# Flow video models this pipeline may pick (retired models are not offered).
#   veo_3_1_lite    10 credits per 720p clip; with @Character references it renders 8 s only
#   omni_flash_720   3 credits per second, max 10 s on Free
#   omni_flash_360   1 credit per second, max 10 s on Free
FLOW_MODELS = {
    "veo_3_1_lite": {"credits_per_clip": 10, "max_seconds": 8, "fixed_seconds_with_refs": 8},
    "omni_flash_720": {"credits_per_second": 3, "max_seconds": 10},
    "omni_flash_360": {"credits_per_second": 1, "max_seconds": 10},
}
FLOW_MODEL = _env_str("FLOW_MODEL", "veo_3_1_lite").lower()
_model_spec = FLOW_MODELS.get(FLOW_MODEL, {})
FLOW_CLIP_DURATION = int(_env_float("FLOW_CLIP_DURATION", 8))
if _model_spec.get("fixed_seconds_with_refs"):
    # Veo 3.1 Lite: character references (every story scene has them) work at 8 s only.
    FLOW_CLIP_DURATION = _model_spec["fixed_seconds_with_refs"]
elif _model_spec:
    FLOW_CLIP_DURATION = max(2, min(FLOW_CLIP_DURATION, _model_spec["max_seconds"]))


def flow_clip_credits(model: str | None = None, seconds: int | None = None) -> int:
    """Credits one Generate click costs with this model and clip length."""
    spec = FLOW_MODELS.get(model or FLOW_MODEL, {})
    if "credits_per_clip" in spec:
        return spec["credits_per_clip"]
    return spec.get("credits_per_second", 0) * (seconds or FLOW_CLIP_DURATION)


# Free tier hybrid: scenes 1 (Kural opener) and 5 (closing) cost 0 video credits — the
# opener still (+ slow push-in) and a frame from scene 4 (+ gentle pull-back). Only the
# 3 story scenes (hook, story beat, dialogue) are made in Flow: 3 x 10 = 30 credits a Short.
FLOW_HYBRID = _env_bool("FLOW_HYBRID", FREE_TIER)
FLOW_STILL_PARTS = ("kural", "punchline")  # scenes that become 0-credit stills in hybrid mode
OPENER_DIR = ASSETS_DIR / "opener"  # the Thiruvalluvar sunburst opener image lives here
FLOW_CLIPS_PER_KURAL = 3 if FLOW_HYBRID else 5
_clip_cap = 5 if FREE_TIER else 1000  # free: at most 5 Generate clicks in one run, ever
MAX_FLOW_CLIPS_PER_RUN = min(int(_env_float("MAX_FLOW_CLIPS_PER_RUN", FLOW_CLIPS_PER_KURAL)), _clip_cap)
MAX_FLOW_CLIPS_PER_BATCH = min(int(_env_float("MAX_FLOW_CLIPS_PER_BATCH", 3 if FREE_TIER else 25)),
                               _clip_cap)
# Video upscaling is not available on Free: FFmpeg scales the native 720p clip to 1080x1920.
FLOW_UPSCALE_1080P = _env_bool("FLOW_UPSCALE_1080P", False) and not FREE_TIER
# Free video generation may pause at peak hours (images keep working): 19:30-22:30 IST.
FLOW_PEAK_START_IST = _env_str("FLOW_PEAK_START_IST", "19:30")
FLOW_PEAK_END_IST = _env_str("FLOW_PEAK_END_IST", "22:30")
FLOW_PEAK_GUARD = _env_bool("FLOW_PEAK_GUARD", FREE_TIER)
# Never send a scene whose @Character chip failed to link (plain-text names drift off-model).
FLOW_REQUIRE_CHIPS = _env_bool("FLOW_REQUIRE_CHIPS", True)
FLOW_RENDER_TIMEOUT = _env_float("FLOW_RENDER_TIMEOUT", 240)  # seconds per clip
FLOW_SLOW_MO_MS = int(_env_float("FLOW_SLOW_MO_MS", 300))
FLOW_HEADLESS = _env_bool("FLOW_HEADLESS", False)  # keep False: you should see what it does
FLOW_PROFILE_DIR = ROOT / "state" / "chrome_profile"  # separate from your everyday Chrome
FLOW_DEBUG_DIR = ROOT / "state" / "flow_debug"
FLOW_SCENE_COUNT = 5
FLOW_MIN_CLIP_BYTES = 100_000
FLOW_CORNER_BADGE = _env_bool("FLOW_CORNER_BADGE", False)
FLOW_CORNER_BADGE_TEXT = _env_str("FLOW_CORNER_BADGE_TEXT", "AI visuals: Google Flow")

# One cohesive look appended to every Flow prompt.
FLOW_STYLE_LOCK = (
    "warm cinematic stylized South Indian storytelling animation, soft painterly 3D illustration "
    "look, natural golden-hour or warm evening lighting, gentle depth of field, clean framing "
    "with the action centred, consistent character appearance, no text, no subtitles, no "
    "captions, no logos, no watermarks, 9:16 vertical"
)
# Added to every Flow prompt that has people in it: the narration is a voice-over, so
# characters must not mouth words (open-mouth "talking" looks wrong without lip-sync).
FLOW_SILENT_ACTING = _env_str(
    "FLOW_SILENT_ACTING",
    "mouth closed, silent expressive acting, subtle natural reactions, no talking, no lip movement")
# Optional gentle framing zoom on every Flow clip (1.0 = off). Capped at 1.06: Flow's small
# AI mark sits about 120 px in from the bottom-right corner, so it always stays in frame.
FLOW_CROP_ZOOM = min(max(_env_float("FLOW_CROP_ZOOM", 1.0), 1.0), 1.06)
FLOW_CROP_ANCHOR = _env_str("FLOW_CROP_ANCHOR", "top-left").lower()  # top-left | centre
# Character looks in Flow prompts: once an @Character chip is linked, re-describing hair/clothes
# can fight the saved character. fallback = add the visual_anchor only if the chip didn't link;
# always = always add it; never = never.
FLOW_PROMPT_ANCHORS = _env_str("FLOW_PROMPT_ANCHORS", "fallback").lower()
if FLOW_PROMPT_ANCHORS not in ("fallback", "always", "never"):
    FLOW_PROMPT_ANCHORS = "fallback"
# Click the Flow agent's "confirm before generating" button automatically (once per scene).
# false = you click it yourself in the Chrome window; the bot waits for the clip.
FLOW_AUTO_APPROVE = _env_bool("FLOW_AUTO_APPROVE", True)
# Create missing @characters in the Flow project automatically (one-time, cheapest image model)
FLOW_AUTO_CREATE_CHARACTERS = _env_bool("FLOW_AUTO_CREATE_CHARACTERS", True)
FLOW_CHARACTER_MODEL = _env_str("FLOW_CHARACTER_MODEL", "Nano Banana 2 Lite")
MAX_FLOW_CHARACTERS_PER_RUN = int(_env_float("MAX_FLOW_CHARACTERS_PER_RUN", 4))
FLOW_MAX_SLOWDOWN = 1.2  # a short clip may be slowed by up to 1.2x, then its last frame held

# B-roll moods: one folder per tag under assets/broll_library/. Gemini may only use these.
MOOD_TAGS = ["morning", "work_study", "city_life", "calm"]
BROLL_RECENT_WINDOW = 60  # remember this many recent picks across videos to avoid repeats

# --------------------------------------------------------------------------- TTS
# Voice priority (all ₹0): your recording (assets/voice_override) → TTS_PROVIDER →
# the next free provider down the list. gemini → azure (only if a key is set) → edge.
TTS_PROVIDER = _env_str("TTS_PROVIDER", "gemini").lower()  # gemini | azure | edge
# Gemini TTS (free tier of the Gemini API, same GEMINI_API_KEY). Two prebuilt voices: one for
# the narrator, one for the character who says the dialogue line. Speaker and delivery go in
# speech_metadata, never in the spoken text.
GEMINI_TTS_MODEL = _env_str("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
GEMINI_TTS_API_VERSION = _env_str("GEMINI_TTS_API_VERSION", "v1beta")  # v1 lacks the speech features
GEMINI_TTS_NARRATOR_VOICE = _env_str("GEMINI_TTS_NARRATOR_VOICE", "Sulafat")  # warm
GEMINI_TTS_THATHA_VOICE = _env_str("GEMINI_TTS_THATHA_VOICE", "Algenib")  # older, gravelly, calm
GEMINI_TTS_LANGUAGE = _env_str("GEMINI_TTS_LANGUAGE", "")  # e.g. ta-IN; empty = let the model detect
GEMINI_TTS_NARRATOR_STYLE = _env_str("GEMINI_TTS_NARRATOR_STYLE",
                                     "warm, conversational Tamil storyteller, natural spoken Tamil")
GEMINI_TTS_SPACING = _env_float("GEMINI_TTS_SPACING", 21.0)  # free tier: 3 requests a minute
# Azure AI Speech, free F0 tier (0.5M characters a month). Optional.
AZURE_SPEECH_KEY = os.getenv("AZURE_SPEECH_KEY", "").strip()
AZURE_SPEECH_REGION = _env_str("AZURE_SPEECH_REGION", "")
AZURE_TTS_VOICE = _env_str("AZURE_TTS_VOICE", "ta-IN-ValluvarNeural")
PRONUNCIATION_FIXES_FILE = ASSETS_DIR / "pronunciation_fixes.json"
TTS_VOICE = _env_str("TTS_VOICE", "ta-IN-ValluvarNeural")  # edge-tts (offline dev fallback)
TTS_RATE = _env_str("TTS_RATE", "+5%")  # slightly brisk
TTS_KURAL_RATE = _env_str("TTS_KURAL_RATE", "-5%")  # the Kural itself a touch slower, clearly
TTS_FAST_RATE = _env_str("TTS_FAST_RATE", "+12%")  # used automatically if the voice runs long
TTS_SEGMENT_GAP = 0.35  # seconds of silence after each spoken segment
TTS_SAMPLE_RATE = 24000
VOICE_LEAD_IN = 0.3  # silence before the first word (lets the 0.0 s chime ring)

# Your own recording (assets/voice_override): clean-up chain and pause detection.
VOICE_CLEANUP_FILTER = _env_str(
    "VOICE_CLEANUP_FILTER",
    "highpass=f=80,afftdn=nf=-25,"
    "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.15,areverse,"
    "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.3,areverse,"
    "loudnorm=I=-16:TP=-1.5:LRA=11",
)
VOICE_SILENCE_DB = _env_float("VOICE_SILENCE_DB", -35.0)  # quieter than this = pause
VOICE_SILENCE_MIN = _env_float("VOICE_SILENCE_MIN", 0.30)  # shortest pause (s) that counts

# --------------------------------------------------------------------------- video
VIDEO_W, VIDEO_H, VIDEO_FPS = 1080, 1920, 30
SHOT_TARGET_SECONDS = 4.6  # aim for ~3.5-5 s shots
MIN_SHOTS, MAX_SHOTS = 6, 8
# 0 = crisp hard cuts (default); e.g. 0.08 = a tiny fade. Long cross-dissolves look muddy.
XFADE_SECONDS = min(max(_env_float("TRANSITION_SECONDS", 0.0), 0.0), 0.3)
CUT_LEAD = 0.10  # cut to the next scene this much before its line starts
KURAL_ZOOM_END = 1.07  # the Kural opening shot slowly pushes in 1.0 → 1.07 (never a frozen frame)
PUNCHIN_MIN_HOLD = 3.5  # a story shot on screen longer than this is split: wide → tight punch-in
PUNCHIN_ZOOM = 1.12  # tight framing for the second half
PUNCHIN_FACE_Y = 0.30  # crop position (0 = top, 1 = bottom): toward the eyes in the upper centre
PUNCHIN_MIN_PART = 1.6  # each half of a split shot is at least this long (s)
WHOOSH_VOLUME = _env_float("WHOOSH_VOLUME", 0.35)
KENBURNS_BASE_ZOOM = 1.05  # always crop edges slightly (hides corner logos/artefacts)
KENBURNS_ZOOM = 0.10  # extra 10% zoom over one scene
KENBURNS_SUPERSAMPLE = 2  # upscale stills before zoompan to remove jitter
TAIL_SECONDS = 0.8  # video continues briefly after the voice ends
X264_PRESET = _env_str("X264_PRESET", "medium")
X264_CRF = _env_str("X264_CRF", "20")
KURAL_DIM_OPACITY = 0.10  # light whole-frame dim while the Kural is on screen

# Narration loudness (applied in the final mix): gentle high-pass + -14 LUFS.
VOICE_MIX_FILTER = _env_str("VOICE_MIX_FILTER",
                            "highpass=f=80,loudnorm=I=-14:TP=-1.5:LRA=9")
VOICE_TARGET_LUFS = _env_float("VOICE_TARGET_LUFS", -14.0)  # checked and corrected after loudnorm
VOICE_TRUE_PEAK = _env_float("VOICE_TRUE_PEAK", -1.5)  # dBFS ceiling (limiter)
# Music shape: BGM_VOLUME → dips to BGM_DROP_VOLUME in the 0.5 s before the dialogue line
# (a "breath" so the line lands) → back up to BGM_PUNCH_VOLUME under the punchline.
BGM_VOLUME = _env_float("BGM_VOLUME", 0.13)
BGM_DROP_VOLUME = _env_float("BGM_DROP_VOLUME", 0.03)
BGM_PUNCH_VOLUME = _env_float("BGM_PUNCH_VOLUME", 0.14)
BGM_DUCKING = _env_bool("BGM_DUCKING", False)  # extra sidechain ducking under the voice
BGM_FADE_IN = 1.5
BGM_FADE_OUT = 0.8
CHIME_VOLUME = _env_float("CHIME_VOLUME", 0.5)  # assets/sfx/kural_chime.mp3 plays at 0.0 s

# --------------------------------------------------------------------------- duration guards
VOICE_MAX_SECONDS = 33.5  # TTS longer than this → faster rate, then regenerate script
VOICE_MIN_SECONDS = 27.0  # shorter TTS narration → script regenerated (28-34 s with the tail)
LEGACY_VOICE_MAX, LEGACY_VOICE_MIN = 39.0, 30.0  # older story-format scripts (32-40 s)
SANITY_MIN_SECONDS = 20.0
SANITY_MAX_SECONDS = 59.0

# --------------------------------------------------------------------------- subtitles
SUB_FONT_NAME = "Noto Sans Tamil"
# Safe zones. both = YouTube Shorts AND Instagram Reels (captions inside the central
# 1080x1440 band); shorts = YouTube Shorts only (captions a little lower).
SAFE_ZONE_MODE = _env_str("SAFE_ZONE_MODE", "both").lower()
if SAFE_ZONE_MODE not in ("both", "shorts"):
    SAFE_ZONE_MODE = "both"
_SAFE = {"both": {"margin_v": 620, "header_y": 290}, "shorts": {"margin_v": 460, "header_y": 240}}
SUB_MARGIN_V = int(_env_float("SUB_MARGIN_V", _SAFE[SAFE_ZONE_MODE]["margin_v"]))
HEADER_Y = int(_env_float("HEADER_Y", _SAFE[SAFE_ZONE_MODE]["header_y"]))  # top of the header text
CAPTION_MAX_WIDTH = 760  # px per caption line (≥160 px clear on both sides of 1080)
CAPTION_MAX_LINES = 2
SUB_MARGIN_H = (1080 - CAPTION_MAX_WIDTH) // 2  # 160
SUB_FONT_SIZE = 70  # narration captions
SUB_FINAL_FONT_SIZE = 76  # punchline
SUB_OUTLINE = 6  # px outline around caption text (counted in the width)
KURAL_COLOR_HEX = "#FFD54F"
KURAL_FONT_SIZE = 60  # starting size; shrinks gently (never below KURAL_MIN_FONT) to keep 2 lines
KURAL_MIN_FONT = 50  # normal floor
# A very long Kural line (e.g. Kural 2 line 1 is 1054 px at 50pt) stays on ONE line by
# condensing letters to KURAL_CONDENSE % and going down to KURAL_HARD_MIN_FONT; only if
# even that fails is it wrapped at a word boundary.
KURAL_HARD_MIN_FONT = int(_env_float("KURAL_HARD_MIN_FONT", 42))
VERSE_HARD_MIN_FONT = 36  # 3+ line verses (literature episodes) before any wrapping
KURAL_CONDENSE = 94
KURAL_MAX_WIDTH = int(_env_float("KURAL_MAX_WIDTH", 860))  # px per Kural line
KURAL_LINE_HEIGHT = 1.45  # line pitch as a multiple of font size (for the card height)
KURAL_CARD_MARGIN = 50  # px between card and screen edge
KURAL_CARD_PAD_X, KURAL_CARD_PAD_Y = 48, 34
KURAL_STRIP_OPACITY = 0.30  # soft feathered full-width strip behind the gold Kural (per layer)
HEADER_SHADE_OPACITY = 0.22  # per band; 3 stacked bands make the top gradient
MAX_CAPTION_CHARS = 44  # code points per caption chunk (≤ 2 lines at 64 pt)
MAX_CAPTION_WORDS = 4  # punchy 2-4 word caption chunks
CAPTION_LEAD = 0.09  # captions appear this much before the words are heard (0.08-0.10)
CAPTION_ACTIVE_HEX = "#FFD54F"  # the word being spoken turns gold

# --------------------------------------------------------------------------- reliability
RETRY_DELAYS = (10, 30, 60)  # 1 try + up to 3 retries with these waits (seconds)
LOCK_STALE_HOURS = 3.0  # a lock older than this is treated as left over from a crash
MAX_FAILS_PER_KURAL = 3  # auto mode skips a Kural after this many failed runs
MAX_SCRIPT_REGENERATIONS = 2  # when the voice is too long/short

# --------------------------------------------------------------------------- YouTube
YT_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
YT_PRIVACY = _env_str("YT_PRIVACY", "unlisted").lower()  # always sent explicitly
if YT_PRIVACY not in ("private", "unlisted", "public"):
    YT_PRIVACY = "unlisted"
YT_SYNTHETIC_MEDIA = _env_bool("YT_SYNTHETIC_MEDIA", True)  # "altered or synthetic content" label
YT_THUMB_MAX_BYTES = 2 * 1024 * 1024  # bigger thumbnails are re-compressed before upload
YT_CATEGORY_ID = "27"  # Education
YT_LANGUAGE = "ta"
YT_CHUNK_SIZE = 8 * 1024 * 1024
