"""Tamil script beats → clear English Google Flow prompts (--visuals flow).

The spoken Tamil script stays exactly as it is (voice + captions). This adds, once per
script, temp/kural_<N>/visual_beats.json:

  opener_prompt   a 0-credit 9:16 opener still for 0-5 s (no people, no text)
  beats[]         hook_line, story_beat, dialogue_line → Flow scenes 2, 3, 4 (~8 s each)

Gemini writes each beat's framing, emotion and action in English with the @Character
handles; the code then adds the fixed room layout, props, palette, style and the
silent-acting suffix, so all three clips share one room and one look.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import sys
import textwrap

from pydantic import BaseModel, ValidationError

import config
from story_bible import load_characters, load_themes, split_dialogue
from utils import NonRetryableError, read_json, retry, write_json_atomic

log = logging.getLogger("beats")

BEAT_PARTS = ("hook_line", "story_beat", "dialogue_line")
FRAMINGS = ("medium shot", "two-shot", "medium close-up", "over-the-shoulder", "close-up",
            "wide shot")
ATTEMPTS = 3


class Beat(BaseModel):
    part: str
    english_meaning: str
    emotion: str
    framing: str
    characters: list[str]
    action: str


class VisualBeats(BaseModel):
    opener_prompt: str
    beats: list[Beat]


def _signature(script: dict) -> str:
    keys = ("theme_id", "cast", *BEAT_PARTS, "kural", "visual_mode", "opener", "flow_beats")
    blob = json.dumps({k: script.get(k) for k in keys}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha1((blob + config.FLOW_PALETTE + config.FLOW_SILENT_ACTING).encode()).hexdigest()[:16]


def _scene_for(script: dict, part: str) -> dict:
    return next((s for s in script["scenes"] if s["narration_part"] == part), {})


def _prompt(kural: dict, script: dict, notes: str | None) -> str:
    theme = load_themes()[script["theme_id"]]
    chars = load_characters()
    cast = [c.lstrip("@") for c in script.get("cast", [])]
    cast_lines = "\n".join(f"  - {chars[c]['flow_handle']}: {chars[c]['visual_anchor']}"
                           for c in cast if c in chars)
    lines = []
    for part in BEAT_PARTS:
        scene = _scene_for(script, part)
        lines.append(f"  {part}: {split_dialogue(script[part])['display']}\n"
                     f"    (current English scene idea: {scene.get('action', '-')}; camera: "
                     f"{scene.get('camera_motion', '-')})")
    beats = "\n".join(lines)
    if script.get("visual_mode") == "storyteller":
        host = chars[cast[0]]["flow_handle"] if cast and cast[0] in chars else "@Thiruvalluvar"
        mode = (f"STORYTELLER MODE: the ONLY person on screen in every clip is {host}. He himself is "
                "telling these lines to the viewer: he looks into the camera, leans in, gestures with "
                "his hands, smiles, nods, touches or shows his palm-leaf manuscript — warm, wise, "
                "expressive. His MOUTH STAYS CLOSED (his voice is heard as a voice-over). No other "
                "people, no story scenes. Vary the framing across the clips.")
    else:
        mode = ""
    return f"""You plan the pictures for a Tamil YouTube Short about Thirukkural #{kural['number']}.
{mode}
A Tamil voice-over is already recorded; you only describe what Google Flow should SHOW.

Kural: {kural.get('line1', '')} / {kural.get('line2', '')}
Meaning: {kural.get('meaning', '')}
Setting ({script['theme_id']}): {theme['default_setting']}. Fixed room layout: {theme.get('room_layout', '')}.
Characters (use these @handles exactly, nobody else):
{cast_lines}

The three spoken Tamil beats, in order (each becomes one ~{config.FLOW_CLIP_DURATION}-second video clip):
{beats}

Return JSON:
- opener_prompt: ONE English sentence for a calm 9:16 still image shown during the Kural
  (0-5 s): this same setting and its props in warm light, NO people, NO text.
