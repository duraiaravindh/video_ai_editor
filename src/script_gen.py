"""Script + YouTube metadata generation with Gemini (google-genai SDK).

Format: Kural Short in natural spoken Tamil (பேச்சுத் தமிழ்), 28-34 s in total.
  theme_id       one world from theme_bible.json
  cast           1-2 recurring characters allowed by that theme
  anchor_props   1-2 English props that stay in view in every scene (continuity lock)
  kural          the Kural itself (always replaced by the dataset text)          0-5 s
  hook_line      one sharp everyday moment/question, no preamble
  story_beat     1-2 crisp lines naming the recurring character and a real moment
  dialogue_line  ONE quoted spoken line from the mentor/character (warm, quotable)
  punchline      5-8 words that loop back into the Kural, never repeating an earlier idea
  scenes         5 scenes for Google Flow (one per part); flow_prompt is built in Python

Output is validated strictly (spoken Tamil, lengths, formal 3rd-person endings and heavy
words rejected, a quoted dialogue line required, no repeated idea, no heavy English
loanwords, valid theme/cast/scenes) and the specific problems are sent back to the model,
up to 3 times. keep= rewrites only the spoken lines for scenes that are already filmed.
Scripts in the older story format (story_setup / story_turn / closing_line) still render.
"""
from __future__ import annotations

import json
import logging
import re

from pydantic import BaseModel, ValidationError

import config
from story_bible import (LEGACY_PARTS, NARRATION_PARTS, build_flow_prompt, load_characters,
                         load_themes, resolve_character)
from utils import NonRetryableError, retry

log = logging.getLogger("script_gen")

TAMIL_RE = re.compile(r"[஀-௿]")
SPOKEN_KEYS = tuple(NARRATION_PARTS[1:])  # hook_line, story_beat, dialogue_line, punchline
LEGACY_SPOKEN_KEYS = tuple(LEGACY_PARTS[1:])

# (min, max) words — the prompt asks for a little less than the max.
WORD_LIMITS = {"hook_line": (4, 14), "story_beat": (6, 26), "dialogue_line": (4, 18),
               "punchline": (4, 9)}
# SCRIPT_ARC=modern: the closing line is a comment-trigger question, so it may be longer.
MODERN_WORD_LIMITS = {**WORD_LIMITS, "story_beat": (6, 22), "punchline": (5, 16)}
COMMENT_WORDS = ("கமெண்ட்", "கமென்ட்", "கருத்து")  # the close must ask for a comment

# Textbook / slogan phrasing we never want spoken. A hit makes the model try again.
BANNED_PHRASES = [
    "வாழ்வை பெறுவோம்", "வாழ்வைப் பெறுவோம்", "தெளிவான வாழ்", "சிறப்பான வாழ்", "மதிப்போம்",
    "கடைப்பிடிப்போம்", "உணர்ந்து வாழ்வோம்", "இன்று நாம்", "உங்களுக்கு தெரியுமா", "உங்களுக்குத் தெரியுமா",
    "நண்பர்களே", "வணக்கம்", "என்பதாகும்", "கொண்டிருக்கின்றன", "ஆகும்.",
    # lecture / exam-prep Tamil (senthamizh) — the narrator talks like a friend, not a teacher
    "தெரியுமா?", "தொடங்குகின்றன", "மறவாதீர்கள்",
    # textbook 3rd-person story endings and harsh words
    "இருந்தான்", "இருந்தாள்", "பேசினான்", "உணர்த்தினார்", "புரிந்துகொண்டான்", "புரிந்து கொண்டான்",
    "ஆனான்", "என்றார்", "கொண்டார்",
    # heavy / harsh words
    "குப்பை", "பேரறிவு", "தூய நற்குணத்தைப்",
]
QUOTED = re.compile(r"[\"“”„]([^\"“”„]{2,})[\"“”„]|[‘’']([^‘’']{2,})[‘’']")
# Literary past-tense narration ("…சென்றான்", "…கூறினார்", "…கொண்டாள்"). Spoken present
# forms ("பேசுறான்", "சொல்றார்", "புரியுது") or dialogue are wanted instead.
LITERARY_PAST = re.compile(r"(ந்த|ின|ட்ட|ண்ட|த்த|ற்ற|ன்ன|ன்ற)(ான்|ார்|ாள்|ார்கள்)$")
EMPHATIC_THAAN = re.compile(r"(ப்படி|அது|இது|அவ|இவ)த்?தான்$")  # அப்படித்தான் = spoken "-தான்", not past tense
SLOGAN_ENDING = re.compile(r"(வோம்|வோமாக)[.!]?$")  # "…பெறுவோம்." style moral slogans

