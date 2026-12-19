# Anidoodle scenes (cartoon clips for the Shorts)

The cartoon scene code made for this channel. These files run inside the Anidoodle engine
(not included here): copy `src/` over the engine's `src/` folder, then from the engine folder:

    node tools/still.mjs silambu1 --frames 150,450 --out "out/silambu1/{frame}.png"
    node tools/render.mjs silambu1 --workers 4 --out out/silambu1.mp4

| Film | What it is |
|---|---|
| `tamilKural1` | Thirukkural 1, marker-comic style (5 scene clips) |
| `tamilKural2`, `tamilKural2Anim` | Thirukkural 2, storybook style (Velu Thatha and Arun) |
| `tamilStyles` | the cast in marker / pencil / woodcut styles |
| `valluvar` | Thiruvalluvar portrait in four styles |
| `silambu1` | Silappatikaram Short 1, the Prologue, ancient mural style |

Characters: `characters/tamil` (Velu Thatha, Arun), `characters/valluvar` (seated ascetic,
also used for Ilango Adigal, Sathanar and the hill men).

Each film's 5 scenes are 8-10 s each; cut them into `assets/flow_override/kural_<N>/scene1..5.mp4`.