- beats: exactly 3 items, in the order hook_line, story_beat, dialogue_line. For each:
  - part: the beat name.
  - english_meaning: a short plain-English translation of the Tamil line (for a reviewer).
  - emotion: the exact visible emotion matching the Tamil line (e.g. "quiet pride", "gentle amusement").
  - framing: one of {", ".join(FRAMINGS)}.
  - characters: the @handles visible in the clip.
  - action: 1-2 clear English sentences of what we SEE in this {config.FLOW_CLIP_DURATION}-second clip,
    using the @handles (e.g. "@Arun stacks his trophies on the table while @VeluThatha watches
    with a soft smile"). Physical, filmable actions only; one continuous moment, no cuts.
    Nobody speaks: no talking, no lip movement. Never mention text, signs or subtitles.
{('Fix these problems from the last answer: ' + notes) if notes else ''}"""


def _call(client, prompt: str) -> str:
    from google.genai import types

    response = client.models.generate_content(
        model=config.GEMINI_MODEL, contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json",
                                           response_schema=VisualBeats, temperature=0.6))
    text = (response.text or "").strip()
    if not text:
        raise ValueError("empty response")
    return text


def compose_flow_prompt(beat: dict, script: dict) -> str:
    """Gemini's action + the fixed anchors every clip shares."""
    theme = load_themes()[script["theme_id"]]
    props = (_listify(beat["props"]) if beat.get("props") is not None else
             list(dict.fromkeys(_listify(theme.get("anchor_props")) + list(script.get("anchor_props", [])))))
    handles = " and ".join(beat["characters"])
    action = beat["action"].strip().rstrip(".")
    missing = [h for h in beat["characters"] if h not in action]
    if missing:  # every visible character must be in the text as an @handle (Flow chip)
        action = f"{' and '.join(missing)} in frame. {action}"
    # a beat may set its own place ("setting"/"layout", e.g. a study corner in the same home)
    setting = beat.get("setting") or theme["default_setting"]
    layout = _layout_for(beat["layout"] if beat.get("layout") is not None else theme.get("room_layout", ""),
                         beat["characters"])
    rule = theme.get("depiction_rule") or script.get("depiction_rule")
    return (f"{beat['framing'].capitalize()} of {handles}. {action}. Visible emotion: {beat['emotion']}. "
            f"Setting: {setting}{'; ' + layout if layout else ''}"
            f"{'; props: ' + ', '.join(props) if props else ''}. "
            f"{config.FLOW_PALETTE}. {config.FLOW_STYLE_LOCK}. {rule + '. ' if rule else ''}"
            f"{config.FLOW_SILENT_ACTING}.")


def _layout_for(layout: str, in_frame: list[str]) -> str:
    """The room layout names people as landmarks ("swing directly behind Velu Thatha"). A
    person who is not in this clip must not be named — Flow would invent a stranger — so the
    landmark becomes "in the background"."""
    for cid in load_characters():
        spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", cid)  # VeluThatha → Velu Thatha
        if f"@{cid}" in in_frame:  # in this clip: the same @handle as the linked chip
            layout = re.sub(rf"(?<!@)\b({re.escape(spaced)}|{re.escape(cid)})\b", f"@{cid}", layout)
            continue
        for name in dict.fromkeys((cid, spaced)):
            layout = re.sub(rf"\b(directly |just )?(behind|beside|next to|near) {re.escape(name)}\b",
                            "in the background", layout)
            layout = re.sub(rf"\b{re.escape(name)}\b", "the room", layout)
    return layout


def _listify(value) -> list[str]:
    if isinstance(value, list):
        return [str(v) for v in value]
    if isinstance(value, str) and value.strip().startswith("["):
        try:
            import ast

            return [str(v) for v in ast.literal_eval(value)]
        except (ValueError, SyntaxError):
            return [value]
    return [value] if value else []


def _validate(raw: str, script: dict) -> dict:
    try:
        data = VisualBeats.model_validate(json.loads(raw)).model_dump()
    except (json.JSONDecodeError, ValidationError) as exc:
        raise ValueError(f"JSON did not match the schema: {exc}") from exc
    allowed = {load_characters()[c.lstrip("@")]["flow_handle"] for c in script.get("cast", [])
               if c.lstrip("@") in load_characters()}
    problems = []
    if [b["part"] for b in data["beats"]] != list(BEAT_PARTS):
        problems.append(f"beats must be exactly {list(BEAT_PARTS)} in that order")
    for b in data["beats"]:
        b["framing"] = b["framing"].strip().lower()
        if b["framing"] not in FRAMINGS:
            problems.append(f"{b['part']}: framing {b['framing']!r} is not one of {FRAMINGS}")
        b["characters"] = ["@" + c.lstrip("@") for c in b["characters"]]
        bad = [c for c in b["characters"] if c not in allowed]
        if bad or not b["characters"]:
            problems.append(f"{b['part']}: characters {b['characters']} must be from {sorted(allowed)}")
        if re.search(r"\b(text|subtitle|caption|sign|letters|speaks|talking|says)\b", b["action"], re.I):
            problems.append(f"{b['part']}: the action mentions text or talking")
    if script.get("visual_mode") == "storyteller":
        others = [c for b in data["beats"] for c in b["characters"] if c not in allowed]
        if others:
            problems.append(f"storyteller mode: only {sorted(allowed)} may be on screen")
    if re.search(r"\b(person|people|man|woman|boy|girl|@\w+)\b", data["opener_prompt"], re.I):
        problems.append("opener_prompt must have no people")
    if problems:
        raise ValueError("; ".join(problems))
    return data


def visual_beats(kural: dict, script: dict, work_dir, refresh: bool = False) -> dict:
    """Load or make temp/kural_<N>/visual_beats.json (one Gemini text request when made)."""
    path = work_dir / "visual_beats.json"
    sig = _signature(script)
    saved = read_json(path) if path.exists() else None
    if saved and saved.get("signature") == sig and not refresh:
        return saved
    if script.get("flow_beats"):  # written by hand in the episode file: no Gemini request
        return _hand_beats(kural, script, path, sig)
    if not config.GEMINI_API_KEY:
        raise NonRetryableError("GEMINI_API_KEY is missing — add it to .env" + config.ENV_HINT)
    from google import genai

    client = genai.Client(api_key=config.GEMINI_API_KEY)
    notes = None
    for attempt in range(1, ATTEMPTS + 1):
        raw = retry(_call, client, _prompt(kural, script, notes),
                    what=f"Gemini visual beats for Kural {kural['number']}")
        try:
            data = _validate(raw, script)
            break
        except ValueError as exc:
            log.warning("Visual beats attempt %d/%d rejected: %s", attempt, ATTEMPTS, exc)
            notes = str(exc)
    else:
        raise RuntimeError(f"Gemini did not produce usable visual beats after {ATTEMPTS} attempts")
    for b in data["beats"]:
        scene = _scene_for(script, b["part"])
        b["scene"] = scene.get("scene_num", BEAT_PARTS.index(b["part"]) + 2)
        b["tamil"] = split_dialogue(script[b["part"]])["display"]
        b["flow_prompt"] = compose_flow_prompt(b, script)
    data["opener_prompt"] = (f"{data['opener_prompt'].strip().rstrip('.')}. {config.FLOW_PALETTE}. "
                             "9:16 vertical still image, no people, no text, no watermark.")
    data.update(signature=sig, kural=kural["number"], model=config.GEMINI_MODEL,
                opener=script.get("opener"), visual_mode=script.get("visual_mode"))
    write_json_atomic(path, data)
    log.info("Visual beats saved: %s", path)
    return data


def _hand_beats(kural: dict, script: dict, path, sig: str) -> dict:
    """The episode's own "flow_beats" (part, framing, emotion, characters, action, optional
    english_meaning / setting / layout / props) → the same visual_beats.json shape."""
    allowed = {load_characters()[c.lstrip("@")]["flow_handle"] for c in script.get("cast", [])
               if c.lstrip("@") in load_characters()}
    beats = []
    for raw in script["flow_beats"]:
        b = dict(raw)
        b["framing"] = b.get("framing", "medium shot").strip().lower()
        b["characters"] = ["@" + c.lstrip("@") for c in b.get("characters", [])]
        bad = [c for c in b["characters"] if c not in allowed]
        if b.get("part") not in BEAT_PARTS or bad or not b["characters"]:
            raise NonRetryableError(f"flow_beats: {b.get('part')!r} needs a part from {BEAT_PARTS} "
                                    f"and characters from {sorted(allowed)} (got {b['characters']})")
        b.setdefault("emotion", "warm")
        b.setdefault("english_meaning", "")
        scene = _scene_for(script, b["part"])
        b["scene"] = scene.get("scene_num", BEAT_PARTS.index(b["part"]) + 2)
        b["tamil"] = split_dialogue(script[b["part"]])["display"]
        b["flow_prompt"] = compose_flow_prompt(b, script)
        beats.append(b)
    if [b["part"] for b in beats] != list(BEAT_PARTS):
        raise NonRetryableError(f"flow_beats must be exactly {list(BEAT_PARTS)} in that order")
    opener = script.get("opener")
    data = {"opener_prompt": "", "beats": beats, "signature": sig, "kural": kural["number"],
            "model": "hand-written", "opener": opener, "visual_mode": script.get("visual_mode")}
    write_json_atomic(path, data)
    log.info("Visual beats (hand-written in the episode file) saved: %s", path)
    return data


def _opener_line(beats: dict) -> list[str]:
    opener = beats.get("opener")
    if isinstance(opener, dict) and opener.get("clip"):
        return [f"Scene 1 (Kural opener — 0 credits): the first {opener.get('max_seconds', 4):g} s of "
                f"{opener['clip']} (moving clip), cut straight into scene 2.", ""]
    if opener == "first_clip":
        return ["Scene 1 (Kural opener — 0-credit still): a calm frame from scene 2's clip, slow push-in.", ""]
    return ["Scene 1 (0-5 s, Kural opener — 0-credit still):",
            *textwrap.wrap(beats["opener_prompt"], 96, initial_indent="  ", subsequent_indent="  "), ""]


def mapping_table(beats: dict) -> str:
    """Plain-text Tamil beat ↔ English Flow prompt table for the console and a .txt file."""
    out = [f"Kural #{beats['kural']} — what Flow will be asked to show "
           f"({config.FLOW_MODEL}, {config.FLOW_GEN_RES}, {config.FLOW_CLIP_DURATION} s a clip, "
           f"{config.flow_clip_credits()} credits a clip)", "=" * 100,
           *_opener_line(beats)]
    for b in beats["beats"]:
        out += [f"Scene {b['scene']}  [{b['part']}]  {b['framing']} · {b['emotion']} · "
                f"{', '.join(b['characters'])}",
                f"  Tamil   : {b['tamil']}",
                f"  English : {b['english_meaning']}",
                "  Flow prompt:",
                *textwrap.wrap(b["flow_prompt"], 96, initial_indent="    ", subsequent_indent="    "),
                ""]
    out.append("Scene 5 (closing line): 0 credits — the last calm frame of scene 4, slow zoom.")
    return "\n".join(out)


def print_table(beats: dict) -> str:
    text = mapping_table(beats)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    print("\n" + text + "\n")
    return text