# English words written in Tamil script: they sound clumsy in Tamil TTS. Matched at word start.
LOANWORDS = [
    "ஆபீஸ்", "ஆஃபீஸ்", "டென்ஷன்", "ஸ்ட்ரெஸ்", "பிசினஸ்", "சாலரி", "மேனேஜர்", "ஃப்ரெண்ட்",
    "ப்ரெண்ட்", "டைம்", "லைஃப்", "லைப்", "சோஷியல்", "மீடியா", "மொபைல்", "டார்கெட்", "ப்ராஜெக்ட்",
    "புராஜெக்ட்", "மீட்டிங்", "டெட்லைன்", "சக்சஸ்", "ஃபெயிலியர்", "மோட்டிவேஷன்", "டிகிரி",
    "கம்பெனி", "இன்ஸ்டா", "ரீல்ஸ்", "ஈகோ", "பிரஷர்", "ப்ரஷர்", "கிரெடிட்", "டீம்",
]
DEFAULT_CAMERA = "slow push-in, medium shot"


class Scene(BaseModel):
    scene_num: int
    narration_part: str
    characters: list[str]
    setting_detail: str
    action: str
    camera_motion: str
    fallback_broll_category: str


class ShortScript(BaseModel):
    theme_id: str
    cast: list[str]
    anchor_props: list[str]
    kural: str
    hook_line: str
    headline: str
    story_beat: str
    dialogue_line: str
    punchline: str
    scenes: list[Scene]
    image_prompts: list[str]
    pexels_queries: list[str]
    title: str
    description: str
    tags: list[str]


def is_current_format(script: dict | None) -> bool:
    """False for scripts saved by an older version of the pipeline (they get regenerated).

    The previous story format (story_setup/story_turn/closing_line) still counts: its Flow
    clips were made for that story, so it keeps rendering as-is. --reset makes a new one.
    """
    if not script or not all(k in script for k in ("scenes", "theme_id", "cast")):
        return False
    return all(k in script for k in SPOKEN_KEYS) or all(k in script for k in LEGACY_SPOKEN_KEYS)


def _bible_text() -> str:
    themes, chars = load_themes(), load_characters()
    theme_lines = [f"  - {tid}: {t['description']} Allowed characters: {', '.join(t['allowed_characters'])}."
                   for tid, t in themes.items()]
    char_lines = [f"  - {cid} ({c['flow_handle']}): {c['short_bio']} Role: {c['voice_role']}."
                  for cid, c in chars.items()]
    return "THEMES:\n" + "\n".join(theme_lines) + "\nCHARACTERS:\n" + "\n".join(char_lines)


def _scene_rules(keep: dict | None) -> str:
    if keep:
        lines = []
        for i, sc in enumerate(sorted(keep["scenes"], key=lambda x: x["scene_num"])):
            who = ", ".join(c.lstrip("@") for c in sc.get("characters", [])) or "no people"
            lines.append(f"    scene {i + 1} (plays under {NARRATION_PARTS[i]}): {who} — {sc['action']}")
        return ("- scenes: these 5 scenes are ALREADY FILMED — write the spoken parts to fit them, in this order:\n"
                + "\n".join(lines) +
                f"\n  Return them unchanged (theme_id {keep['theme_id']}, cast {', '.join(keep['cast'])}).")
    return f"""- scenes: exactly 5 scenes, scene_num 1..5, one per part in order: 1 "kural" (calm establishing shot,
  may have no people), 2 "hook_line", 3 "story_beat", 4 "dialogue_line" (the mentor reacting/gesturing while
  their line plays as voice-over), 5 "punchline". narration_part is only that LABEL — never the spoken text.
  For each scene:
    characters: cast ids appearing in the shot ([] for an establishing shot),
    setting_detail: short ENGLISH detail added to the theme's setting (time of day, place in the room),
    action: short ENGLISH description of SILENT acting — gestures, reactions, glances; mouths closed, nobody
            speaks (it is a voice-over). No clothing/appearance — that is fixed.
    camera_motion: short ENGLISH camera direction (e.g. "slow push-in", "over-the-shoulder", "medium shot"),
    fallback_broll_category: one of {', '.join(config.MOOD_TAGS)}.
  Each scene is a ~{config.FLOW_CLIP_DURATION} second clip; one clear action per scene. No text, signs or screens with writing."""


