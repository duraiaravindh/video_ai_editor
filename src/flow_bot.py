"""Google Flow automation (Playwright, visible Chrome, separate profile).

Makes assets/flow_override/kural_<N>/scene<i>.mp4 from the story scenes. Built for Flow's
agent UI (Dec 2026): a chat box "What do you want to create?", a '+' ingredients picker,
"Start generation", and an "Agent settings" panel.

Safety rules (deliberately strict — Flow clips cost credits):
  * Uses its own Chrome profile in state/chrome_profile/ — never your everyday Chrome profile.
  * Sign-in is done by YOU (--flow-login opens plain Chrome; no automation while you log in).
  * Before every scene: Agent settings → "Confirm before generating" = Always, Video defaults
    = FLOW_MODEL, 9:16, 1 output — set AND read back. Anything unconfirmed → abort.
  * "Start generation" is clicked once per scene; the agent's confirm button is clicked once
    (refused if it asks for more than one video). Nothing is ever retried.
  * Login wall, CAPTCHA, low-credit or generation-error text → abort with a screenshot in
    state/flow_debug/.
  * At most MAX_FLOW_CLIPS_PER_RUN scenes per run; existing valid clips are skipped.
  * Random 3-8 s pauses between scenes.
  * Every @Character must attach as a linked chip, or the scene is aborted before Generate.
  * Free tier (FLOW_TIER=free, ₹0): Veo 3.1 Lite 720p, 8 s clips (10 credits); only scenes
    2-4 are made (hybrid — scenes 1 and 5 are 0-credit stills); no Flow upscaling; at peak
    hours (19:30-22:30 IST) the run waits unless --force-peak.

Every locator lives in FLOW_SELECTORS; override any entry without code via flow_selectors.json
in the project root, e.g. {"approve_button": [["role", "button", "^generate$"]]}.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import random
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from datetime import time as dt_time
from pathlib import Path

import config
from utils import NonRetryableError, is_valid_clip, media_duration

log = logging.getLogger("flow")


class FlowAbort(NonRetryableError):
    """Flow automation stopped on purpose (guard failed, wall, low credits, timeout)."""


# --------------------------------------------------------------------------- selectors
# Spec forms: ("role", aria_role, name_regex) | ("placeholder", regex) | ("label", regex)
#             ("text", regex) | ("css", selector) | ("css", selector, has_text_regex)
# Entries marked [seen] were read from the real Flow project page (Dec 2026 agent UI).
FLOW_SELECTORS: dict[str, list[tuple]] = {
    "prompt_box": [  # [seen] div role=textbox "What do you want to create?"
        ("role", "textbox", r"what do you want to create"),
        ("role", "textbox", r"prompt|describe|create"),
        ("css", "[contenteditable='true']"),
    ],
    "generate_button": [  # [seen] the arrow under the prompt box
        ("role", "button", r"^\s*start generation\s*$"),
    ],
    # ---- Agent settings panel [seen]
    "agent_settings_button": [("role", "button", r"^\s*agent settings\s*$")],
    "back_button": [("role", "button", r"^\s*back\s*$")],
    "confirm_always": [("role", "radio", r"^\s*always")],   # "Confirm before generating: Always"
    "video_defaults_button": [("role", "button", r"video defaults")],
    "aspect_9_16": [("role", "radio", r"9\s*:\s*16")],
    "outputs_1": [("role", "radio", r"^\s*x\s*1\s*$")],
    "model_option": [  # name regex filled from FLOW_MODEL_LABELS; [seen] <label> radio rows
        ("css", "label", "{model}"),
        ("role", "radio", "{model}"),
    ],
    # ---- "+" ingredients picker [seen]
    "ingredients_button": [("role", "button", r"^\s*add ingredients to the prompt box\s*$")],
    "ingredients_characters_tab": [("role", "tab", r"characters")],
    "ingredients_search": [("placeholder", r"search assets"), ("role", "textbox", r"search assets")],
    "ingredients_item": [  # name regex filled with the character name; [seen] button role=option
        ("role", "option", "{name}"),
    ],
    "clear_prompt_button": [("role", "button", r"^\s*clear prompt\s*$")],      # [seen] the × in the box
    "prompt_ingredient_chip": [("role", "button", r"^\s*ingredient\s*$")],    # [seen] attached chip
    "ingredients_add": [("role", "button", r"^\s*add to prompt\s*$")],
    # ---- the agent asking permission before it spends credits
    # [seen] radio choices in the chat: "Approve" / "Always approve in project" / "Reject"
    "approve_option": [("role", "radio", r"^\s*(check\s*)?approve\s*$")],
    "reject_option": [("role", "radio", r"^\s*(close\s*)?reject\s*$"),
                      ("role", "button", r"^\s*(close\s*)?reject\s*$")],
    "approve_button": [  # older/alternative layouts: a confirm button
        ("role", "button", r"^\s*(generate( videos?| clip)?|confirm|approve|continue|proceed|"
                           r"go ahead|yes(,? (generate|go ahead|continue))?)\s*$"),
    ],
    # ---- Characters page [seen: view button, New character, describe box, model menu, Done]
    "characters_view_button": [("role", "button", r"^\s*characters\s*$")],
    "new_character_button": [("role", "button", r"new character")],
    "character_describe_box": [
        ("role", "textbox", r"describe your character"),
        ("placeholder", r"describe your character"),
    ],
    "character_model_button": [("role", "button", r"select model family")],
    "character_model_option": [("role", "menuitem", "{model}")],
    "character_name_field": [  # not seen yet — shows after the portrait is generated
        ("role", "textbox", r"character name|^\s*name\s*$|untitled"),
        ("placeholder", r"untitled|name"),
        ("css", "input", r""),
    ],
    "character_untitled_text": [("text", r"^\s*untitled character\s*$")],
    "character_info_field": [("role", "textbox", r"character info|personality|about|bio")],
    "done_button": [("role", "button", r"^\s*done\s*$")],
    "go_back_button": [("role", "button", r"^\s*go back\s*$")],
    "download_button": [
        ("role", "button", r"^\s*download\s*$"),
        ("role", "menuitem", r"download"),
    ],
    "download_upscaled": [
        ("role", "menuitem", r"1080|upscal"),
        ("role", "option", r"1080|upscal"),
        ("role", "button", r"1080|upscal"),
    ],
    "download_original": [
        ("role", "menuitem", r"original|720"),
        ("role", "option", r"original|720"),
        ("role", "button", r"original size|720"),
    ],
    # ---- classic Flow (no Agent): settings controls — not seen yet; see the UI inventory
    # that --flow-dry-run saves in state/flow_debug/ and override in flow_selectors.json
    "agent_toggle": [("role", "switch", r"agent"), ("role", "checkbox", r"agent")],
    "classic_settings_button": [
        ("role", "button", r"^\s*(settings|tune|video settings|generation settings|options)\s*$"),
        ("css", "button[aria-label*='setting' i]:not([aria-label*='agent' i])"),
    ],
    "classic_control": [("role", "combobox", "{name}"), ("role", "button", "{name}"),
                        ("role", "radiogroup", "{name}")],
    "classic_option": [("role", "option", "{value}"), ("role", "menuitemradio", "{value}"),
                       ("role", "menuitem", "{value}"), ("role", "radio", "{value}")],
    "classic_generate_button": [
        ("role", "button", r"^\s*(generate|create|send|arrow_forward|submit)\s*$"),
        ("css", "button[aria-label*='generate' i]"),
    ],
    # ---- walls: any of these visible → abort with a screenshot
    "login_wall": [
        ("role", "button", r"^\s*sign\s*in\s*$"),
        ("role", "button", r"create with (google )?flow"),  # signed-out landing page
        ("role", "link", r"create with (google )?flow"),
        ("role", "link", r"^\s*sign\s*in\s*$"),
        ("text", r"sign in to continue|sign in with google"),
    ],
    "captcha_wall": [
        ("css", "iframe[src*='recaptcha'], iframe[title*='captcha' i]"),
        ("text", r"unusual traffic|verify (it'?s|that it'?s) you|are you a robot|"
                 r"confirm you'?re not a robot"),
    ],
    "low_credits": [
        ("text", r"not enough credits|out of credits|insufficient credits|no credits (left|remaining)|"
                 r"credits? (are|is) (running )?low|you'?ve run out of"),
    ],
    "generation_error": [
        ("text", r"couldn'?t generate|failed to generate|generation failed|something went wrong|"
                 r"unable to generate|daily limit"),
    ],
}

FLOW_MODEL_LABELS = {  # [seen] "Omni 1.2 Flash", "Veo 3.1 - Lite"; retired models are not offered
    "omni_flash_1_2": r"omni\s*1\.2\s*flash|omni\s*flash\s*1\.2",
    "veo_3_1_lite": r"veo\s*3\.1\W*lite",
    "nano_banana_3": r"nano\s*banana\s*3",
}

WALL_KEYS = ("captcha_wall", "login_wall", "low_credits")
VIDEO_SRCS_JS = ("() => Array.from(document.querySelectorAll('video'))"
                 ".map(v => v.currentSrc || v.src).filter(Boolean)")
# Download buttons on library tiles (left of the agent panel), newest first (top).
TILE_DOWNLOADS_JS = """() => {
  const panel = document.querySelector('[role=textbox][aria-label*="create" i]');
  const limit = panel ? panel.getBoundingClientRect().left - 10 : 1e9;
  return Array.from(document.querySelectorAll('button[aria-label="Download"]'))
    .map(b => b.getBoundingClientRect()).filter(r => r.width > 0 && r.right < limit).length; }"""


def _load_selector_overrides() -> None:
    path = config.ROOT / "flow_selectors.json"
    if not path.exists():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        for key, specs in data.items():
            FLOW_SELECTORS[key] = [tuple(s) for s in specs]
        log.info("Loaded Flow selector overrides for: %s", ", ".join(data))
    except Exception as exc:  # noqa: BLE001
        raise FlowAbort(f"flow_selectors.json is not valid: {exc}") from exc


def _model_regex(model: str | None = None) -> str:
    model = model or config.FLOW_MODEL
    if model not in FLOW_MODEL_LABELS:
        raise FlowAbort(f"FLOW_MODEL={model!r} is not one of {list(FLOW_MODEL_LABELS)} "
                        "(retired Flow models are not supported)")
    return FLOW_MODEL_LABELS[model]


def _res_ok(summary: str) -> bool:
    """Omni's cost depends on resolution: 720p must show when asked for, and must not show
    when 360p was asked for."""
    if config.FLOW_MODEL != "omni_flash_1_2":
        return True
    # Flow's Video defaults row no longer shows a resolution: 720p is asked in the prompt and
    # enforced by check_quote (the quoted credits must match 720p exactly).
    has720 = bool(re.search(r"720", summary))
    return True if config.FLOW_GEN_RES == "720p" else not has720


# --------------------------------------------------------------------------- page helpers
def _locators(page, key: str, **fill):
    for spec in FLOW_SELECTORS.get(key, []):
        kind, args = spec[0], [a.format(**fill) if isinstance(a, str) and fill else a for a in spec[1:]]
        if kind == "role":
            yield page.get_by_role(args[0], name=re.compile(args[1], re.I))
        elif kind == "placeholder":
            yield page.get_by_placeholder(re.compile(args[0], re.I))
        elif kind == "label":
            yield page.get_by_label(re.compile(args[0], re.I))
        elif kind == "text":
            yield page.get_by_text(re.compile(args[0], re.I))
        elif kind == "css":
            loc = page.locator(args[0])
            if len(args) > 1:
                loc = loc.filter(has_text=re.compile(args[1], re.I))
            yield loc


def find(page, key: str, timeout: float = 5.0, **fill):
    """First visible element for FLOW_SELECTORS[key], polling up to `timeout` s; else None."""
    deadline = time.monotonic() + timeout
    while True:
        for loc in _locators(page, key, **fill):
            try:
                count = min(loc.count(), 8)
                for i in range(count):
                    item = loc.nth(i)
                    if item.is_visible():
                        return item
            except Exception:  # noqa: BLE001 — detached / navigation in progress
                continue
        if time.monotonic() >= deadline:
            return None
        time.sleep(0.4)


def snap(page, label: str) -> Path | None:
    config.FLOW_DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    path = config.FLOW_DEBUG_DIR / f"{datetime.now():%Y%m%d_%H%M%S}_{label}.png"
    try:
        page.screenshot(path=str(path), full_page=False)
        log.info("Screenshot: %s", path)
        return path
    except Exception as exc:  # noqa: BLE001
        log.warning("Screenshot failed (%s)", exc)
        return None


def abort(page, label: str, message: str):
    shot = snap(page, label)
    raise FlowAbort(f"{message}" + (f" (screenshot: {shot})" if shot else ""))


def check_walls(page, stage: str) -> None:
    """Abort on a login / CAPTCHA wall or a low-credit message."""
    url = page.url or ""
    if "accounts.google.com" in url or "/signin" in url:
        abort(page, f"login_{stage}", "Flow is asking you to sign in — run: python src\\main.py --flow-login")
    for key in WALL_KEYS:
        if find(page, key, timeout=0):
            msg = {"login_wall": "Flow shows a sign-in wall — run --flow-login",
                   "captcha_wall": "Flow shows a CAPTCHA / 'verify it's you' check — solve it in "
                                   "--flow-login, then retry later",
                   "low_credits": "Flow reports low / no credits — stopping before spending more"}[key]
            abort(page, f"{key}_{stage}", msg)


def _text(loc) -> str:
    try:
        bits = [loc.inner_text(timeout=1000) or "", loc.get_attribute("aria-label", timeout=500) or ""]
        return " ".join(b for b in bits if b).strip()
    except Exception:  # noqa: BLE001
        return ""


def _checked(loc) -> bool:
    """Radio/toggle state: aria-checked / aria-selected / aria-pressed, a checked input, or
    Material's 'radio_button_checked' icon text (Flow's model rows)."""
    try:
        for attr in ("aria-checked", "aria-selected", "aria-pressed"):
            if (loc.get_attribute(attr, timeout=500) or "").lower() == "true":
                return True
        if "radio_button_checked" in (loc.inner_text(timeout=500) or ""):
            return True
        inp = loc.locator("input[type=radio], input[type=checkbox]")
        if inp.count() and inp.first.is_checked():
            return True
    except Exception:  # noqa: BLE001
        pass
    return False


def _need(page, key: str, label: str, timeout: float = 5.0, **fill):
    el = find(page, key, timeout=timeout, **fill)
    if el is None:
        abort(page, f"guard_{key}", f"Guard failed: could not find {label} "
                                    f"(FLOW_SELECTORS['{key}'] — see --flow-inspect)")
    return el


def _ensure_checked(page, key: str, label: str, **fill) -> None:
    el = _need(page, key, label, **fill)
    if not _checked(el):
        el.click()
        time.sleep(0.8)
        el = _need(page, key, label, **fill)
    if not _checked(el):
        abort(page, f"guard_{key}", f"Guard failed: {label} did not become selected")


# --------------------------------------------------------------------------- settings guards
def _back_to_chat(page) -> None:
    for _ in range(3):
        if find(page, "prompt_box", timeout=1.5):
            return
        back = find(page, "back_button", timeout=1)
        if back is None:
            break
        back.click()
        time.sleep(1)
    if find(page, "prompt_box", timeout=3) is None:
        abort(page, "guard_back", "Could not get back to the Flow chat box after checking settings")


def _defaults_ok(summary: str, model_rx: str) -> bool:
    return (bool(re.search(model_rx, summary, re.I)) and _res_ok(summary)
            and bool(re.search(r"9\s*:\s*16", summary)) and not re.search(r"16\s*:\s*9", summary)
            and bool(re.search(r"\b1 output\b", summary, re.I)))


def apply_settings(page) -> dict:
    """Agent settings guards, read back after every change; abort if anything can't be confirmed:
      * Confirm before generating = Always (the agent must ask before it spends credits)
      * Video defaults = FLOW_MODEL, 9:16, 1 output
    Duration has no control in Flow's agent UI: it is requested in the prompt and the
    downloaded clip's length is checked afterwards."""
    model_rx = _model_regex()
    _need(page, "agent_settings_button", "the Agent settings button").click()
    time.sleep(1.5)
    _ensure_checked(page, "confirm_always", "'Confirm before generating: Always'")
    defaults = _need(page, "video_defaults_button", "the Video defaults row")
    summary = _text(defaults)
    if not _defaults_ok(summary, model_rx):
        log.info("Video defaults are %r — setting %s, 9:16, x1", summary, config.FLOW_MODEL)
        defaults.click()
        time.sleep(1.5)
        _ensure_checked(page, "model_option", f"the {config.FLOW_MODEL} model", model=model_rx)
        _ensure_checked(page, "aspect_9_16", "aspect ratio 9:16")
        _ensure_checked(page, "outputs_1", "1 output (x1)")
        _need(page, "back_button", "the Back button").click()
        time.sleep(1.2)
        summary = _text(_need(page, "video_defaults_button", "the Video defaults row"))
        if not _defaults_ok(summary, model_rx):
            abort(page, "guard_video_defaults", f"Guard failed: Video defaults read back as {summary!r}")
    summary = re.sub(r"\b(videocam|arrow_forward)\b", "", summary).strip()
    _back_to_chat(page)
    check_walls(page, "settings")
    return {"confirm_before_generating": "Always", "video_defaults": summary,
            "duration": f"{config.FLOW_CLIP_DURATION}s (asked in the prompt; no control in Flow)"}


