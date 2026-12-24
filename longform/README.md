# Long-form literature videos

Long-form episodes live under `longform\<episode>\` and do not use the Shorts folders,
renderer, schedule state, or YouTube uploader. Each work has its own source script, visual
plan, scene artwork, audio cache, subtitles, and final video.

The first episode, `prayanigal_ep01`, is a 16:9 motion comic in the existing Kadhai Paalam
2D flat-vector style. Its source is `source_script.md`; the style and character continuity
are recorded in `visual_plan.json`.

From the project root:

```powershell
python longform\prayanigal_ep01\render.py --preflight
python longform\prayanigal_ep01\render.py --preview
python longform\prayanigal_ep01\render.py
```

The final MP4, English SRT, render receipt, and QC report are written to
`longform\prayanigal_ep01\rendered\`. The renderer does not upload or schedule videos.