def _arc_rules() -> str:
    if config.SCRIPT_ARC != "modern":
        return """STYLE EXAMPLE ONLY (a different Kural — do not copy):
  hook_line → எல்லாம் தெரியும்னு, யாரையாவது மட்டம் தட்டியிருக்கீங்களா?
  story_beat → அருண், புக்ஸை அடுக்கி வெச்சு, பெருமையா பேசுறான்.
  dialogue_line → வேலு தாத்தா சிரிச்சுக்கிட்டே: "தெரிஞ்சது சரி கண்ணா, பணிவு எங்க?"
  punchline → குனிஞ்ச கதிர் தான், நிறைஞ்ச கதிர்."""
    return """MODERN INTERACTIVE ARC (about 30-32 s in total) — modern PESUM TAMIZH, never textbook/exam Tamil:
  1. kural (0-4 s): the couplet, fast and crisp.
  2. hook_line (4-11 s): a relatable ego/work/family sting said to the viewer, ending '…ல?' / '…ப்பா'.
  3. story_beat (11-19 s): a short MODERN analogy (tech/AI, office, building, money, friendship).
  4. dialogue_line (19-27 s): Velu Thatha's ONE crisp, warm, memorable elder line (his voice).
  5. punchline (27-31 s): the comment-trigger close — ask for a specific real answer (a name, A vs B, a moment).
  Everyday English words people really say (AI, பில்டிங், பேசிக், கமெண்ட்) are fine in the narrator's lines;
  Velu Thatha speaks plain warm Tamil. Never: நண்பர்களே, தெரியுமா?, தொடங்குகின்றன, மறவாதீர்கள்.

STYLE EXAMPLE ONLY (Kural 1 — for another Kural write fresh lines, do not copy):
  hook_line → ஃபர்ஸ்ட் பெரிய வெற்றி வந்த உடனே... "எல்லாமே நான் தான்"னு ஒரு கெத்து வரும்ல?
  story_beat → என்ன பெரிய AI-யோ, பில்டிங்கோ கட்டினாலும்... பேசிக் இல்லனா ஒண்ணுமே நிக்காது.
  dialogue_line → வேலு தாத்தா: "எந்த எழுத்தும் அ-ல தான் ஆரம்பம்... எந்த வெற்றியும் முதல் உதவில தான் நிக்கும்."
  punchline → உங்க லைஃப்ல அந்த முதல் வாய்ப்பு கொடுத்தவர் யாரு? கமெண்ட்ல அவங்க பேர போடுங்க!"""