# --------------------------------------------------------------------------- characters + prompt
def _close_picker(page) -> None:
    page.keyboard.press("Escape")
    time.sleep(0.6)
    if find(page, "ingredients_add", timeout=0.5):  # still open → the '+' became an 'x'
        btn = find(page, "ingredients_button", timeout=1)
        if btn:
            btn.click()
            time.sleep(0.6)


def attach_character(page, name: str) -> bool:
    """'+' → Characters → search name → pick → Add to prompt. False (with a warning) if the
    character isn't saved in the project."""
    btn = find(page, "ingredients_button", timeout=3)
    if btn is None:
        log.warning("No '+' ingredients button — can't attach %s", name)
        return False
    btn.click()
    time.sleep(1.2)
    tab = find(page, "ingredients_characters_tab", timeout=2)
    if tab:
        tab.click()
        time.sleep(0.8)
    search = find(page, "ingredients_search", timeout=2)
    if search:
        search.fill(name)
        time.sleep(1.2)
    item = find(page, "ingredients_item", timeout=3, name=rf"^\s*{re.escape(name)}\b")
    if item is None:
        log.warning("Character %s is not saved in the Flow project (Characters → New character) "
                    "— describing them in the prompt instead", name)
        _close_picker(page)
        return False
    chips_before = len(_prompt_chips(page))
    item.click()  # [seen] a character is attached straight away and the picker closes
    time.sleep(1.2)
    add = find(page, "ingredients_add", timeout=1)
    if add is not None and add.is_enabled():  # images/other layouts need "Add to prompt"
        add.click()
        time.sleep(1.0)
    if find(page, "ingredients_characters_tab", timeout=0.5):
        _close_picker(page)
    if len(_prompt_chips(page)) <= chips_before:
        log.warning("%s did not appear as a chip in the prompt — describing them instead", name)
        return False
    return True


