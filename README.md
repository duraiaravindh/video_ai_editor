# Thirukkural YouTube Shorts pipeline

Builds a 1080×1920 Tamil Short (28–34 s) for each Kural and uploads it to YouTube as **Unlisted**.

The format is **Kural first, then a tiny story in natural spoken Tamil** (பேச்சுத் தமிழ்), one Flow scene per part:

| Part | What the viewer sees and hears |
|---|---|
| `kural` (0–5 s) | The exact Kural as Line 1 / Line 2, in gold over a soft feathered scrim. The shot slowly pushes in from frame 1. |
| `hook_line` | One sharp everyday moment or question, straight in. |
| `story_beat` | 1–2 crisp lines naming Arun / Velu Thatha / Meera / Surya and a real moment. |
| `dialogue_line` | One **quoted** line from the mentor, warm and quotable. The music dips just before it. |
| `punchline` | 5–8 words leading back into the Kural, so replays loop. It lands in gold and holds to the end. |

**The script writer rejects a script and re-asks Gemini (up to 3 times) when:**
- it uses formal 3rd-person endings (இருந்தான், பேசினான், உணர்த்தினார், புரிந்துகொண்டான், ஆனான், என்றார், கொண்டார்);
- it uses heavy words (குப்பை, பேரறிவு, தூய நற்குணத்தைப், வாழ்வை பெறுவோம்);
- the dialogue line has no quoted words;
- the story doesn't name the character;
- the punchline repeats the story or the dialogue.

Older scripts (`story_setup` / `story_turn` / `closing_line`) still render. To give one the new style without spending credits, use `--rescript`.

Stories come from two files you can edit:

- `assets\themes\theme_bible.json`: 5 themes (`family_home`, `workplace_office`, `tea_stall_friends`, `daily_discipline`, `village_heritage`), each with a default setting, allowed characters, a BGM mood and a fallback B-roll folder.
- `assets\characters\character_bible.json`: VeluThatha, Arun, Meera and Surya, each with a Flow `@handle` and a short visual anchor that keeps them looking the same.

How each video is made:

1. Gemini picks a theme and 1–2 characters, writes the 4 spoken parts in natural spoken Tamil, and plans 5 scenes. Each scene has a narration part, characters, setting detail, action and camera move.
2. Python builds each scene's Flow prompt: `@handles + visual anchors + setting + room layout + props + action + camera + FLOW_STYLE_LOCK`.
   - **Continuity lock:** every scene of an episode carries the theme's `room_layout` (e.g. lattice window fixed on camera-left) and `anchor_props`, plus 1–2 episode `anchor_props` that Gemini picks. Windows and props don't flip or disappear.
   - Shots with people also get "mouth closed, silent expressive acting, subtle natural reactions, no talking, no lip movement" (`FLOW_SILENT_ACTING`).
3. The voice comes from the first of these that is available:
   - your own recording, if you added one;
   - **Gemini TTS** (default, `TTS_PROVIDER=gemini`, free tier, same `GEMINI_API_KEY`): two prebuilt voices, `Narrator` and the character who says the dialogue line (Velu Thatha = `GEMINI_TTS_THATHA_VOICE`). Who speaks and how goes in `speech_metadata`; the text is exactly the words heard. A `வேலு தாத்தா:` tag is never spoken and never shown in captions. Free tier = 3 requests a minute, so the 5 parts take about 2 minutes;
   - Azure AI Speech free F0 (`AZURE_SPEECH_KEY` + `AZURE_SPEECH_REGION`), if set;
   - edge-tts (`ta-IN-ValluvarNeural`, +5%) — offline/dev fallback.
   - If one fails, the whole voice moves to the next (never a mix). `assets\pronunciation_fixes.json` fixes words an engine misreads (e.g. edge read `முடியாதுப்பா` as "முடியாது பாரு").
   - **Check the voice first:** `python src\main.py --test-tts --kural 1` makes only `output\kural_1_tts_test.wav` (+ a `.txt` of exactly what was spoken). 0 Flow credits.
