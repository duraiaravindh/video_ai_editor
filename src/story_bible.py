"""Theme + character bibles, and the Flow prompt builder.

Gemini only chooses ids (theme, cast) and describes setting/action/camera.
Appearance always comes from character_bible.json, and the look from
FLOW_STYLE_LOCK, so characters stay identical across every scene and every Short.
"""
from __future__ import annotations

import logging
import re
from functools import lru_cache

import config
from utils import NonRetryableError, read_json

log = logging.getLogger("story_bible")

# Spoken parts, in order (one Flow scene each): Kural → hook → story beat → the mentor's
# quoted line → a short punchline that loops back into the Kural.
NARRATION_PARTS = ["kural", "hook_line", "story_beat", "dialogue_line", "punchline"]
# Older scripts (already rendered / with Flow clips) still render with their own parts.
LEGACY_PARTS = ["kural", "story_setup", "story_turn", "closing_line"]
FINAL_PARTS = ("punchline", "closing_line")  # the takeaway, held to the last frame


def script_parts(script: dict) -> list[str]:
    """The narration parts this script uses (current format, or the older story format)."""
    return NARRATION_PARTS if all(k in script for k in NARRATION_PARTS[1:]) else LEGACY_PARTS


def is_legacy(script: dict) -> bool:
    return script_parts(script) is LEGACY_PARTS


@lru_cache(maxsize=1)
def load_characters() -> dict:
    chars = read_json(config.CHARACTER_BIBLE_FILE)
    if not chars:
        raise NonRetryableError(f"Missing or empty {config.CHARACTER_BIBLE_FILE}")
    for cid, c in chars.items():
        for field in ("flow_handle", "short_bio", "visual_anchor", "themes", "voice_role"):
            if not c.get(field):
                raise NonRetryableError(f"character_bible: {cid} is missing '{field}'")
        if len(c["visual_anchor"].split()) > 50:
            raise NonRetryableError(f"character_bible: {cid}.visual_anchor is over 50 words")
    return chars


def add_episode_characters(extra: dict) -> None:
    """Add a literature episode's own cast (e.g. Sathanar) for THIS run only — the Kural
    character bible on disk (and so every Kural script prompt) never sees them."""
    chars = load_characters()
    for cid, c in (extra or {}).items():
        chars.setdefault(cid, {"flow_handle": f"@{cid}", "themes": [], **c})


def add_episode_theme(tid: str, theme: dict) -> None:
    """A literature episode's own setting (room layout, props) for THIS run only."""
    if tid and theme:
        load_themes().setdefault(tid, {"allowed_characters": [], "audio_mood": "", **theme})


@lru_cache(maxsize=1)
def load_themes() -> dict:
    themes = read_json(config.THEME_BIBLE_FILE)
    if not themes:
        raise NonRetryableError(f"Missing or empty {config.THEME_BIBLE_FILE}")
    chars = load_characters()
    for tid, t in themes.items():
        for field in ("description", "default_setting", "allowed_characters", "audio_mood",
                      "fallback_broll_folder"):
            if not t.get(field):
                raise NonRetryableError(f"theme_bible: {tid} is missing '{field}'")
        unknown = [c for c in t["allowed_characters"] if c not in chars]
        if unknown:
            raise NonRetryableError(f"theme_bible: {tid} allows unknown characters {unknown}")
        for c in t["allowed_characters"]:
            if tid not in chars[c]["themes"]:
                log.warning("Bible mismatch: %s allows %s, but %s.themes lacks %s", tid, c, c, tid)
    return themes


def resolve_character(name: str) -> str | None:
    """'@Arun', 'arun' or 'Arun' → 'Arun' (character id), else None."""
    key = name.strip().lstrip("@").lower()
    for cid, c in load_characters().items():
        if key in (cid.lower(), c["flow_handle"].lstrip("@").lower()):
            return cid
    return None


_QUOTE_OPEN = "\"“„"
_QUOTE_ANY = "\"“”„"
TAMIL_LETTER = re.compile(r"[஀-௿]")


def character_from_tamil(text: str) -> str | None:
    """The character whose Tamil name (or alias, e.g. 'தாத்தா') appears in `text`."""
    for cid, c in load_characters().items():
        names = [c.get("tamil_name", ""), *c.get("tamil_aliases", [])]
        if any(n and n in text for n in names):
            return cid
    return None