def _prompt_chips(page) -> list:
    """Character chips inside the prompt box only (library tiles show chips too)."""
    box = find(page, "prompt_box", timeout=2)
    if box is not None:  # a long prompt scrolls the chips (at the top) out of view
        try:
            box.evaluate("e => { for (let n = e; n; n = n.parentElement) "
                         "{ if (n.scrollHeight > n.clientHeight) n.scrollTop = 0; } }")
            time.sleep(0.3)
        except Exception:  # noqa: BLE001
            pass
    bb = box.bounding_box() if box else None
    if not bb:
        return []
    chips = []
    for chip in _visible(page, "prompt_ingredient_chip"):
        r = chip.bounding_box()
        if r and r["x"] >= bb["x"] - 40 and bb["y"] - 220 <= r["y"] <= bb["y"] + bb["height"] + 20:
            chips.append(chip)
    return chips


def _clear_prompt(page):
    """Empty the prompt box, including character chips left from an earlier run."""
    box = find(page, "prompt_box", timeout=10)
    if box is None:
        abort(page, "no_prompt_box", "Could not find Flow's prompt box")
    clear = find(page, "clear_prompt_button", timeout=1)
    if clear is not None:
        clear.click()
        time.sleep(0.8)
    for _ in range(6):  # remove any chip that survived: its hover "cancel" ✕, else Backspace
        chips = _prompt_chips(page)
        if not chips:
            break
        chip = chips[0]
        try:
            chip.hover()
            time.sleep(0.4)
            x_icon = chip.locator("mat-icon, i, span, .material-icons, .material-symbols-outlined",
                                  has_text=re.compile(r"^\s*cancel\s*$"))
            if x_icon.count():
                x_icon.first.click(force=True)
            else:
                box.click()
                page.keyboard.press("Control+Home")
                page.keyboard.press("Backspace")
        except Exception as exc:  # noqa: BLE001
            log.debug("chip removal attempt failed: %s", exc)
        time.sleep(0.8)
    if _prompt_chips(page):
        abort(page, "chips_left", "Could not remove old characters from the prompt box")
    box = find(page, "prompt_box", timeout=5) or box
    box.click()
    page.keyboard.press("Control+A")
    page.keyboard.press("Backspace")
    return box


def compose_prompt(page, prompt: str) -> dict:
    """Clear the box, attach the scene's characters, then type the instruction + scene prompt.
    @Handles become plain names when attached, or name + bible look when not (fallback)."""
    from story_bible import handle_anchors

    _clear_prompt(page)
    anchors = handle_anchors()
    handles = list(dict.fromkeys(re.findall(r"@[A-Za-z][A-Za-z0-9_]*", prompt)))
    attached = {h: attach_character(page, h.lstrip("@")) for h in handles}
    failed = [h for h, ok in attached.items() if not ok]
    if failed and config.FLOW_REQUIRE_CHIPS:
        # A plain-text name makes an off-model stranger: stop before Generate, spend nothing.
        abort(page, "chip_not_linked",
              f"{', '.join(failed)} did not attach as a linked character chip — nothing was "
              "generated. Check the character exists in this Flow project (--flow-setup).")

    def name_for(match: re.Match) -> str:
        h = match.group(0)
        if attached.get(h) or config.FLOW_PROMPT_ANCHORS == "never" or h not in anchors:
            return h.lstrip("@")
        return f"{h.lstrip('@')} ({anchors[h]})"

    body = re.sub(r"@[A-Za-z][A-Za-z0-9_]*", name_for, prompt)
    res = (f" at {config.FLOW_GEN_RES} resolution"
           if config.FLOW_MODEL == "omni_flash_1_2" else "")
    text = (f"Generate exactly one {config.FLOW_CLIP_DURATION}-second vertical 9:16 video clip{res} "
            f"(a single output, video only, no images). {body}")
    box = find(page, "prompt_box", timeout=5) or _clear_prompt(page)
    box.click()
    page.keyboard.press("Control+End")
    page.keyboard.insert_text(text)
    time.sleep(0.8)
    return {"characters_attached": {h.lstrip("@"): ok for h, ok in attached.items()}, "typed": text,
            "chips_expected": sum(attached.values())}


# --------------------------------------------------------------------------- generate + download
def _visible(page, key: str) -> list:
    found = []
    for loc in _locators(page, key):
        try:
            for i in range(min(loc.count(), 20)):
                if loc.nth(i).is_visible():
                    found.append(loc.nth(i))
        except Exception:  # noqa: BLE001
            continue
    return found


TOP_TILE_JS = """() => {
  const panel = document.querySelector('[role=textbox][aria-label*="create" i]');
  const limit = panel ? panel.getBoundingClientRect().left - 10 : 1e9;
  const btns = Array.from(document.querySelectorAll('button[aria-label="Download"]'))
    .filter(b => { const r = b.getBoundingClientRect(); return r.width > 0 && r.right < limit; })
    .sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);
  if (!btns.length) return '';
  let el = btns[0];
  for (let i = 0; i < 6 && el.parentElement; i++) {
    el = el.parentElement;
    if (/Created/.test(el.innerText || '')) break;
  }
  return (el.innerText || '').slice(0, 400); }"""


def _top_tile(page) -> str:
    """Text of the newest finished library tile (its prompt + 'Created …'), '' if none."""
    try:
        return str(page.evaluate(TOP_TILE_JS))
    except Exception:  # noqa: BLE001
        return ""


def _tile_downloads(page) -> int:
    try:
        return int(page.evaluate(TILE_DOWNLOADS_JS))
    except Exception:  # noqa: BLE001
        return 0


def _pending_approval(page):
    """An 'Approve' choice whose group has nothing selected yet (i.e. a new, unanswered request)."""
    for el in _visible(page, "approve_option"):
        try:
            group = el.locator("xpath=ancestor::*[@role='radiogroup'][1]")
            if not group.count():
                group = el.locator("xpath=..")
            if group.first.locator("[role=radio][aria-checked='true']").count() == 0:
                return el
        except Exception:  # noqa: BLE001
            continue
    return None


def _confirm_card(button) -> str:
    """Text of the agent's request around its Approve choice (it states the clip length and
    the credit cost, e.g. "one 6-second 9:16 video clip … costing 18 credits")."""
    card = ""
    for depth in range(3, 12):
        try:
            card = _text(button.locator(f"xpath=ancestor::*[{depth}]"))
        except Exception:  # noqa: BLE001
            continue
        if re.search(r"\d+\s*credits?", card, re.I):
            break
    return card


def check_quote(card: str) -> tuple[int | None, str | None]:
    """(problem-free credits, None) or (credits, reason not to approve) for an agent request."""
    costs = [int(c) for c in re.findall(r"(\d+)\s*credits?", card, re.I)]
    if not costs:
        return None, "the request shows no credit cost"
    cost = costs[-1]
    allowed = config.FLOW_MAX_CREDITS_PER_CLIP
    if cost > allowed:
        return cost, (f"it would cost {cost} credits (limit {allowed} a clip: {config.FLOW_MODEL} "
                      f"{config.FLOW_GEN_RES} {config.FLOW_CLIP_DURATION} s) — Flow probably picked a "
                      "higher resolution")
    if (config.FLOW_MODEL == "omni_flash_1_2" and config.FLOW_GEN_RES == "720p"
            and cost < config.flow_clip_credits()):
        return cost, (f"it quotes {cost} credits, below {config.flow_clip_credits()} for 720p "
                      f"{config.FLOW_CLIP_DURATION} s — Flow probably picked 360p or a shorter clip")
    secs = [int(x) for x in re.findall(r"(\d+)[-\s]?second", card, re.I)]
    if secs and secs[-1] > config.FLOW_MAX_CLIP_SECONDS:
        return cost, f"the clip would be {secs[-1]} s (cap {config.FLOW_MAX_CLIP_SECONDS} s)"
    return cost, None