def _build_prompt(kural: dict, feedback: str | None, keep: dict | None = None) -> str:
    num = kural["number"]
    prompt = f"""You write a {"30-32" if config.SCRIPT_ARC == "modern" else "28-34"} second Tamil YouTube Short that makes one Thirukkural instantly relatable,
in NATURAL CONVERSATIONAL SPOKEN TAMIL (பேச்சுத் தமிழ்) — how people really talk at home, never literary prose.

Kural #{num} (chapter: {kural.get('chapter', '')}):
{kural['line1']}
{kural['line2']}

Traditional meaning — the TRUE core idea:
{kural.get('meaning', '')}
English translation (context only): {kural.get('translation', '')}

{_bible_text()}

SPOKEN ORDER: kural (0-{4 if config.SCRIPT_ARC == "modern" else 5} s) → hook_line → story_beat → dialogue_line → punchline. Then the Short loops back
to the Kural, so the punchline must lead naturally into the Kural.

RULES (a script that breaks one is rejected):
- Spoken forms only: இருக்கான், பேசுறான், சொல்றார், புரியுது. NEVER formal 3rd-person narration endings:
  இருந்தான், பேசினான், உணர்த்தினார், புரிந்துகொண்டான், ஆனான், என்றார், கொண்டார்.
- No heavy or harsh words: குப்பை, பேரறிவு, தூய நற்குணத்தைப், வாழ்வை பெறுவோம்; no "-வோம்" slogans, no lecturing.
- dialogue_line MUST contain the character's own words inside double quotes, e.g. வேலு தாத்தா: "…".
- Each idea is said ONCE. The punchline says the lesson in fresh words — it must not repeat words or the
  idea of story_beat or dialogue_line.
- Short phrases of 2-4 words with commas at natural breath breaks (captions split at commas).
- {"Velu Thatha's line in plain warm Tamil; the narrator may use the everyday English words people really say." if config.SCRIPT_ARC == "modern" else 'Everyday Tamil words; avoid English loanwords in Tamil script ("நேரம்" not "டைம்", "வேலை செய்யுற இடம்" not "ஆபீஸ்").'}

{_arc_rules()}

Return JSON with these fields:
- theme_id: exactly one theme id from THEMES that fits this Kural.
- cast: 1-2 character ids, ONLY from that theme's allowed characters.
- anchor_props: 1-2 short ENGLISH props for this episode that stay visible in every scene
  (e.g. "tall stack of hardcover books on the wooden desk").
- kural: the two Kural lines exactly as given, separated by a newline.
- hook_line: {"ONE relatable everyday ego/work/family sting, said TO the viewer (2nd person), ending in a spoken question like '…வரும்ல?' (6-12 words)" if config.SCRIPT_ARC == "modern" else "ONE sharp everyday moment or question (6-10 words), straight in — no preamble"}.
- headline: the ONE most striking word of hook_line (1-2 words, copied exactly from it); it
  appears big on screen as it is spoken.
- story_beat: {"1-2 short sentences (10-18 words): a MODERN parallel (tech/AI, office, building, money, friendship) that makes the Kural click" if config.SCRIPT_ARC == "modern" else "1-2 crisp short sentences (10-18 words) naming the recurring character and one real moment"}.
- dialogue_line: ONE quoted spoken line from the mentor/character (6-12 words), warm and quotable, zero lecturing.
- punchline: {"the COMMENT-TRIGGER close (8-14 words): ask the viewer ONE specific real-life question — a person's name, A or B, or a moment — and tell them to answer in the comments (e.g. '…யாரு? கமெண்ட்ல அவங்க பேர போடுங்க!'); never a generic moral" if config.SCRIPT_ARC == "modern" else "ONE short memorable line, 5-8 words, connecting back to the Kural"}.
{_scene_rules(keep)}
- image_prompts: exactly 4 English descriptions of people-free modern scenes for a still-image fallback.
- pexels_queries: exactly 4 short English stock-photo queries (2-4 words), scenes/objects only, no people.
- title: YouTube title, max 80 characters, Tamil with a few English words, must include "திருக்குறள் {num}" and "#Shorts".
- description: 2-3 short spoken-Tamil lines about the story and the lesson, then 3-5 hashtags.
- tags: 8-15 short tags (Tamil and English), without '#'.

Use Tamil script for all Tamil fields. End Tamil sentences with '.' or '?'. No emojis."""
    if feedback:
        prompt += f"\n\nIMPORTANT — fix this from your previous attempt: {feedback}"
    return prompt


def _error_code(exc: BaseException) -> int | None:
    for attr in ("code", "status_code"):
        value = getattr(exc, attr, None)
        if isinstance(value, int):
            return value
    return None


def _should_use_fallback(exc: BaseException) -> bool:
    """429 (rate limit) → fallback model. 404 (model renamed/retired) → also try fallback."""
    code = _error_code(exc)
    return code in (429, 404) or "RESOURCE_EXHAUSTED" in str(exc)


def _is_fatal(exc: BaseException) -> bool:
    code = _error_code(exc)
    text = str(exc)
    return code in (401, 403) or "API_KEY_INVALID" in text or "PERMISSION_DENIED" in text


def _call_model(client, model: str, prompt: str) -> str:
    from google.genai import types

    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ShortScript,
            temperature=config.GEMINI_TEMPERATURE,
        ),
    )
    text = (response.text or "").strip()
    if not text:
        raise ValueError(f"Empty response from {model}")
    return text