4. `--use-flow` makes the scene clips in Google Flow (see section 5). You can also drop clips there by hand.
   - **₹0 Free-tier hybrid (default, `FLOW_TIER=free`):** only scenes 2–4 are made in Flow — 3 × 8 s Veo 3.1 Lite 720p clips = 30 credits a Short. Scene 1 is the Thiruvalluvar sunburst still (`assets\opener\`) with a slow 1.00→1.07 push-in; scene 5 is a cropped frame from scene 4 with a gentle pull-back. Both cost 0 credits. Drop `scene1.png` / `scene5.png` in the Kural's folder to use your own still instead.
5. FFmpeg fits each scene clip to its narration beat (trim, or slow by up to 1.2× and hold the last frame), and strips Flow's own audio.
   - **Cuts:** crisp hard cuts 0.1 s before each new line, on sentence starts where possible. `TRANSITION_SECONDS=0.08` gives a tiny fade instead.
   - **Punch-ins (free multi-angle):** a story shot on screen longer than 3.5 s is split on a sentence or phrase beat into a wide half and a tight 1.12× punch-in, aimed at the eyes.
   - **Captions:** 2–4 word chunks, at most 2 lines, each line ≤ 760 px.
     - Widths are measured on the real font: Pillow, checked against libass for lines near the limit.
     - Captions appear 0.09 s before the words, and the word being spoken turns gold (#FFD54F).
     - **After writing, every caption, the Kural and the header are rendered alone through libass and their real pixel bounds are checked.** If anything spills out of the safe zone, the layout is tightened and rebuilt. The result goes in `temp\kural_N\caption_bounds.json` and the receipt.
   - **Safe zones (`SAFE_ZONE_MODE`):**
     - `both` (default): works on YouTube Shorts and Instagram Reels. Header at y ≥ 290, captions inside the central 1080×1440 band (MarginV 620).
     - `shorts`: MarginV 460, header at y ≥ 240.
   - **Kural card:** always Line 1 / Line 2, 60 pt shrinking to 50 pt to fit 860 px.
     - A very long line (Kural 2's first line is 1,054 px at 50 pt) is condensed to 94% and allowed down to 42 pt (`KURAL_HARD_MIN_FONT`) rather than split into 3 lines.
     - It wraps at a word boundary only if even that fails.
6. The audio mix is:
   - **the narration:** high-pass at 80 Hz, `loudnorm` to -14 LUFS, then a measured correction and a -1.5 dB limiter, so it really lands at -14 LUFS;
   - **optional BGM** (`assets\bgm\<theme audio_mood>.mp3`, else `flute_soft.mp3`): 0.13, dipping to 0.03 in the 0.5 s before the dialogue line, rising to 0.14 under the punchline, and fading out over the last 0.8 s;
   - an optional chime at 0.0 s and an optional soft whoosh where `story_beat` starts.
7. The YouTube Data API v3 uploads it, always sending `privacyStatus=unlisted`, `hasPaidProductPlacement=false` and `containsSyntheticMedia=true` explicitly. If `output\kural_N_thumb.jpg` exists it is set as the custom thumbnail after processing.
8. After each render, `output\kural_N_frames.jpg` is saved: a 4×2 grid of frames with the safe-zone guides drawn on (green = caption box, cyan = header line, yellow = Kural width, magenta = Reels band). Use it to check clipping and continuity in 3 seconds.

**Fixing a Short without starting over:**

| Command | What it does | Flow credits |
|---|---|---|
| `python src\main.py --dry-run --kural N --rerender` | Rebuilds captions and video from the saved voice and clips. | 0 |
| `python src\main.py --dry-run --kural N --rescript` | New spoken lines (current style) for the scenes already filmed, then a new voice, captions and video. The old script is kept as `script.before_rescript.json`. | 0 |
| `python src\main.py --kural N --regen-scene 2` | Re-shoots only scene 2 in Flow, then rebuilds. The old clip moves to `flow_override\kural_N\replaced\`; nothing is deleted. | 10 (Veo 3.1 Lite) |

A missing scene clip **stops that Kural** unless you add `--allow-broll-fallback`, so a Flow failure never quietly publishes generic footage.

## 1. One-time setup (Command Prompt)

```bat
cd /d "C:\Users\durai\OneDrive\Desktop\Personal\youtube\thirukkural_prod"
py -3 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m playwright install chromium
copy .env.example .env
notepad .env
```

Put `GEMINI_API_KEY` in `.env`. The program reads only `.env`, never `.env.example`.

Check FFmpeg (it must list `subtitles`, `zoompan` and `xfade`):

```bat
ffmpeg -hide_banner -filters | findstr /C:" subtitles " /C:" zoompan " /C:" xfade "
```

Assets:

| Path | What |
|---|---|
| `assets\fonts\NotoSansTamil-Bold.ttf` | Included (SIL OFL). |
| `assets\flow_override\kural_<N>\scene1.mp4` … `scene5.mp4` | Google Flow clips, one per story scene (made by `--use-flow` or added by hand). Required unless `--allow-broll-fallback`. |
| `assets\broll_library\morning\`, `work_study\`, `city_life\`, `calm\` | Opt-in fallback only (`--allow-broll-fallback`): vertical clips or images, picked per scene from its `fallback_broll_category`; recently used files go to the back of the queue. |
| `assets\voice_override\kural_<N>.wav` (or `.mp3`/`.m4a`) | Optional: your own phone recording. It replaces edge-tts (see below). |
| `assets\bgm\<audio_mood>.mp3`, `flute_soft.mp3` | Optional royalty-free music. A theme's `audio_mood` file (e.g. `warm_flute.mp3`, `street_evening.mp3`) is used first, then `flute_soft.mp3`. If neither exists, the video is clean voice only. |
| `assets\sfx\kural_chime.mp3` | Optional short chime at 0.0 s. The voice starts 0.3 s later. |
| `assets\sfx\whoosh_soft.mp3` | Optional soft whoosh (under 1 s), played on each cut between story parts. Skipped if missing. |

With `--allow-broll-fallback` and an empty B-roll library, missing scenes fall back to stills:
Pollinations first (only if `USE_POLLINATIONS_FALLBACK=true`), then Pexels (if `PEXELS_API_KEY` is set), then plain colour cards.
Pollinations stills are clean modern minimalist scenes with no people and no text.

### Recording your own voice

1. After the script step, the exact lines to read are written to `assets\voice_override\kural_<N>_script.txt`.
2. Read it top to bottom (about 30 seconds). It has tone cues like `[warm smile]` and `[quiet drop]`, and pause cues like `[pause 0.5s]` and `[pause 1s]`. The 1-second pauses between parts are how the pipeline finds each part.
3. Save the recording as `assets\voice_override\kural_<N>.wav` (or `.mp3`/`.m4a`) and re-run the same command.

The pipeline detects the new recording and cleans it up: high-pass, noise reduction, silence trim and loudness normalisation.
It then lines the captions up with your pauses and re-renders.
In a noisy room, set `VOICE_SILENCE_DB=-30` in `.env`.

### Voice providers (all free)

1. Default `TTS_PROVIDER=gemini`. Pick voices with `GEMINI_TTS_NARRATOR_VOICE` and `GEMINI_TTS_THATHA_VOICE` (any of the 30 prebuilt voices).
2. Optional Azure free F0: `AZURE_SPEECH_KEY` and `AZURE_SPEECH_REGION` (0.5M characters a month free).
3. Your own recording still wins.
4. Switching provider re-makes the voice on the next run. It doesn't touch the Flow clips.

## 2. Dry-run test (no upload)

```bat
python src\main.py --dry-run --kural 1
```

Then watch `output\kural_1.mp4`. Check the Tamil letter shaping, the caption position and the music volume.
To tune, set `BGM_VOLUME=0.10` in `.env`, or `TTS_RATE=-5%` for slower narration.

Re-running resumes from the last good step. To start a Kural from scratch:

```bat
python src\main.py --reset --kural 1
```

## 3. YouTube upload setup

1. In Google Cloud Console, create a project and enable **YouTube Data API v3**.
2. On the **OAuth consent screen**, choose External and add your Google account as a test user.
   Then set **Publishing status → In production**. Otherwise the token expires every 7 days and scheduled runs fail.
   An unverified app is fine for personal use; you just click through a warning.
3. Under **Credentials**, create an OAuth client ID of type **Desktop app**.
   Download the JSON and save it as `client_secrets.json` in this folder.
4. Authorise once. This opens the browser and saves `token.json`:

   ```bat
   python src\main.py --auth
   ```

5. Upload the next pending Kural:

   ```bat
   python src\main.py
   ```

For the remaining Athigaram 1 motion Shorts, first preview the batch (Kurals 1–2 are skipped):

```bat
python src\main.py --plan-motion-batch
```

For a single Unlisted pilot upload, for example Kural 3:

```bat
python src\main.py --upload-motion-kural 3
```

The pilot uses the title, English description and hashtags from `output\kural_3_motion_social.txt`.
It does not schedule a public release.

After confirming the listed release times, upload and schedule the batch:

```bat
python src\main.py --upload-motion-batch
```

The eight videos are scheduled evenly from 11:00 AM to 5:00 PM Asia/Kolkata, on a release day
at least 24 hours after the upload run. They stay private until YouTube publishes them. Each upload
is recorded in `state\motion_uploads.json`; rerunning skips videos already queued.

> **Note:** YouTube locks videos uploaded by an API project that has not passed its audit to **Private**.
> Until your project passes the YouTube API Services audit, uploads appear as "Private (locked)" and you can't make them Unlisted.

## 4. Windows Task Scheduler (daily at 07:00)

```bat
schtasks /Create /TN "Thirukkural Shorts" /TR "\"C:\Users\durai\OneDrive\Desktop\Personal\youtube\thirukkural_prod\run_pipeline.bat\"" /SC DAILY /ST 07:00 /F
schtasks /Run /TN "Thirukkural Shorts"
schtasks /Query /TN "Thirukkural Shorts" /V /FO LIST
```

In the Task Scheduler GUI (task → Properties):

- On the **Settings** tab, tick *Run task as soon as possible after a scheduled start is missed*.
- To post two a day, add `--count 2` to the action's arguments.

Logs are written to `state\pipeline.log`. Exit code 0 means OK or nothing to do; 1 means a Kural failed.

### Weekly batch + daily upload (recommended with Flow)

Making clips (needs Chrome, costs credits) and uploading (hands-free) are separate jobs:

1. **Once a week, at the computer:** `python src\main.py --prepare 7`
   - For the next 7 Kurals it makes the script, voice and 5 Flow clips, then renders the video. Nothing is uploaded.
   - Watch the Chrome window.
   - Cost: about 7 × 90 = 630 credits. `MAX_FLOW_CLIPS_PER_BATCH` (default 25) caps one batch, so raise it in `.env` for 7.
   - Kurals already prepared are skipped. If it stops halfway, run it again and it resumes.
2. **Every day, scheduled:** `run_pipeline.bat`
   - It uploads only Kurals whose 5 clips are ready. It never opens Flow.
   - If none are ready, it logs "no prepared Kural is waiting (run --prepare N)" and exits OK.

Each rendered video gets a **receipt**, `output\kural_N.json`. It records the spoken script, theme and cast, and for every scene the clip file, its md5, the Flow prompt and the model. The video ID is added after upload.

## 5. Google Flow scene clips

`src\flow_bot.py` drives Google Flow in a **visible Chrome window** that uses its own profile in `state\chrome_profile\`.
It never uses your everyday Chrome profile.

```bat
rem 1. Sign in yourself (2FA / CAPTCHA included). Create a Flow project and add the characters
rem    (@VeluThatha, @Arun, @Meera, @Surya) there. Copy the project URL into .env as
rem    FLOW_PROJECT_URL, then close that Chrome window.
python src\main.py --flow-login

rem    Paste-ready descriptions for creating the 4 characters (Characters -> New character,
rem    paste, Format, generate, rename to the exact name without @, Done):
python src\main.py --flow-characters

rem 2. Check the settings guards and type scene 1's prompt. Generate is NOT clicked.
rem    A screenshot is saved in state\flow_debug\.
python src\main.py --flow-dry-run --kural 2

rem 3. Generate the missing scenes, render, no upload.
python src\main.py --dry-run --use-flow --kural 2
```

Safety rules:

- Flow is now a chat-style assistant. Before each scene the bot opens **Agent settings** and makes sure of two things, reading each back and aborting if it can't confirm them:
  - "Confirm before generating" is **Always**;
  - **Video defaults** are `FLOW_MODEL` (`veo_3_1_lite` default — 10 credits a 720p clip, 8 s with character references; or `omni_flash_720` 3 credits/s, `omni_flash_360` 1 credit/s, max 10 s on Free), **9:16** and **x1**.
- Flow has no duration control: the prompt asks for a `FLOW_CLIP_DURATION`-second clip, and the downloaded clip's length is checked.
- It clicks **Start generation** once. When the assistant asks permission, it approves once, with a screenshot, and refuses if more than one video is planned. With `FLOW_AUTO_APPROVE=false` you click the approval yourself.
- It aborts with a screenshot in `state\flow_debug\` on a sign-in wall, CAPTCHA / "verify it's you", a low-credit message, a generation error or a 4-minute timeout. **Generate is never retried.**
- On Free, `MAX_FLOW_CLIPS_PER_RUN` and `MAX_FLOW_CLIPS_PER_BATCH` default to 3 (one Short, 30 credits — leaves 20 of the 50 daily credits for 2 redos) and can never go above 5.
- **Peak hours:** between 19:30 and 22:30 IST, Free video generation may pause. The run warns and waits until 22:30; add `--force-peak` to go ahead anyway.
  - Scenes with a valid clip (over 100 KB, passes ffprobe) are skipped.
  - There are random 3–8 s pauses between scenes.
- Characters are attached with **+ → Characters → search → click the character**. If any `@Character` doesn't attach as a linked chip, the scene is **aborted before Generate** (`FLOW_REQUIRE_CHIPS=true`) — plain-text names are never sent. Enter is never pressed in the prompt box.
- Flow upscaling is off on Free (`FLOW_UPSCALE_1080P=false`): FFmpeg scales the native 720p clip to 1080×1920.

### Flow version of a Kural Short (`--visuals flow`, Google AI Pro)

Makes `output\kural_<N>_flow_test.mp4` next to the cartoon Short. It reuses that Kural's finished Tamil voice and captions (no new voice requests), and it never touches `assets\flow_override\` or `output\kural_<N>.mp4`.

```bat
rem 1. 0 credits: prints the Tamil line <-> English Flow prompt table (also saved as
rem    output\kural_1_flow_beats.txt), opens Flow, switches the Agent off, sets and reads back
rem    model / 9:16 / 1 output / 8 s / 360p, attaches @VeluThatha and @Arun as chips, types the
rem    first prompt and logs the cost. Generate is NOT clicked. Screenshots + a list of the
rem    page's controls go to state\flow_debug\.
python src\main.py --flow-dry-run --kural 1

rem 2. Only after you've checked step 1: 3 clips x 8 s x 1 credit = about 24 credits
python src\main.py --visuals flow --kural 1 --max-clips 3

rem    Or start with ONE clip (8 credits): output\kural_1_flow_preview.mp4 shows it inside the
rem    real Short, with the cartoon clips standing in for the clips not made yet. The same
rem    command with --max-clips 2 then makes the rest (saved clips are kept).
python src\main.py --visuals flow --kural 1 --max-clips 1

rem    Re-shoot just one clip (scene 2, 3 or 4; the old one goes to a replaced\ folder):
python src\main.py --visuals flow --kural 1 --regen-scene 3
rem    New English prompts from Gemini (one free text request):
python src\main.py --flow-dry-run --kural 1 --rebeat
```

- **Pictures:** scene 1 is the 0-credit opener still. Scenes 2–4 are Flow clips (Omni 1.2 Flash, 360p, 8 s, downloaded as the free 1080p upscale), each cut on a caption beat into a wide shot and a 1.12× punch-in. Scene 5 is a still from scene 4.
- **Prompts:** Gemini writes each beat's framing, emotion and action in English. The code adds the theme's fixed room layout and props, `FLOW_PALETTE`, the style lock and the silent-acting line ("mouth closed … no on-screen text or subtitles").
- **Opener:** pauses in the Kural reading are shortened and the reading may be up to 10% faster, so the hook comes sooner (Kural 1: 7.8 s → 6.1 s).

### Kadhai Paalam modern Short (Kural 1: `literature\valluvar\kural_1_modern.json`)

A hand-written episode (no Gemini rewrite): the Kural over the first 4 s of the Thiruvalluvar
clip (reused, 0 credits), then Arun and Velu Thatha in three silent Flow clips, two voices
(Narrator + Velu Thatha), four gold pop-up words (நான் தான்? · பேசிக் · அ · யார்?) with a soft hit
each, and a comment-question ending. Work id 3002; files are named `kural_1_modern_*`.

```bat
rem 0 credits: the whole Short with the old cartoon clips standing in for the Flow clips
python src\main.py --visuals flow --lit literature/valluvar/kural_1_modern.json --max-clips 0
rem 0 credits: Flow test (types the first prompt, attaches @Arun, never clicks Generate)
python src\main.py --flow-dry-run --lit literature/valluvar/kural_1_modern.json
rem 24 credits (3 clips x 8): makes the clips and output\kural_1_modern_flow.mp4
python src\main.py --visuals flow --lit literature/valluvar/kural_1_modern.json --max-clips 3
```

Episode-file options used here: `speakers` (who voices each line, so quote marks inside a
line are never mistaken for a character), `flow_beats` (the English Flow scenes, written by
hand), `opener` `{"clip", "max_seconds"}`, `opener_target` / `opener_max_tempo`,
`headline_pops` + `headline_style` (`y`, `size`), `placeholder_from`, `output_name`.
`--max-clips 0` always renders a 0-credit preview. `SCRIPT_ARC=modern` (default) makes
new Gemini scripts follow the same arc: hook question, modern analogy, Velu Thatha's line,
a comment-trigger close. Lecture Tamil (நண்பர்களே, தெரியுமா?, மறவாதீர்கள் …) is rejected.
- **Cost check:** Flow's Agent says how many credits a clip will cost before it spends anything. The bot approves only if that's at most `FLOW_MAX_CREDITS_PER_CLIP` (default 8: Omni 360p, 8 s). Otherwise it clicks Reject and stops, so nothing is spent. On Dec 19 Flow made 720p clips at 3 credits/s (18 credits for 6 s).
- **Safety:** stops if C: has under 15 GB free. Every clip is capped at 10 s, and the model, resolution, length and estimated credits are logged before each Generate click. Clips already saved in `assets\flow_clips\kural_<N>\scene_<n>.mp4` are skipped. Bulky temporary files are deleted after the render.

**Flow's page changes often, and the locators are not verified against your account.**
If a guard can't find a control:

1. Run `python src\main.py --flow-inspect` (Playwright inspector, "Pick locator").
2. Put the fixed locator in `flow_selectors.json` in the project folder, e.g. `{"generate_button": [["role", "button", "^create$"]]}`.

Automating a Google product may go against its terms; use it on your own account at your own risk, and keep the run visible.

## 6. Motion-graphics Shorts (`--visuals motion`, ₹0, no Flow credits)

A 2D flat-vector Kadhai Paalam Short drawn entirely in code (HTML/SVG in the Playwright browser
you already have → FFmpeg). The cartoon (Anidoodle) and Flow Shorts are untouched.

**5 acts:** hook in the story room → page-swipe to the parchment Kural card (line-by-line
chant) → the modern story (virtual camera with close-ups, cuts, bubbles, calendar countdown,
day/night/storm moods) → word-by-word decode (each word lights up inside the pinned Kural) →
lamp outro with a punchline and one comment question.

**Episodes so far**

| Kural | Script | Story module (its scenes) |
|---|---|---|
| 1 அகர முதல | `motion\kural_1.json` | `first_help`: award, thatha, flashback (sepia), call |
| 2 கற்றதனால் | `motion\kural_2.json` | `wisdom`: science fair, temple lamp, prayer, humble study |
| 3 மலர்மிசை | `motion\kural_3.json` | `lotus`: night pond, rising bud, bloom, sunlight |
| 4 வேண்டுதல் | `motion\kural_4.json` | `equanimity`: close match, impartial referee, calm practice |
| 5 இருள்சேர் | `motion\kural_5.json` | `honest_trade`: grocery mistake, honest choice, returned change |
| 6 பொறிவாயில் | `motion\kural_6.json` | `five_senses`: lost wallet, temptation, conscience, return |
| 7 தனக்குவமை | `motion\kural_7.json` | `quiet_mind`: hospital wait, worry, prayer, hope |
| 8 அறவாழி | `motion\kural_8.json` | `virtue_path`: collapsed ridge, rope bridge, safe crossing |
| 9 கோளில் | `motion\kural_9.json` | `harmony`: school ensemble, refusal, discord, harmony |
| 10 பிறவிப் | `motion\kural_10.json` | `birth_ocean`: lost boat, storm, lighthouse, shore |
| 11–30 | `motion\kural_11.json`–`kural_30.json` | `chapter_vignettes`: a distinct setting, protagonist design, palette, camera framing, scene labels and animated effect for each Kural |
| 605 மடியின்மை | `motion\kural_605.json` | `procrastination`: day, night, forget, storm, meera |

**Make an episode**

1. Copy an episode script to `motion\kural_<N>.json` and edit it: the Kural text, the
   spoken lines (`ta`, with `en` translations), each story line's `scene` and its cues
   (`bubble`, `question`, `sparkle`, plus the story module's own, such as `confetti`,
   `rejects` or `lens`). A cue's `at` must be a word of that line. Put ` | ` in a long line
   (in both `ta` and `en`) to split its caption in two. `"hold_after": 0.8` on a segment adds
   a silent beat after it, with no new voice requests.
   - `"story"` names the story module in `src\motion_engine\stories\`. Reuse one whose
     scenes fit, or add a new module for new sets and characters. The card, decode, outro,
     camera, captions, bubbles and sounds are shared by every episode.
   - `"visual_profile"` configures a chapter vignette's setting, character appearance, palette,
     camera, moods and effect. For Kurals 11–30, `tools\generate_motion_chapters_2_3.py`
     validates that settings, effects, names and character appearances are not reused.
   - **Athigaram (chapter), required in every episode.** Set `kural.chapter` (the athigaram
     name) and optionally `kural.chapter_number` (worked out from the Kural number if left
     out: Kurals 1–10 are athigaram 1, 601–610 are 61). The kural segment must have a
     `"role": "chapter"` line right after the announce, in which Thatha says it, for example
     `"அதிகாரம் ஒன்று, கடவுள் வாழ்த்து."`. The build stops with a message if it is missing.
     The athigaram is then shown on the card chip, on the red ribbon while it is spoken,
     and in the outro.
2. Quick look, no video (about 5 seconds once the voice exists):
   ```
   python src\main.py --visuals motion --kural <N> --preview
   ```
   → `output\kural_<N>_motion_frames_preview.jpg` (8 frames, one per act/scene).
3. Full video (about 6 minutes):
   ```
   python src\main.py --visuals motion --kural <N>
   ```
   → `output\<output_name>.mp4`, `..._frames.jpg`, `..._qc.txt` and a receipt `.json`.
4. Watch and listen before uploading anything.

**Good to know**

- The voice is made once (about 5 Gemini TTS requests) and kept in `temp\motion_<N>\`.
  Changing cues, scenes or the drawing code reuses it (no new requests); changing spoken
  text re-makes only the changed part.
- If the main TTS models are used up for the day, the backup models are used automatically
  (older models get the classic multi-speaker prompt).
- The silent render and the temporary mixes are deleted after each build. Only the voice
  cache stays.
- A run that was stopped half-way no longer blocks the next one: its lock is removed
  automatically once that process has ended.
- Checks after every build: 1080×1920 at 30 fps, BT.709 tags, −14 LUFS, true peak, and no
  frozen stretches.

## How it behaves

- **State:** `state\progress.json` records each Kural's stage: `pending → script_ok → audio_ok → visuals_ok → rendered_ok → uploaded`.
  - If a step fails, the Kural is marked `failed` with the step and error, and the next run resumes from that step.
  - Kurals that have failed 3 times are skipped in auto mode (`--kural N` still forces one).
- **Lock:** `state\run.lock` stops runs from overlapping. A lock older than 3 h is treated as left over from a crash and removed.
- **Retries:** Gemini, edge-tts, image fetches and the upload retry with waits of 10 s, 30 s and 60 s.
  - Gemini switches to `GEMINI_FALLBACK_MODEL` on 429 or 404.
  - Pollinations without a key allows one image per 45 s. The pipeline waits for that; a free key from enter.pollinations.ai makes it much faster.
- **Script rules:** Gemini gets the script back with the exact problem (up to 3 times) when it has:
  - textbook or slogan phrasing (e.g. "…வாழ்வை பெறுவோம்", moral "-வோம்" endings, greetings);
  - English loanwords in Tamil script (ஆபீஸ், டென்ஷன், டைம்…);
  - wrong lengths, a theme/cast outside the bibles, or scenes that don't cover the 4 parts in order.
- **Length guard (edge-tts):** if the narration is over 38 s, it is re-voiced slightly faster. If it is still too long (or under 30 s), the script is regenerated with a "make it shorter/longer" note (up to 2 times).
- **Redo detection:** adding a voice recording, Flow clips or B-roll files makes the next run redo the affected steps automatically.
  Scripts saved in the old hook/meaning format are regenerated.
- **Flow safety:** see section 5.
- **Fresh B-roll (fallback only):** `state\progress.json` keeps the last 60 library picks (`_broll_recent`), so consecutive Shorts don't reuse the same shots.
- **Sanity check before upload:** 1080×1920, has an audio stream, and 20–59 s long.
- **Quality report (after every new render):** `output\<video>_qc.txt` checks size, frame rate, colour tags, loudness (−15…−13 LUFS), true peak (≤ −0.9 dB) and frozen stretches. Warnings only; run it alone with `python src\qc.py output\kural_1.mp4`.
- **Exact word timing:** the gold "now speaking" word follows the voice word by word. A free local Whisper model (in `%USERPROFILE%\.video-skill`) listens once per new voice and saves the timing in `timings.json`. If it isn't installed, captions are spread by length as before (`WORD_ALIGN=false` turns it off).
- **Headline word:** the script's `headline` (one word from the hook, e.g. `"கற்பு"`) slams in big and gold as it is spoken, with a soft impact sound. Gemini picks it for new Kural scripts; literature episodes set it by hand. `HEADLINE=false` turns it off.
- **Glow overlays:** a gold light leak on the cut into the hook and sparkles (with a shimmer sound) on the punchline. They are made once with `python tools\make_fx.py` and `python tools\make_sounds.py fx`. A script can list its own (`"fx": [{"file": "sparkles_gold", "at": "story_beat"}]`, or `[]` for none); `FX_OVERLAYS=false` turns them off.

## Dataset

`thirukkural.json` holds a list of objects with `number, chapter, line1, line2, meaning`, plus optional `section` and `translation`.
Common public 1330-Kural datasets work as-is: `Number`, `Line1`, `Line2` and `mv` are also accepted.

## Tip

This folder is inside OneDrive, so every render and temp file gets synced.
Move the project to a folder outside OneDrive (e.g. `C:\thirukkural_prod`), or exclude `temp`, `output` and `.venv` from sync.