def _approve_once(page, button, scene: int) -> None:
    """Click the agent's confirm button once — only after checking it asks for ONE video at no
    more than FLOW_MAX_CREDITS_PER_CLIP credits."""
    card = _confirm_card(button)
    snap(page, f"scene{scene}_confirm")
    if re.search(r"\b([2-9]|two|three|four|five)\s+(videos|clips|outputs|generations)\b", card, re.I):
        abort(page, f"scene{scene}_confirm_multi", f"Scene {scene}: the agent wants to make more than "
                                                   f"one video ({card[:160]!r}) — not approving")
    cost, problem = check_quote(card)
    if problem:
        reject = find(page, "reject_option", timeout=2)
        if reject is not None:  # turning the request down never spends credits
            reject.click()
            time.sleep(1.0)
        abort(page, f"scene{scene}_confirm_cost", f"Scene {scene}: NOT approved — {problem}. Nothing "
              "was spent" + ("; the request was rejected in Flow." if reject is not None
                             else "; click Reject on the request in Flow."))
    log.info("Scene %d: Flow quotes %s credits (limit %d)", scene, cost, config.FLOW_MAX_CREDITS_PER_CLIP)
    log.info("Scene %d: approving the agent's request once (%r)", scene, card[:160])
    button.click()


def _wait_for_result(page, before_srcs: set[str], before_tiles: int, before_approve: int,
                     scene: int, before_top: str = "") -> str | None:
    """Approve the agent's confirmation (once), then wait for the new clip. Returns the new
    <video> src, or None when a new library tile appeared without one."""
    deadline = time.monotonic() + config.FLOW_RENDER_TIMEOUT + 120
    approved, hinted, last_note, started = False, False, 0.0, time.monotonic()
    while time.monotonic() < deadline:
        check_walls(page, f"scene{scene}_render")
        if find(page, "generation_error", timeout=0):
            abort(page, f"scene{scene}_gen_error", f"Flow reported a generation error for scene "
                                                   f"{scene} — not retrying (credits)")
        if not approved and config.FLOW_AUTO_APPROVE:
            pending = _pending_approval(page)
            if pending is not None:
                _approve_once(page, pending, scene)  # "Approve" only — never "Always approve"
                approved = True
            else:
                buttons = _visible(page, "approve_button")
                if len(buttons) > before_approve:
                    _approve_once(page, buttons[-1], scene)
                    approved = True
        # Done = a NEW tile in the library (the chat preview alone isn't enough: downloading the
        # newest tile too early would fetch the previous clip).
        top = _top_tile(page)
        if _tile_downloads(page) > before_tiles or (top and top != before_top):
            time.sleep(3.0)
            return None
        waited = time.monotonic() - started
        if not approved and not hinted and waited > 60:
            log.warning("Scene %d: if Flow is asking you to confirm, click its button in the Chrome "
                        "window — I couldn't find it automatically", scene)
            snap(page, f"scene{scene}_waiting")
            hinted = True
        if time.monotonic() - last_note > 30:
            log.info("Scene %d: waiting for Flow… (%.0fs)", scene, waited)
            last_note = time.monotonic()
        time.sleep(3.0)
    abort(page, f"scene{scene}_timeout", f"Scene {scene}: no finished clip after "
                                         f"{config.FLOW_RENDER_TIMEOUT + 120:.0f}s — not retrying")
    return None  # unreachable


def _newest_tile_download(page):
    """Download button of the newest library tile (top-left of the grid, left of the chat panel)."""
    box = find(page, "prompt_box", timeout=2)
    limit = box.bounding_box()["x"] - 10 if box else 1e9
    best, best_key = None, None
    for b in _visible(page, "download_button"):
        r = b.bounding_box()
        if not r or r["x"] + r["width"] > limit:
            continue
        key = (round(r["y"] / 40), r["x"])
        if best_key is None or key < best_key:
            best, best_key = b, key
    return best


def _download(page, src: str | None, dest: Path, scene: int, button=None) -> Path:
    """[seen] The newest library tile's Download button downloads the clip directly (no menu).
    Only if nothing arrives within ~12 s do we look for a quality menu (1080p / original)."""
    manual = (f" The clip exists in Flow: download it there and save it as {dest} — the next run "
              "will pick it up.")
    button = button or _newest_tile_download(page)
    if button is None:
        abort(page, f"scene{scene}_no_download", f"Scene {scene}: no Download button found." + manual)
    got: list = []

    def handler(download):  # a plain function: Playwright can't wrap list.append
        got.append(download)

    page.on("download", handler)
    try:
        button.hover()
        button.click()
        log.info("Scene %d: downloading…", scene)
        if config.FLOW_UPSCALE_1080P:  # Pro: pick "1080p / Upscaled" when Flow offers a menu
            option = find(page, "download_upscaled", timeout=3)
            if option is not None:
                log.info("Scene %d: picking %r (1080p upscale, 0 credits on Pro for ≤10 s Omni "
                         "clips)", scene, _text(option)[:40])
                option.click()
        deadline = time.monotonic() + 12
        while not got and time.monotonic() < deadline:
            page.wait_for_timeout(500)
        if not got:  # a layout with a quality menu
            upscale = config.FLOW_UPSCALE_1080P  # always off on Free: FFmpeg scales the 720p clip
            option = find(page, "download_upscaled", timeout=2) if upscale else None
            option = option or find(page, "download_original", timeout=2)
            if option is not None:
                log.info("Scene %d: picking %r from the download menu", scene, _text(option)[:40])
                option.click()
            deadline = time.monotonic() + config.FLOW_RENDER_TIMEOUT
            while not got and time.monotonic() < deadline:
                page.wait_for_timeout(1000)
        if not got:
            abort(page, f"scene{scene}_download_failed", f"Scene {scene}: no download started." + manual)
        download = got[0]
    finally:
        page.remove_listener("download", handler)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.stem + ".part.mp4")
    download.save_as(str(part))
    if not is_valid_clip(part, config.FLOW_MIN_CLIP_BYTES):
        bad = config.FLOW_DEBUG_DIR / f"{datetime.now():%Y%m%d_%H%M%S}_scene{scene}_invalid{part.suffix}"
        config.FLOW_DEBUG_DIR.mkdir(parents=True, exist_ok=True)
        shutil.move(str(part), str(bad))
        abort(page, f"scene{scene}_invalid", f"Scene {scene}: the downloaded file is not a valid video "
                                             f"(kept at {bad})." + manual)
    digest = hashlib.md5(part.read_bytes()).hexdigest()
    for other in dest.parent.glob("scene*.mp4"):
        if other in (dest, part) or other.name.endswith(".part.mp4"):
            continue
        if hashlib.md5(other.read_bytes()).hexdigest() == digest:
            bad = config.FLOW_DEBUG_DIR / f"{datetime.now():%Y%m%d_%H%M%S}_scene{scene}_duplicate.mp4"
            config.FLOW_DEBUG_DIR.mkdir(parents=True, exist_ok=True)
            shutil.move(str(part), str(bad))
            abort(page, f"scene{scene}_duplicate", f"Scene {scene}: the download is the same file as "
                                                   f"{other.name} (wrong tile?)." + manual)
    os.replace(part, dest)
    try:
        from utils import ffprobe_json

        v = next(x for x in ffprobe_json(dest)["streams"] if x.get("codec_type") == "video")
        log.info("Scene %d: downloaded %sx%s", scene, v.get("width"), v.get("height"))
        if config.FLOW_UPSCALE_1080P and max(v.get("width", 0), v.get("height", 0)) < 1900:
            log.warning("Scene %d: asked for the 1080p upscale but got %sx%s — FFmpeg will scale it",
                        scene, v.get("width"), v.get("height"))
    except Exception:  # noqa: BLE001
        pass
    length = media_duration(dest)
    if abs(length - config.FLOW_CLIP_DURATION) > 1.5:
        log.warning("Scene %d: clip is %.1fs (asked for %ds) — the renderer will fit it to the beat",
                    scene, length, config.FLOW_CLIP_DURATION)
    return dest


# --------------------------------------------------------------------------- session
def profile_in_use() -> bool:
    """True while a Chrome window is using state/chrome_profile (Chrome holds 'lockfile' open)."""
    lock = config.FLOW_PROFILE_DIR / "lockfile"
    if not lock.exists():
        return False
    try:
        with open(lock, "a"):
            pass
        return False
    except PermissionError:
        return True
    except OSError:
        return False