def _clean(text: str) -> str:
    text = text.replace("<", "").replace(">", "")  # YouTube rejects angle brackets
    return re.sub(r"\s+", " ", text).strip()


def _letters(text: str) -> str:
    return re.sub(r"[^஀-௿]", "", text)


def _check_spoken(data: dict, problems: list[str]) -> None:
    modern = config.SCRIPT_ARC == "modern"
    for key, (low, high) in (MODERN_WORD_LIMITS if modern else WORD_LIMITS).items():
        text = data[key]
        if not TAMIL_RE.search(text):
            problems.append(f"{key} has no Tamil text")
        words = len(text.split())
        if not low <= words <= high:
            problems.append(f"{key} has {words} words (needs {low}-{high})")
        hits = [p for p in BANNED_PHRASES if p in text]
        if hits:
            problems.append(f"{key} uses textbook/slogan phrasing {hits}")
        loans = sorted({w for w in re.split(r"[\s,.!?'\"—-]+", text)
                        for loan in LOANWORDS if w.startswith(loan)})
        if loans and (not modern or key == "dialogue_line"):  # modern Tanglish is fine, not from Thatha
            problems.append(f"{key} uses English loanwords {loans}; use everyday Tamil words")
        literary = sorted({w for w in re.split(r"[\s,.!?'\"—-]+", text) if LITERARY_PAST.search(w)
                           and not EMPHATIC_THAAN.search(w)})
        if literary:
            problems.append(f"{key} uses literary past-tense narration {literary}; use spoken present "
                            "forms (பேசுறான், சொல்றார்) or dialogue")
    if SLOGAN_ENDING.search(data["punchline"]):
        problems.append("punchline ends like a moral slogan ('…வோம்'); say it the way a friend would")
    beats = _split_story_sentences(data["story_beat"])
    if not 1 <= len(beats) <= 2:
        problems.append(f"story_beat must be 1-2 sentences (got {len(beats)})")
    names = [load_characters()[c].get("tamil_name", "") for c in data.get("cast", [])
             if c in load_characters()]
    names = [n for n in names if n]
    if modern:
        if not data["hook_line"].rstrip().endswith("?"):
            problems.append("hook_line must be a 2nd-person spoken question ending in '?' "
                            "(e.g. '…வரும்ல?')")
        if not any(w in data["punchline"] for w in COMMENT_WORDS) or "?" not in data["punchline"]:
            problems.append("punchline must ask viewers ONE specific question and tell them to answer "
                            "in the comments (a name, A or B, or a moment), e.g. '…யாரு? கமெண்ட்ல "
                            "அவங்க பேர போடுங்க!'")
    elif names and not any(n in data["story_beat"] for n in names):
        problems.append(f"story_beat must name the character ({' / '.join(names)})")
    quote = QUOTED.search(data["dialogue_line"])
    if not quote or len(_letters(quote.group(1) or quote.group(2) or "")) < 4:
        problems.append('dialogue_line must contain the character\'s spoken words inside double quotes ("…")')
    punch = _content_words(data["punchline"])
    for name, other in (("dialogue_line", data["dialogue_line"]), ("story_beat", data["story_beat"])):
        shared = punch & _content_words(other)
        if punch and (len(shared) >= 3 or len(shared) / len(punch) >= 0.5):
            problems.append(f"punchline repeats {name} ({sorted(shared)}) — say a fresh idea, once")
            break


def _split_story_sentences(text: str) -> list[str]:
    # "…" / "..." is a spoken pause, not the end of a sentence
    return [p for p in re.split(r"(?<=[^.…][.!?])\s+", text.strip()) if p.strip()]


def _content_words(text: str) -> set[str]:
    return {w for w in (_letters(x) for x in text.split()) if len(w) >= 4}


def _apply_keep(data: dict, keep: dict) -> None:
    """Filmed scenes stay exactly as they are; only their part labels follow the new order."""
    data["theme_id"], data["cast"] = keep["theme_id"], list(keep["cast"])
    scenes = [dict(sc) for sc in sorted(keep["scenes"], key=lambda x: x["scene_num"])]
    for i, sc in enumerate(scenes):
        sc["narration_part"] = NARRATION_PARTS[i]
    data["scenes"] = scenes


