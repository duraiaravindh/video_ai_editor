"""Make the Flow clips for a Valluvar episode file (cast + fixed set + style + beats).

  python src\\valluvar_engine\\flow_run.py literature\\valluvar\\kural_1_valluvar_cine_flow.json --characters
  python src\\valluvar_engine\\flow_run.py literature\\valluvar\\kural_1_valluvar_cine_flow.json --scenes 1

Each beat's prompt = action + the fixed set + style + sound, so every clip describes the
same room, props and look. Spends credits: confirm the cost with the user first.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--characters", action="store_true", help="create missing cast portraits")
    ap.add_argument("--scenes", default="", help="comma list, e.g. 1 or 1,2,3")
    args = ap.parse_args()
    ep = json.loads(Path(args.episode).read_text(encoding="utf-8"))
    for k, v in ep.get("flow", {}).items():  # before config loads (.env never overrides these)
        os.environ[k] = str(v)
    sys.path.insert(0, str(ROOT / "src"))
    import config  # noqa: E402
    import flow_bot  # noqa: E402
    import story_bible  # noqa: E402

    story_bible.add_episode_characters(ep.get("cast", {}))
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)  # keep the PC awake
    except Exception:  # noqa: BLE001
        pass
    names = [c["flow_handle"].lstrip("@") for c in ep.get("cast", {}).values()]
    if args.characters:
        with flow_bot.FlowSession() as s:
            s.open_project()
            print("Created:", flow_bot.ensure_characters(s.page, names) or "none (all present)")
    if args.scenes:
        want = {int(x) for x in args.scenes.split(",")}
        beats = []
        for b in ep["beats"]:
            if b["scene"] in want:
                prompt = " ".join([b["action"], ep["set"], ep["style"], ep["sound"]])
                tags = set(re.findall(r"@[A-Za-z][A-Za-z0-9_]*", prompt))
                if tags != set(b["characters"]):
                    sys.exit(f"Scene {b['scene']}: prompt tags {sorted(tags)} do not match "
                             f"characters {b['characters']} — fix the episode file")
                beats.append({**b, "flow_prompt": prompt})
        cost = config.flow_clip_credits() * len(beats)
        print(f"{len(beats)} clip(s): {config.FLOW_MODEL} {config.FLOW_GEN_RES} "
              f"{config.FLOW_CLIP_DURATION}s = about {cost} credits")
        made = flow_bot.generate_beats({"number": ep["number"]}, {"beats": beats}, {"left": len(beats)})
        print("Made scenes:", made)


if __name__ == "__main__":
    main()