def split_dialogue(text: str, cast: list[str] | None = None) -> dict:
    """'வேலு தாத்தா: "வேர் இல்லாம…"' → who says it, and what is actually heard / shown.

    Returns {"speaker": character id (or None = narrator) of the quoted words,
             "label": the stripped speaker tag ('' if none),
             "display": caption text — no speaker tag, quotes kept,
             "turns": [(character id or None, words to speak), …]}.
    A short "Name:" tag (or ≤ 5 words naming a character) before the quote is never spoken
    and never shown; it only becomes metadata. Other words around the quote are narration."""
    text = text.strip()
    first = min((text.find(q) for q in _QUOTE_OPEN if q in text), default=-1)
    if first < 0:
        return {"speaker": None, "label": "", "display": text, "turns": [(None, text)]}
    prefix, rest = text[:first], text[first:]
    label = prefix.strip().rstrip(":：,-— ").strip()
    tagged = bool(label) and len(label.split()) <= 5 and (
        ":" in prefix or "：" in prefix or character_from_tamil(label) is not None)
    m = re.match(rf"\s*[{_QUOTE_OPEN}](.+?)[{_QUOTE_ANY}](.*)$", rest, re.S)
    quoted, after = (m.group(1).strip(), m.group(2)) if m else (rest.strip(_QUOTE_ANY + " "), "")
    if after[:1] and TAMIL_LETTER.match(after[:1]):  # "…"னு — a suffix glued to the quote
        glued, _, after = after.partition(" ")
        quoted += glued.rstrip(".,")
    after = after.strip()
    # Who says the quote: the tag's character, else the first cast member named in the line,
    # else the episode's mentor (first cast member).
    speaker = (character_from_tamil(label) if tagged else None) or character_from_tamil(text) \
        or ((cast or [None])[0])
    turns: list[tuple[str | None, str]] = []
    if label and not tagged:
        turns.append((None, prefix.strip()))
    turns.append((speaker, quoted.strip(_QUOTE_ANY)))
    if TAMIL_LETTER.search(after):
        turns.append((None, after.lstrip(",.;:—- ")))
    return {"speaker": speaker, "label": label if tagged else "",
            "display": rest.strip() if tagged else text, "turns": turns}


def scene_cast(scene: dict) -> list[dict]:
    """The scene's characters as bible entries (accepts ids or @handles), no duplicates."""
    chars = load_characters()
    ids = [resolve_character(c) for c in scene.get("characters", [])]
    return [chars[c] for c in dict.fromkeys(i for i in ids if i)]


def handle_anchors() -> dict[str, str]:
    """'@Arun' → Arun's visual_anchor, for every character."""
    return {c["flow_handle"]: c["visual_anchor"] for c in load_characters().values()}


def build_flow_prompt(scene: dict, theme_id: str, anchors: str | None = None,
                      episode_props: list[str] | None = None) -> str:
    """{@handles [+ visual anchors]} + {setting} + {room layout} + {props} + {action} +
    {camera} + {FLOW_STYLE_LOCK}.

    The theme's room_layout and anchor_props plus the episode's 1-2 anchor props go into
    EVERY scene, so windows and props never flip sides or disappear between shots.

    anchors: "always" puts each visual_anchor after its @handle; "fallback"/"never" leave
    only the @handle (flow_bot adds the anchor itself if a chip fails to link in "fallback").
    """
    anchors = anchors or config.FLOW_PROMPT_ANCHORS
    theme = load_themes()[theme_id]
    people = scene_cast(scene)
    if people and anchors == "always":
        who = "; ".join(f"{c['flow_handle']} ({c['visual_anchor']})" for c in people)
    elif people:
        who = " and ".join(c["flow_handle"] for c in people)
    else:
        who = "Establishing shot with no people"
    detail = scene["setting_detail"].strip().rstrip(".")
    if detail[:1].isupper() and not detail[1:2].isupper():  # "Traditional armchair" → "traditional…"
        detail = detail[0].lower() + detail[1:]
    action = scene["action"].strip().rstrip(".")
    if people and config.FLOW_SILENT_ACTING:
        action += f", {config.FLOW_SILENT_ACTING}"
    setting = f"Setting: {theme['default_setting']}, {detail}"
    layout = theme.get("room_layout") or theme.get("layout")
    if layout:  # same room orientation in every shot → no left/right flips
        setting += f". Room layout: {layout}"
    props = [*theme.get("anchor_props", []), *(episode_props or [])]
    if props:
        setting += f". Always in view: {', '.join(p.strip().rstrip('.') for p in props)}"
    parts = [
        who,
        setting,
        f"Action: {action}",
        f"Camera: {scene['camera_motion'].rstrip('.')}",
        config.FLOW_STYLE_LOCK[:1].upper() + config.FLOW_STYLE_LOCK[1:],
    ]
    return ". ".join(parts) + "."