class FlowSession:
    """Persistent, visible Chrome on state/chrome_profile (never the default profile)."""

    def __init__(self, headless: bool | None = None):
        self.headless = config.FLOW_HEADLESS if headless is None else headless
        self._pw = self.context = self.page = None

    def __enter__(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise FlowAbort("Playwright is not installed — run: pip install -r requirements.txt "
                            "&& python -m playwright install chromium") from exc
        _load_selector_overrides()
        config.FLOW_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
        if profile_in_use():
            raise FlowAbort("The Flow Chrome window (state\\chrome_profile) is still open — close "
                            "that Chrome window, wait a few seconds, and run the command again")
        self._pw = sync_playwright().start()
        try:
            self.context = self._pw.chromium.launch_persistent_context(
                user_data_dir=str(config.FLOW_PROFILE_DIR), channel="chrome",
                headless=self.headless, slow_mo=config.FLOW_SLOW_MO_MS, accept_downloads=True,
                viewport={"width": 1400, "height": 900})
        except Exception as exc:
            self._pw.stop()
            raise FlowAbort(f"Could not start Chrome with the Flow profile ({exc}). Is Google "
                            "Chrome installed, and is the --flow-login window closed?") from exc
        self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
        self.page.set_default_timeout(15_000)
        return self

    def open_project(self) -> None:
        url = config.FLOW_PROJECT_URL
        if not url:
            raise FlowAbort("FLOW_PROJECT_URL is empty — run --flow-login, create/open your Flow "
                            "project, copy the address bar (https://flow.google.com/"
                            "project/...) into .env as FLOW_PROJECT_URL" + config.ENV_HINT)
        log.info("Opening Flow project…")
        self.page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        time.sleep(4)
        check_walls(self.page, "open")
        if find(self.page, "prompt_box", timeout=20) is None:
            abort(self.page, "not_project", "No Flow prompt box on FLOW_PROJECT_URL — is it a project "
                                            "page (https://flow.google.com/project/...) and are you "
                                            "signed in? Run --flow-login")

    def __exit__(self, *exc):
        for closer in (getattr(self.context, "close", None), getattr(self._pw, "stop", None)):
            try:
                if closer:
                    closer()
            except Exception:  # noqa: BLE001
                pass
        return False


def _require_enabled() -> None:
    if not config.FLOW_ENABLED:
        raise FlowAbort("FLOW_ENABLED is not true in .env — set FLOW_ENABLED=true to use Flow"
                        + config.ENV_HINT)


def _chrome_exe() -> str | None:
    candidates = [Path(os.environ.get(v, "")) / "Google" / "Chrome" / "Application" / "chrome.exe"
                  for v in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    found = next((str(p) for p in candidates if p.exists()), None)
    return found or shutil.which("chrome") or shutil.which("chrome.exe")


# --------------------------------------------------------------------------- public entry points
def flow_login() -> None:
    """Open plain Chrome (no automation) on the Flow profile so you can sign in yourself,
    including 2FA / CAPTCHA. Then verify the session with Playwright."""
    config.FLOW_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    url = config.FLOW_PROJECT_URL or config.FLOW_HOME_URL
    chrome = _chrome_exe()
    if chrome:
        log.info("Opening Chrome with the separate Flow profile (%s).", config.FLOW_PROFILE_DIR)
        log.info("Sign in to Google, open/create your Flow project, save @characters there, copy "
                 "the project URL into .env as FLOW_PROJECT_URL — then CLOSE that Chrome window.")
        proc = subprocess.Popen([chrome, f"--user-data-dir={config.FLOW_PROFILE_DIR}",
                                 "--no-first-run", "--new-window", url])
        proc.wait()
        time.sleep(2)
    else:
        log.warning("chrome.exe not found — falling back to a Playwright window for sign-in")
        with FlowSession(headless=False) as s:
            s.page.goto(url, wait_until="domcontentloaded", timeout=60_000)
            input("Sign in in the browser window, then press Enter here… ")
    log.info("Checking the saved session…")
    with FlowSession() as s:
        s.page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        time.sleep(4)
        check_walls(s.page, "login_check")
        snap(s.page, "login_ok")
    log.info("Flow session looks signed in%s.", "" if config.FLOW_PROJECT_URL
             else " — now set FLOW_PROJECT_URL in .env")


def flow_inspect() -> None:
    """Open the project with the Playwright inspector (page.pause) to find selectors."""
    with FlowSession(headless=False) as s:
        url = config.FLOW_PROJECT_URL or config.FLOW_HOME_URL
        s.page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        log.info("Playwright inspector open — use 'Pick locator', then close it to finish.")
        s.page.pause()


def scene_prompt(script: dict, scene: dict) -> str:
    """Rebuilt from the bibles each time, so FLOW_PROMPT_ANCHORS / bible edits apply to old scripts."""
    from story_bible import build_flow_prompt

    try:
        return build_flow_prompt(scene, script["theme_id"], episode_props=script.get("anchor_props"))
    except Exception as exc:  # noqa: BLE001
        log.warning("Could not rebuild the Flow prompt (%s) — using the saved one", exc)
        return scene["flow_prompt"]


PORTRAIT_SUFFIX = ("warm cinematic stylized South Indian storytelling animation, soft painterly 3D "
                   "illustration look, soft even natural lighting, plain neutral background, "
                   "front-facing three-quarter portrait, no text, no watermark")


def character_sheet() -> Path:
    """Paste-ready text for creating the characters once in Flow (Characters → New character)."""
    from story_bible import load_characters

    lines = ["Create each character ONCE in your Flow project:",
             "  top bar -> Characters (standing-figure icon) -> New character.",
             "Paste the description (or use a portrait you already made), click Format if offered,",
             "generate, then rename 'Untitled character' to the exact name below (no @) -> Done.",
             "Images made in the chat are NOT characters - they must appear under Characters.", ""]
    for cid, c in load_characters().items():
        lines += [f"=== Name: {c['flow_handle'].lstrip('@')}",
                  f"{c['visual_anchor']}, {PORTRAIT_SUFFIX}",
                  f"(Character info: {c['short_bio']})", ""]
    path = config.CHARACTER_BIBLE_FILE.parent / "flow_character_sheet.txt"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


# --------------------------------------------------------------------------- characters (one-time)
def _character_names_on_page(page, names: list[str]) -> set[str]:
    present = set()
    for n in names:
        loc = page.get_by_text(re.compile(rf"^\s*{re.escape(n)}\s*$"))
        try:
            if any(loc.nth(i).is_visible() for i in range(min(loc.count(), 5))):
                present.add(n)
        except Exception:  # noqa: BLE001
            pass
    return present


def _open_characters_view(page) -> None:
    _need(page, "characters_view_button", "the Characters button (top bar)").click()
    time.sleep(2.5)


def _name_field(page):
    """The new character's name: an input still saying 'Untitled…', or the editable title."""
    for loc in _locators(page, "character_name_field"):
        try:
            for i in range(min(loc.count(), 10)):
                el = loc.nth(i)
                if not el.is_visible():
                    continue
                value = (el.input_value(timeout=500) if el.evaluate("e => 'value' in e") else "") or ""
                label = " ".join(filter(None, [el.get_attribute("aria-label") or "",
                                               el.get_attribute("placeholder") or ""]))
                if re.search(r"untitled", value, re.I) or re.search(r"name|untitled", label, re.I):
                    return el
        except Exception:  # noqa: BLE001
            continue
    return find(page, "character_untitled_text", timeout=0)


def create_character(page, cid: str, char: dict) -> None:
    """Characters → New character → cheapest image model → describe → generate once →
    name it → Done → verify it's listed. Aborts (with screenshot) on anything unexpected."""
    name = char["flow_handle"].lstrip("@")
    log.info("Creating Flow character %s (%s)…", name, config.FLOW_CHARACTER_MODEL)
    if find(page, "new_character_button", timeout=2) is None:  # Done returns to the library view
        _open_characters_view(page)
    _need(page, "new_character_button", "the New character button").click()
    time.sleep(2.5)
    box = _need(page, "character_describe_box", "the 'Describe your character' box")

    model_rx = re.escape(config.FLOW_CHARACTER_MODEL).replace(r"\ ", r"\s*")
    model_btn = _need(page, "character_model_button", "the image model button")
    if not re.search(model_rx, _text(model_btn), re.I):
        model_btn.click()
        time.sleep(1)
        _need(page, "character_model_option", f"the {config.FLOW_CHARACTER_MODEL} option",
              model=model_rx).click()
        time.sleep(1)
        if not re.search(model_rx, _text(_need(page, "character_model_button", "the image model")), re.I):
            abort(page, f"character_{name}_model", f"Guard failed: image model is not "
                                                   f"{config.FLOW_CHARACTER_MODEL}")
    box.click()
    page.keyboard.insert_text(f"{char['visual_anchor']}, {char.get('portrait_suffix', PORTRAIT_SUFFIX)}")
    time.sleep(0.8)
    check_walls(page, f"character_{name}")
    gen = _need(page, "generate_button", "Start generation")
    gen.click()  # once
    log.info("Character %s: portrait requested — waiting…", name)

    deadline = time.monotonic() + 240
    field = None
    while time.monotonic() < deadline:
        check_walls(page, f"character_{name}_render")
        if find(page, "generation_error", timeout=0):
            abort(page, f"character_{name}_error", f"Flow could not generate {name}'s portrait")
        pending = _pending_approval(page)
        if pending is not None:
            _approve_once(page, pending, 0)
        field = _name_field(page)
        if field is not None:
            break
        time.sleep(3)
    if field is None:
        abort(page, f"character_{name}_no_name", f"{name}'s portrait was requested, but no name field "
              "appeared within 4 minutes. Finish it by hand: rename it to "
              f"'{name}' and click Done (screenshot shows where it stopped)")
    # The name field shows up right away; wait for the portrait itself (a "NN%" badge while rendering).
    progress = re.compile(r"^\s*(\d{1,3}\s*%|queued|generating…?|generating\.{0,3})\s*$", re.I)
    while time.monotonic() < deadline:
        check_walls(page, f"character_{name}_render")
        if find(page, "generation_error", timeout=0):
            abort(page, f"character_{name}_error", f"Flow could not generate {name}'s portrait")
        badge = page.get_by_text(progress)
        try:
            busy = any(badge.nth(i).is_visible() for i in range(min(badge.count(), 5)))
        except Exception:  # noqa: BLE001
            busy = False
        if not busy:
            break
        time.sleep(3)
    else:
        abort(page, f"character_{name}_slow", f"{name}'s portrait did not finish within 4 minutes")
    time.sleep(2)
    snap(page, f"character_{name}_generated")
    field.click()
    page.keyboard.press("Control+A")
    page.keyboard.insert_text(name)
    page.keyboard.press("Tab")
    time.sleep(0.8)
    info = find(page, "character_info_field", timeout=1)
    if info is not None:
        try:
            info.click()
            page.keyboard.insert_text(char["short_bio"])
        except Exception:  # noqa: BLE001
            pass
    _need(page, "done_button", "the Done button").click()
    time.sleep(3)
    if find(page, "characters_view_button", timeout=3):
        _open_characters_view(page)
    if name not in _character_names_on_page(page, [name]):
        abort(page, f"character_{name}_missing", f"Created {name}, but it isn't listed under "
              "Characters — check the name in Flow")
    log.info("Character %s saved in Flow", name)


def ensure_characters(page, names: list[str] | None = None) -> list[str]:
    """Create any of `names` (default: all bible characters) missing from the project.
    Returns the names created. Capped by MAX_FLOW_CHARACTERS_PER_RUN."""
    from story_bible import load_characters

    chars = load_characters()
    wanted = [c["flow_handle"].lstrip("@") for c in chars.values()]
    if names is not None:
        wanted = [n for n in wanted if n in names]
    _open_characters_view(page)
    missing = [n for n in wanted if n not in _character_names_on_page(page, wanted)]
    if not missing:
        log.info("Flow characters present: %s", ", ".join(wanted))
        return []
    log.info("Flow characters missing: %s", ", ".join(missing))
    made = []
    for n in missing[:config.MAX_FLOW_CHARACTERS_PER_RUN]:
        cid = next(k for k, c in chars.items() if c["flow_handle"].lstrip("@") == n)
        create_character(page, cid, chars[cid])
        made.append(n)
        time.sleep(random.uniform(3, 6))
    if len(missing) > len(made):
        log.warning("Still missing (MAX_FLOW_CHARACTERS_PER_RUN): %s", missing[len(made):])
    return made


def flow_setup_characters() -> list[str]:
    _require_enabled()
    with FlowSession() as s:
        s.open_project()
        return ensure_characters(s.page)


def flow_dry_run(kural: dict, script: dict) -> dict:
    """Apply every guard, attach characters and type scene 1's prompt — never sends it."""
    _require_enabled()
    scene = script["scenes"][0]
    with FlowSession() as s:
        s.open_project()
        prompt = scene_prompt(script, scene)
        settings = apply_settings(s.page)
        typed = compose_prompt(s.page, prompt)
        shot = snap(s.page, f"dryrun_kural{kural['number']}_scene1")
        report = {"kural": kural["number"], "model": config.FLOW_MODEL,
                  "duration": config.FLOW_CLIP_DURATION, "upscale_1080p": config.FLOW_UPSCALE_1080P,
                  "read_back": settings, "characters_attached": typed["characters_attached"],
                  "typed": typed["typed"], "screenshot": str(shot) if shot else None}
        print(json.dumps(report, ensure_ascii=False, indent=2))
        log.info("Flow dry run OK — 'Start generation' was NOT clicked. Check the screenshot.")
        if sys.stdin and sys.stdin.isatty() and not s.headless:
            try:
                input("Press Enter to close the browser… ")
            except EOFError:
                pass
        return report


IST = timezone(timedelta(hours=5, minutes=30))


def _hhmm(text: str) -> dt_time:
    h, m = (int(x) for x in text.split(":"))
    return dt_time(h, m)


def in_peak_hours(now: datetime | None = None) -> bool:
    """True between FLOW_PEAK_START_IST and FLOW_PEAK_END_IST (default 19:30-22:30 IST)."""
    t = (now or datetime.now(IST)).astimezone(IST).time()
    start, end = _hhmm(config.FLOW_PEAK_START_IST), _hhmm(config.FLOW_PEAK_END_IST)
    return start <= t < end if start <= end else (t >= start or t < end)


def wait_for_off_peak(force: bool) -> None:
    """Free tier: video generation may pause at peak hours (images keep working). Warn, and
    wait until the window ends unless --force-peak. Keeps the run lock fresh while waiting."""
    if not (config.FLOW_PEAK_GUARD and in_peak_hours()):
        return
    if force:
        log.warning("Flow: peak hours (%s-%s IST) — Free video generation may pause or be slow. "
                    "Continuing because of --force-peak.", config.FLOW_PEAK_START_IST,
                    config.FLOW_PEAK_END_IST)
        return
    log.warning("Flow: it is peak time (%s-%s IST): Free video generation may pause now. Waiting "
                "until %s IST before generating — press Ctrl+C to stop, or run again with "
                "--force-peak to go ahead anyway.", config.FLOW_PEAK_START_IST,
                config.FLOW_PEAK_END_IST, config.FLOW_PEAK_END_IST)
    while in_peak_hours():
        if config.LOCK_FILE.exists():
            os.utime(config.LOCK_FILE)  # still alive: don't let the lock look stale
        time.sleep(300)
        log.info("Flow: still peak time (%s IST) — waiting", datetime.now(IST).strftime("%H:%M"))
    log.info("Flow: peak hours are over — generating")


def flow_scenes_needed(script: dict, force_scenes: tuple[int, ...] = ()) -> list[dict]:
    """Scenes Flow must make. In hybrid mode (Free tier) scenes 1 (Kural opener) and 5
    (closing) are 0-credit stills, unless a re-shoot of exactly that scene was asked for."""
    if not config.FLOW_HYBRID:
        return list(script["scenes"])
    return [s for s in script["scenes"]
            if s["narration_part"] not in config.FLOW_STILL_PARTS or s["scene_num"] in force_scenes]


def generate_missing_scenes(kural: dict, script: dict, budget: dict, force_peak: bool = False,
                            force_scenes: tuple[int, ...] = ()) -> list[int]:
    """Generate scene<i>.mp4 for scenes without a valid clip. `budget["left"]` = Generate
    clicks still allowed this run (shared across Kurals). Returns scene numbers made."""
    _require_enabled()
    if config.FLOW_MODEL not in config.FLOW_MODELS:
        raise FlowAbort(f"FLOW_MODEL={config.FLOW_MODEL!r} is not one of {list(config.FLOW_MODELS)} "
                        "(retired Flow models are not supported)")
    num = kural["number"]
    folder = config.flow_override_dir(num)
    todo = [s for s in flow_scenes_needed(script, force_scenes)
            if not is_valid_clip(folder / f"scene{s['scene_num']}.mp4", config.FLOW_MIN_CLIP_BYTES)]
    if not todo:
        log.info("Flow: every scene clip Flow has to make is already present for Kural %d", num)
        return []
    if budget.get("left", 0) <= 0:
        log.warning("Flow: clip budget for this run is used up (MAX_FLOW_CLIPS_PER_RUN=%d)",
                    config.MAX_FLOW_CLIPS_PER_RUN)
        return []
    log.info("Flow: Kural %d needs scenes %s (budget %d clip(s), %d credits each)", num,
             [s["scene_num"] for s in todo], budget["left"], config.flow_clip_credits())
    wait_for_off_peak(force_peak)
    made = []
    with FlowSession() as s:
        s.open_project()
        if config.FLOW_AUTO_CREATE_CHARACTERS:
            from story_bible import scene_cast

            cast = sorted({c["flow_handle"].lstrip("@") for sc in todo for c in scene_cast(sc)})
            if cast and ensure_characters(s.page, cast):
                s.open_project()  # back to the library + chat
            elif cast:
                s.open_project()
        for i, scene in enumerate(todo):
            if budget["left"] <= 0:
                log.warning("Flow: reached MAX_FLOW_CLIPS_PER_RUN — %d scene(s) left for next run",
                            len(todo) - i)
                break
            n = scene["scene_num"]
            if i:
                pause = random.uniform(3, 8)
                log.info("Pausing %.1fs before the next scene", pause)
                time.sleep(pause)
            prompt = scene_prompt(script, scene)
            settings = apply_settings(s.page)
            log.info("Scene %d settings: %s", n, settings)
            typed = compose_prompt(s.page, prompt)
            before_srcs = set(s.page.evaluate(VIDEO_SRCS_JS))
            before_tiles = _tile_downloads(s.page)
            before_approve = len(_visible(s.page, "approve_button"))
            before_top = _top_tile(s.page)
            button = find(s.page, "generate_button", timeout=5)
            if button is None or not button.is_enabled():
                abort(s.page, f"scene{n}_no_generate", f"Scene {n}: 'Start generation' not found/enabled")
            check_walls(s.page, f"scene{n}_pre")
            if config.FLOW_REQUIRE_CHIPS and len(_prompt_chips(s.page)) < typed["chips_expected"]:
                abort(s.page, f"scene{n}_chips_lost", f"Scene {n}: a character chip is no longer "
                      "linked in the prompt box — stopped before Generate (nothing spent)")
            log_cost(n)
            budget["left"] -= 1  # counted before the click: a click is a spend even if it fails
            button.click()  # exactly once — never retried
            log.info("Scene %d: prompt sent (%d clip(s) left in this run's budget)", n, budget["left"])
            src = _wait_for_result(s.page, before_srcs, before_tiles, before_approve, n, before_top)
            dest = _download(s.page, src, folder / f"scene{n}.mp4", n)
            (folder / f"scene{n}.json").write_text(json.dumps(
                {"prompt": typed["typed"], "characters_attached": typed["characters_attached"],
                 "model": config.FLOW_MODEL, "settings": settings,
                 "made": datetime.now().isoformat(timespec="seconds")}, ensure_ascii=False, indent=2),
                encoding="utf-8")
            log.info("Scene %d saved: %s (%.1fs)", n, dest.name, media_duration(dest))
            made.append(n)
    return made


# =========================================================================== --visuals flow
# Classic Flow (Google AI Pro): prompt box + model/settings controls, Agent switched off.
def log_cost(scene: int | str, model: str | None = None) -> int:
    """The line logged right before every Generate click."""
    credits = config.flow_clip_credits(model)
    log.info("Scene %s: GENERATE → model %s, %s, %d s, %d output, ≈%d credits%s", scene,
             model or config.FLOW_MODEL, config.FLOW_GEN_RES, config.FLOW_CLIP_DURATION,
             config.FLOW_OUTPUT_COUNT, credits,
             " (+0 for the 1080p upscale on Pro)" if config.FLOW_UPSCALE_1080P else "")
    return credits


def check_disk(path: str | os.PathLike = "C:\\") -> float:
    """Free GB on C:. Stops (FlowAbort) under MIN_FREE_DISK_GB before any browser/download work."""
    free = shutil.disk_usage(path).free / 1e9
    if free < config.MIN_FREE_DISK_GB:
        raise FlowAbort(f"Only {free:.1f} GB free on {path} — need at least "
                        f"{config.MIN_FREE_DISK_GB:.0f} GB before Flow work. Free some space "
                        "(empty the Recycle Bin, Disk Clean-up) and run again.")
    log.info("Disk: %.1f GB free on %s (minimum %.0f GB)", free, path, config.MIN_FREE_DISK_GB)
    return free


UI_INVENTORY_JS = """() => {
  const sel = 'button,[role=button],[role=combobox],[role=switch],[role=checkbox],[role=radio],' +
              '[role=option],[role=menuitem],[role=menuitemradio],[role=tab],[role=textbox],' +
              'select,input,[aria-haspopup]';
  return Array.from(document.querySelectorAll(sel)).map(e => {
    const r = e.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return null;
    return {tag: e.tagName.toLowerCase(), role: e.getAttribute('role') || '',
            label: e.getAttribute('aria-label') || '', text: (e.innerText || e.value || '').trim().slice(0, 80),
            checked: e.getAttribute('aria-checked'), expanded: e.getAttribute('aria-expanded'),
            placeholder: e.getAttribute('placeholder') || '',
            x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height)};
  }).filter(Boolean); }"""


def ui_inventory(page, label: str) -> Path | None:
    """Every visible control's role/label/text/position → state/flow_debug/<ts>_<label>.json,
    so selectors for a new Flow layout can be written from the real page."""
    try:
        items = page.evaluate(UI_INVENTORY_JS)
    except Exception as exc:  # noqa: BLE001
        log.warning("UI inventory failed (%s)", exc)
        return None
    config.FLOW_DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    path = config.FLOW_DEBUG_DIR / f"{datetime.now():%Y%m%d_%H%M%S}_{label}_controls.json"
    path.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("UI controls list: %s (%d controls)", path, len(items))
    return path


def detect_ui(page) -> str:
    """'classic' or 'agent'. A switched-on Agent toggle is switched off first (classic mode)."""
    if config.FLOW_UI in ("classic", "agent"):
        mode = config.FLOW_UI
    else:
        mode = "classic"
    toggle = find(page, "agent_toggle", timeout=2)
    if toggle is not None and _checked(toggle):
        log.info("Flow Agent is ON — switching it off (classic mode)")
        toggle.click()
        time.sleep(1.5)
        toggle = find(page, "agent_toggle", timeout=2)
        if toggle is not None and _checked(toggle):
            abort(page, "agent_still_on", "Could not switch the Flow Agent off — switch it off by "
                                          "hand in the Chrome window, then run again")
    if config.FLOW_UI == "auto" and find(page, "agent_settings_button", timeout=2):
        mode = "agent"
    log.info("Flow screen: %s mode", mode)
    return mode


def _pick(page, field: str, name_rx: str, value_rx: str, required: bool) -> str | None:
    """Set one classic setting (a dropdown/button named by name_rx) to value_rx and read it back.
    Returns the read-back text, or None when the control doesn't exist (and isn't required)."""
    control = find(page, "classic_control", timeout=2, name=name_rx)
    if control is None:
        if required:
            abort(page, f"guard_{field}", f"Guard failed: no '{field}' control on the Flow screen "
                                          "(see the controls list in state/flow_debug/)")
        return None
    current = _text(control)
    if re.search(value_rx, current, re.I):
        return current
    control.click()
    time.sleep(1.0)
    option = find(page, "classic_option", timeout=3, value=value_rx)
    if option is None:
        page.keyboard.press("Escape")
        abort(page, f"guard_{field}_option", f"Guard failed: no '{field}' option matching "
                                             f"{value_rx!r} (control shows {current!r})")
    option.click()
    time.sleep(1.0)
    control = find(page, "classic_control", timeout=3, name=name_rx) or control
    after = _text(control)
    if not re.search(value_rx, after, re.I) and not _checked(option):
        abort(page, f"guard_{field}_readback", f"Guard failed: '{field}' reads back {after!r}, "
                                               f"not {value_rx!r}")
    return after


def apply_settings_classic(page) -> dict:
    """Classic Flow settings, each read back: model, 9:16, 1 output, duration and (Omni)
    resolution. Duration/resolution change the cost, so for per-second models they must be
    confirmed on screen — otherwise nothing is generated."""
    settings_btn = find(page, "classic_settings_button", timeout=2)
    if settings_btn is not None:
        settings_btn.click()
        time.sleep(1.2)
    per_second = "credits_per_second" in config.FLOW_MODELS.get(config.FLOW_MODEL, {})
    n = config.FLOW_CLIP_DURATION
    res = {
        "model": _pick(page, "model", r"model|omni|veo", _model_regex(), True),
        "aspect": _pick(page, "aspect", r"aspect|9\s*:\s*16|16\s*:\s*9|portrait|landscape",
                        r"9\s*:\s*16|portrait", True),
        "outputs": _pick(page, "outputs", r"outputs?|per prompt|^\s*x\s*\d\s*$",
                         r"^\D*\b1\b(?!\d)|x\s*1\b", True),
        "duration": _pick(page, "duration", r"duration|length|^\s*\d+\s*s(ec(onds)?)?\s*$",
                          rf"(^|\D){n}\s*s(ec(onds)?)?\b", per_second),
        "resolution": (_pick(page, "resolution", r"resolution|quality|360p|720p",
                             re.escape(config.FLOW_GEN_RES), True)
                       if config.FLOW_MODEL == "omni_flash_1_2" else "720p (fixed)"),
    }
    page.keyboard.press("Escape")
    time.sleep(0.6)
    if find(page, "prompt_box", timeout=3) is None:
        abort(page, "guard_back_classic", "Could not get back to the Flow prompt box after settings")
    check_walls(page, "settings")
    log.info("Flow settings read back: %s", res)
    return res


def _settings(page, mode: str) -> dict:
    return apply_settings(page) if mode == "agent" else apply_settings_classic(page)


NEW_VIDEO_DL_JS = """(src) => {
  const v = Array.from(document.querySelectorAll('video')).find(x => (x.currentSrc || x.src) === src);
  if (!v) return false;
  v.scrollIntoView({block: 'center'});
  document.querySelectorAll('[data-kp-dl]').forEach(e => e.removeAttribute('data-kp-dl'));
  let el = v;
  for (let i = 0; i < 8 && el.parentElement; i++) {
    el = el.parentElement;
    const b = Array.from(el.querySelectorAll('button,[role=button]')).find(x =>
      /download/i.test((x.getAttribute('aria-label') || '') + ' ' + (x.innerText || '')));
    if (b) { b.setAttribute('data-kp-dl', '1'); return true; }
  }
  return false; }"""


def _wait_classic(page, before_srcs: set[str], scene: int) -> str:
    """Wait for exactly one new finished <video>; returns its src."""
    deadline = time.monotonic() + config.FLOW_RENDER_TIMEOUT + 120
    started, last_note = time.monotonic(), 0.0
    while time.monotonic() < deadline:
        check_walls(page, f"scene{scene}_render")
        if find(page, "generation_error", timeout=0):
            abort(page, f"scene{scene}_gen_error", f"Flow reported a generation error for scene "
                                                   f"{scene} — not retrying (credits)")
        new = [s for s in page.evaluate(VIDEO_SRCS_JS) if s not in before_srcs]
        if new:
            if len(set(new)) > 1:
                log.warning("Scene %d: %d new videos appeared — using the first", scene, len(set(new)))
            time.sleep(3.0)
            return new[0]
        if time.monotonic() - last_note > 30:
            log.info("Scene %d: waiting for Flow… (%.0fs)", scene, time.monotonic() - started)
            last_note = time.monotonic()
        time.sleep(3.0)
    abort(page, f"scene{scene}_timeout", f"Scene {scene}: no finished clip after "
                                         f"{config.FLOW_RENDER_TIMEOUT + 120:.0f}s — not retrying")
    return ""  # unreachable


def _download_classic(page, src: str, dest: Path, scene: int) -> Path:
    """Download the clip whose <video> has `src` (its own Download button, 1080p when offered)."""
    if not page.evaluate(NEW_VIDEO_DL_JS, src):
        abort(page, f"scene{scene}_no_download", f"Scene {scene}: no Download button next to the new "
              f"clip. It exists in Flow: download it there and save it as {dest}.")
    return _download(page, src, dest, scene, page.locator("[data-kp-dl='1']").first)


def retire_flow_clip(num: int, idx: int) -> None:
    """--visuals flow --regen-scene: move scene_<idx>.mp4 (+ .json) to replaced/ (never deleted)."""
    clip = config.flow_clip_path(num, idx)
    if not clip.exists():
        log.info("%s does not exist yet — it will simply be generated", clip.name)
        return
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = clip.parent / "replaced"
    dest.mkdir(exist_ok=True)
    for src in (clip, clip.with_suffix(".json")):
        if src.exists():
            os.replace(src, dest / f"{src.stem}_{stamp}{src.suffix}")
    log.info("Moved the old %s to %s — re-shooting only that scene", clip.name, dest)


def _prepare_beat(page, mode: str, beat: dict) -> tuple[dict, dict]:
    """Settings (read back) + prompt with linked character chips, for one beat. Aborts with a
    screenshot if any chip fails to link."""
    settings = _settings(page, mode)
    typed = compose_prompt(page, beat["flow_prompt"])
    chips = len(_prompt_chips(page))
    if chips < len(beat["characters"]):
        abort(page, f"scene{beat['scene']}_chips", f"Scene {beat['scene']}: only {chips} of "
              f"{len(beat['characters'])} character chips are linked in the prompt box — nothing "
              "was generated")
    return settings, typed


def flow_dry_run_beats(kural: dict, beats: dict) -> dict:
    """Open Flow, switch Agent off, set + read back settings, attach the chips and type the
    first beat's prompt; log the cost; save screenshots + the controls list. Never generates."""
    _require_enabled()
    check_disk()
    beat = beats["beats"][0]
    with FlowSession() as s:
        s.open_project()
        snap(s.page, f"dryrun_kural{kural['number']}_opened")
        ui_inventory(s.page, f"dryrun_kural{kural['number']}_opened")
        mode = detect_ui(s.page)
        report = {"kural": kural["number"], "flow_screen": mode, "model": config.FLOW_MODEL,
                  "resolution": config.FLOW_GEN_RES, "duration_s": config.FLOW_CLIP_DURATION,
                  "outputs": config.FLOW_OUTPUT_COUNT, "upscale_1080p": config.FLOW_UPSCALE_1080P,
                  "credits_per_clip": config.flow_clip_credits(), "scene": beat["scene"]}
        try:
            settings, typed = _prepare_beat(s.page, mode, beat)
            report.update(read_back=settings, characters_attached=typed["characters_attached"],
                          chips_linked=len(_prompt_chips(s.page)), typed=typed["typed"])
            log_cost(f"{beat['scene']} (DRY RUN — not clicking Generate)")
        finally:
            report["screenshot"] = str(snap(s.page, f"dryrun_kural{kural['number']}_scene{beat['scene']}"))
            report["controls"] = str(ui_inventory(s.page, f"dryrun_kural{kural['number']}_final"))
        print(json.dumps(report, ensure_ascii=False, indent=2))
        log.info("Flow dry run OK — Generate was NOT clicked (0 credits). Check the screenshot.")
        return report


def generate_beats(kural: dict, beats: dict, budget: dict, regen: int | None = None) -> list[int]:
    """Make assets/flow_clips/kural_<N>/scene_<idx>.mp4 for beats without a valid clip (or the
    one --regen-scene asked for). budget["left"] = Generate clicks still allowed."""
    _require_enabled()
    num = kural["number"]
    todo = [b for b in beats["beats"]
            if (regen is None or b["scene"] == regen)
            and not is_valid_clip(config.flow_clip_path(num, b["scene"]), config.FLOW_MIN_CLIP_BYTES)]
    if not todo:
        log.info("Flow: every clip is already saved for Kural %d — nothing to generate", num)
        return []
    if budget.get("left", 0) <= 0:
        log.warning("Flow: the clip budget for this run is used up")
        return []
    check_disk()
    wait_for_off_peak(False)  # no-op on Pro
    made = []
    with FlowSession() as s:
        s.open_project()
        mode = detect_ui(s.page)
        for i, beat in enumerate(todo):
            n = beat["scene"]
            if budget["left"] <= 0:
                log.warning("Flow: reached the clip limit — %d clip(s) left for the next run", len(todo) - i)
                break
            if i:
                time.sleep(random.uniform(3, 8))
            settings, typed = _prepare_beat(s.page, mode, beat)
            before_srcs = set(s.page.evaluate(VIDEO_SRCS_JS))
            before = (_tile_downloads(s.page), len(_visible(s.page, "approve_button")), _top_tile(s.page))
            key = "generate_button" if mode == "agent" else "classic_generate_button"
            button = find(s.page, key, timeout=5) or find(s.page, "generate_button", timeout=1)
            if button is None or not button.is_enabled():
                abort(s.page, f"scene{n}_no_generate", f"Scene {n}: the Generate button was not found/enabled")
            check_walls(s.page, f"scene{n}_pre")
            if len(_prompt_chips(s.page)) < len(beat["characters"]):
                abort(s.page, f"scene{n}_chips_lost", f"Scene {n}: a character chip came unlinked — "
                      "stopped before Generate (nothing spent)")
            log_cost(n)
            budget["left"] -= 1  # counted before the click: a click is a spend even if it fails
            button.click()  # exactly once — never retried
            log.info("Scene %d: prompt sent (%d clip(s) left in this run)", n, budget["left"])
            dest = config.flow_clip_path(num, n)
            if mode == "agent":
                src = _wait_for_result(s.page, before_srcs, before[0], before[1], n, before[2])
                _download(s.page, src, dest, n)
            else:
                src = _wait_classic(s.page, before_srcs, n)
                _download_classic(s.page, src, dest, n)
            dest.with_suffix(".json").write_text(json.dumps(
                {"prompt": typed["typed"], "tamil": beat["tamil"], "part": beat.get("part", ""),
                 "characters_attached": typed["characters_attached"], "model": config.FLOW_MODEL,
                 "resolution": config.FLOW_GEN_RES, "duration": config.FLOW_CLIP_DURATION,
                 "credits": config.flow_clip_credits(), "settings": settings,
                 "made": datetime.now().isoformat(timespec="seconds")}, ensure_ascii=False, indent=2),
                encoding="utf-8")
            log.info("Scene %d saved: %s (%.1fs)", n, dest, media_duration(dest))
            made.append(n)
    return made