def _check_story(data: dict, problems: list[str]) -> None:
    themes, chars = load_themes(), load_characters()
    theme_id = data["theme_id"].strip()
    if theme_id not in themes:
        problems.append(f"theme_id '{theme_id}' is not one of {list(themes)}")
        return
    data["theme_id"] = theme_id
    theme = themes[theme_id]

    cast = []
    for name in data["cast"]:
        cid = resolve_character(name)
        if cid and cid not in cast:
            cast.append(cid)
    if not 1 <= len(cast) <= 2 or any(c not in theme["allowed_characters"] for c in cast):
        problems.append(f"cast must be 1-2 of {theme['allowed_characters']} for theme {theme_id}")
        return
    data["cast"] = cast

    scenes = sorted(data["scenes"], key=lambda s: s["scene_num"])
    if len(scenes) != config.FLOW_SCENE_COUNT:
        problems.append(f"scenes must have exactly {config.FLOW_SCENE_COUNT} entries (got {len(scenes)})")
        return
    labels = [s["narration_part"].strip().lower() for s in scenes]
    if labels != NARRATION_PARTS:
        # One scene per part, in order. (The model sometimes writes the spoken line instead.)
        log.info("Scene part labels %s — using %s", labels, NARRATION_PARTS)
    for s, label in zip(scenes, NARRATION_PARTS):
        s["narration_part"] = label
    for i, s in enumerate(scenes, 1):
        s["scene_num"] = i
        s["characters"] = [c for c in (resolve_character(n) for n in s["characters"]) if c in cast]
        for field in ("setting_detail", "action", "camera_motion"):
            s[field] = _clean(s[field])
            if TAMIL_RE.search(s[field]):
                problems.append(f"scene {i} {field} must be English (it goes to Google Flow)")
        if not s["action"]:
            problems.append(f"scene {i} has no action")
        s["camera_motion"] = s["camera_motion"] or DEFAULT_CAMERA
        if s["fallback_broll_category"] not in config.MOOD_TAGS:
            s["fallback_broll_category"] = theme["fallback_broll_folder"]
    data["scenes"] = scenes


def validate_script(raw: str, kural: dict, keep: dict | None = None) -> dict:
    """Parse + validate model output. Raises ValueError (with the reasons) if unusable.

    keep: an existing script whose scenes are already filmed — its theme, cast and scenes are
    kept exactly; only the spoken lines (and metadata) come from the model."""
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
    try:
        script = ShortScript.model_validate(json.loads(raw))
    except (json.JSONDecodeError, ValidationError) as exc:
        raise ValueError(f"Model JSON did not match schema: {exc}") from exc

    data = script.model_dump()
    for key in (*SPOKEN_KEYS, "title"):
        data[key] = _clean(data[key])

    # The Kural always comes from the dataset; a mismatch is only worth a log line.
    exact = f"{kural['line1']}\n{kural['line2']}"
    if _letters(data["kural"]) != _letters(exact):
        log.info("Model's kural differed from the dataset — using the dataset text")
    data["kural"] = exact

    # The headline must be 1-2 words copied from the hook; otherwise it is simply left out.
    head = " ".join(re.sub(r"[.,!?;:\"'“”‘’]", "", data.get("headline") or "").split())
    hook_words = re.sub(r"[.,!?;:\"'“”‘’]", "", data["hook_line"]).split()
    if head and (len(head.split()) > 2 or head.split()[0] not in hook_words):
        log.info("Headline %r is not a word of the hook — left out", head)
        head = ""
    data["headline"] = head

    if keep:
        _apply_keep(data, keep)
    props = [_clean(p) for p in data["anchor_props"] if p.strip()][:2]
    if keep and not props:
        props = list(keep.get("anchor_props", []))
    data["anchor_props"] = props

    problems: list[str] = []
    _check_story(data, problems)
    _check_spoken(data, problems)
    if not props or any(TAMIL_RE.search(p) for p in props):
        problems.append("anchor_props must be 1-2 short ENGLISH props visible in every scene")
    prompts = [_clean(p) for p in data["image_prompts"] if p.strip()]
    if len(prompts) < config.GENERATED_IMAGE_COUNT:
        problems.append(f"only {len(prompts)} image prompts")
    if problems:
        raise ValueError("; ".join(problems))

    # Flow prompts are assembled here, from the bibles — never by the model.
    chars = load_characters()
    for s in data["scenes"]:
        if not (keep and s.get("flow_prompt")):  # a filmed scene keeps the prompt it was made with
            s["flow_prompt"] = build_flow_prompt(s, data["theme_id"], episode_props=props)
        s["characters"] = [chars[c]["flow_handle"] for c in s["characters"]]

    data["image_prompts"] = prompts[: config.GENERATED_IMAGE_COUNT]
    queries = [_clean(q) for q in data["pexels_queries"] if q.strip()]
    defaults = ["sunrise window desk", "quiet city street", "study table books", "calm lake morning"]
    data["pexels_queries"] = (queries + defaults)[: config.GENERATED_IMAGE_COUNT]

    num = kural["number"]
    title = data["title"]
    if "#shorts" not in title.lower():
        title = f"{title} #Shorts"
    if len(title) > 100:
        title = title[:100].rsplit(" ", 1)[0]
    data["title"] = title

    desc = data["description"].replace("<", "").replace(">", "").strip()
    desc += (
        f"\n\nகுறள் #{num} — {kural.get('chapter', '')}\n{kural['line1']}\n{kural['line2']}"
        f"\n\nபொருள்: {kural.get('meaning', '')}\n\n#திருக்குறள் #Thirukkural #Tamil #Shorts"
    )
    data["description"] = desc[:4900]

    tags, seen, total = [], set(), 0
    for tag in data["tags"] + ["திருக்குறள்", "Thirukkural", "Tamil", f"Kural {num}"]:
        tag = _clean(tag).lstrip("#")[:30]
        if not tag or tag.lower() in seen or total + len(tag) > 450:
            continue
        seen.add(tag.lower())
        tags.append(tag)
        total += len(tag) + 1
    data["tags"] = tags
    return data


CONTENT_ATTEMPTS = 3  # re-asks when the script breaks the tone/length/story rules


def _request(client, prompt: str) -> tuple[str, str]:
    """One API call (primary model, falling back on 429/404). Returns (raw_json, model)."""
    model = config.GEMINI_MODEL
    try:
        return _call_model(client, model, prompt), model
    except Exception as exc:  # noqa: BLE001
        if _is_fatal(exc):
            raise NonRetryableError(f"Gemini auth/permission error — check GEMINI_API_KEY: {exc}") from exc
        fallback = config.GEMINI_FALLBACK_MODEL
        if not (_should_use_fallback(exc) and fallback and fallback != model):
            raise
        log.warning("Primary model %s unavailable (%s) — using fallback %s", model, exc, fallback)
        return _call_model(client, fallback, prompt), fallback


def generate_script(kural: dict, feedback: str | None = None, keep: dict | None = None) -> dict:
    """Return a validated script for one Kural (keep=: rewrite the lines for filmed scenes).

    API errors retry with backoff; a script that breaks the rules is sent back to the
    model with the specific problems, up to CONTENT_ATTEMPTS times.
    """
    if not config.GEMINI_API_KEY:
        raise NonRetryableError("GEMINI_API_KEY is missing — add it to .env" + config.ENV_HINT)
    from google import genai

    client = genai.Client(api_key=config.GEMINI_API_KEY)
    notes = feedback
    for attempt in range(1, CONTENT_ATTEMPTS + 1):
        raw, model = retry(_request, client, _build_prompt(kural, notes, keep),
                           what=f"Gemini script for Kural {kural['number']}")
        try:
            data = validate_script(raw, kural, keep)
        except ValueError as exc:
            log.warning("Script attempt %d/%d rejected: %s", attempt, CONTENT_ATTEMPTS, exc)
            notes = " ".join(filter(None, [feedback, str(exc)]))
            continue
        data["_model"] = model
        log.info("Script ready (model %s): theme=%s cast=%s | %s", model, data["theme_id"],
                 ",".join(data["cast"]), data["hook_line"])
        return data
    raise RuntimeError(f"Gemini did not produce a usable script after {CONTENT_ATTEMPTS} attempts")
