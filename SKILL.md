---
name: cinema-clip-editing
description: >-
  End-to-end publication-grade workflow for editing narrative movie clips (e.g., 2–5 min 16:9 widescreen cinema edits for Douyin/Bilibili/YouTube) using FFmpeg, Python, PIL, and scipy. Covers context-safe audio/frame probing, data-driven timeline assembly with cinema breathing gaps, native 2.35:1 letterbox layout with minimalist top chapter progress bar and single-line bottom bilingual subtitles, phase-locked real-BGM scoring and audio mastering, mandatory cut-by-cut audio/visual QA, mobile direct-link delivery, and Douyin publishing guidance. Use whenever the user asks to edit, cut, re-score, subtitle, polish, or publish a movie scene or narrative film clip.
---

# Cinema Clip Editing Workflow

A repeatable, data-driven pipeline for turning 4K/1080p film scenes into cinema-grade 16:9 narrative edits (`1920×1080` with native `1920×816` 2.35:1 picture, minimalist top chapter progress bar, single-line bottom bilingual subtitles, and phase-locked real BGM).

For complete code skeletons (Step 1 parallel clip extraction, Step 2 PIL/ASS progress bar & subtitles, Step 3 multi-layer BGM mastering), read [pipeline_templates.md](./references/pipeline_templates.md).

---

## Core Guardrails (Always Enforce)

1. **Protect Context Window (Anti-EOF)**: Never `read_file` long raw 4K/1080p video streams directly—heavy video frames bloat context and trigger `unexpected EOF` stream failures. Instead, use [probe_media.py](./scripts/probe_media.py) to extract short 16 kHz mono `.wav` clips (10–40s) and compact contact sheets (`tile=4x4` / `5x5`).
2. **Windows Python & FFmpeg**: Never invoke bare `python` on Windows (Store stub risk). Use the resolved Python 3.11 interpreter (or check via `py -3`) and `imageio_ffmpeg.get_ffmpeg_exe()`.
3. **Never Fabricate Synths for Film Score**: Never use Python sine-wave/numpy synthesized strings—they sound like buzzing electronic organs and clash with film audio. Always use real music (user-supplied track, platform official library, or verified CC0/public-domain acoustic recordings). Never scrape copyrighted commercial tracks without authorization.
4. **Zero Generational Video Loss**: Keep video rendering (Step 2) separate from BGM mixing (Step 3). When iterating on BGM, always remux with `-c:v copy` (takes ~12s, zero quality loss).
5. **Single Source of Truth (`timeline_meta.json`)**: After extracting clips, probe the *actual* encoded duration of every segment and write `timeline_meta.json`. Compute all chapter boundaries, subtitle absolute timestamps (`s_abs(seg, src_t)`), flashback overlays, and BGM cue anchors from `timeline_meta.json`—never manually offset timestamps by hand.

---

## Step-by-Step Procedure

### Phase 1 — Narrative Plan & Precision Probing

1. **Lock Story Arc & Chapter Labels**:
   - Confirm 4–5 narrative beats and minimalist pure-text labels (e.g., `引子 | 宣判 | 神迹 | 劫案 | 牧羊人`). **Avoid** PPT-style Chinese numerals (`序/壹/贰/叁/肆`) and permanent giant titles.
   - Do not cut mid-confrontation or mid-emotion: keep resolution beats (e.g., calming down a standoff, completing an argument) so scene transitions feel earned.
2. **Probe Cut Points & Seamless Splices**:
   - Use [probe_media.py](./scripts/probe_media.py) `rms` mode to inspect 0.1s dB envelopes around every candidate cut so no word or stray inhale gasp is sliced mid-syllable.
   - When joining two clips from the same source file, run `probe_media.py sync` (sample-level audio cross-correlation) to find the exact `0.0000s` splice point, and disable `afade` on both touching edges for an invisible continuous cut.
   - Listen to candidate cut audio (`read_file` on short `.wav`) and inspect low-res contact sheets before writing build scripts.

### Phase 2 — Parallel Clip Extraction & Cinema Breathing Gaps (`step1_clips.py`)

1. **Preserve Native Widescreen**: Crop 4K `3840×2160` letterbox via `crop=3840:1632:0:264` (or dynamic `crop=iw:round(iw*816/1920):0:round((ih-iw*816/1920)/2)`), scale to `1920:816:flags=lanczos`, `setsar=1`, `fps=24`, lossless `pcm_s16le` `48000 Hz` stereo.
2. **Insert Intentional Black Breathing Gaps** (never hard-cut disparate locations `<0.3s` apart):
   - **Cold open → main flashback / cross-location chapter shift**: `0.45–0.55s` video fade-out + **`0.75–0.90s` pure black silence gap** + `0.30–0.35s` fade-in (and give `0.3–0.5s` silent visual lead-in before first line).
   - **Gunshots/action → sudden twist or quiet reveal**: `0.25s` fade-out + **`0.45–0.55s` black breathing gap**.
   - **Time-skip within same location**: `0.25–0.45s` fade-out + **`0.45–0.55s` black gap** + `0.15–0.35s` fade-in.
   - **Continuous dialogue**: Keep unbroken whenever possible; avoid machine-gun `<0.1s` jump cuts.
3. **Parallel Execution**: Use `ThreadPoolExecutor(max_workers=6)` and reuse unchanged `.mkv` clips across iterations.
4. **Emit `timeline_meta.json`, `base_1920x816.mkv`, and `dialogue_raw.wav`**: Always probe actual encoded durations after encoding so zero frame-rounding drift accumulates.

### Phase 3 — 16:9 Cinema Layout, Top Progress Bar & Bilingual Subtitles (`step2_final.py`)

1. **Canvas Geometry (`1920×1080`)**:
   - Active film centered at `y = 132`, height `816` (`132px` top matte + `132px` bottom matte), subtle `1px` champagne-gold frame hairlines at `y = 131` and `y = 948`, background RGB `(7, 7, 9)`.
   - Top bar (`y = 84`, `h = 5`, `x = 120..1800`, `14px` chapter gaps): segment widths roughly proportional to real chapter duration; piecewise-linear FFmpeg `x_expr` moves the unfilled cover and glowing playhead dot so each chapter fills `0% -> 100%` on exact switch timestamps (`mid-black-gap`).
   - Full-screen pure-black serif End Card (`2.4s`) overlays `0:0` at `ENDCARD_T` so the top progress bar cleanly disappears on the closing card.
2. **Single-Line Bottom Bilingual Subtitles**:
   - Place strictly inside the bottom matte (`ZH` `Noto Sans SC` 44–46px @ `y=960`, `EN` `Georgia` italic 22px @ `y=1024`), gold accent (`ZH_GOLD`) on key thematic lines, `fad(90,90)`.
   - Express every subtitle as `(seg_name, src_t0, src_t1, zh, en, gold)` converted via `s_abs(seg, src_t)` using `timeline_meta.json`.
   - Soften extreme profanity in Chinese text to reduce platform moderation risk while keeping spoken tone authentic.
3. **Avoid `-shortest` Truncation Trap**: Always feed the freshly generated `dialogue_raw.wav` (not an older cached master audio) as temporary audio input in Step 2.

### Phase 4 — Phase-Locked Real-BGM Scoring & Mastering (`step3_audio_mix.py`)

1. **Full Track Audit First**: Listen to the entire user-supplied BGM track (`read_file`) and run `probe_media.py beats` to map:
   - Exact BPM & 4-bar chord cycle period;
   - Quiet/drum-free intros, breakdowns, and solo instrument outros;
   - Exact climax Drop timestamp (plus any built-in pre-drop breath);
   - Any DJ vocal tags/watermarks to explicitly skip.
2. **Multi-Layer Emotional Hierarchy**:
   - **Narrative / dialogue-heavy early acts**: Use subdued, low-passed (`1500–1800 Hz`) piano or drum-free strings at restrained gain (`0.22–0.36`) so the film never feels hollow/dry while dialogue retains full authority.
   - **Action / gunshot peaks**: Cut BGM cleanly right on first gunshot (`0.65s` fade-out) and leave 10–15s of raw film sound for maximum visceral punch.
   - **Mid-film emotional turn**: Use drum-free sacred piano/strings that gently swell on the emotional peak and fade out completely during the chapter black gap.
   - **Final climax sequence**: Anchor backward from the thematic peak line so the track's pre-drop breath lands in the dialogue pause and **Drop 1 explodes dead-on the climax line**; splice musical sections strictly on 4-bar downbeats with equal-power crossfades (`cos`/`sin`).
   - **Intimate whisper & resolution**: Drop to hushed chord decay/solo piano under the vulnerable closing line, then release sidechain ducking so the solo outro instrument blooms over the exit & End Card.
3. **Broadcast/Mobile Audio Polish**:
   - Dialogue: `highpass=f=65`, `acompressor=threshold=-20dB:ratio=3.0:attack=8:release=150:makeup=3.2dB`, `equalizer=f=2800:width_type=q:width=1.4:g=1.5`, `alimiter=limit=0.92`.
   - BGM: vocal-pocket dip `equalizer=f=1900:width_type=q:width=1.0:g=-2.2` + slow-release sidechain ducking (`1.4 Hz` lowpass envelope, min gain `0.64` — zero pumping!).
   - Master: `loudnorm=I=-14:TP=-1.5:LRA=11` (`-1.5 dBTP`), remux with `-c:v copy -c:a aac -b:a 256k -movflags +faststart`.

### Phase 5 — Mandatory Cut-by-Cut QA Verification

Never deliver without verifying both audio and visuals:
1. **Cut-by-Cut Audio Reel**: Run `probe_media.py audit-reel` around **every** scene transition, splice, BGM entry, and climax Drop. Listen to the reel via `read_file` to catch half-word cuts, rushed gaps, audio overlaps, or off-beat splices.
2. **Visual & Subtitle Frame Grid**: Generate an 8-frame QA grid across all chapters + End Card (and a 2 fps `4x5` grid for any rapid back-and-forth dialogue) and inspect via `read_file` to confirm shot-locked subtitle timing, clean framing, and progress bar sync.

### Phase 6 — Delivery & Platform Publishing

1. **Mobile Delivery (Away from PC)**: If the user explicitly approves temporary public transfer, upload the MP4 via `curl.exe -F "reqtype=fileupload" -F "time=24h" -F "fileToUpload=@<path>" https://litterbox.catbox.moe/resources/internals/api.php` (supports up to 1 GB, direct `.mp4` playback link, auto-expires in 24h).
2. **Douyin Publishing Checklist**:
   - **4:3 Horizontal Cover Trap**: Warn that auto-cropping a 16:9 frame to 4:3 slices the bottom subtitle and top bar in half—recommend selecting a clean subtitle-free close-up frame or exporting a dedicated 4:3 cover.
   - **Tags & Hotspots**: Ignore misclassified auto-recommended hashtags/activities; only bind "关联热点" if a directly relevant film/classic-quote topic exists, otherwise leave blank.
   - **Copywriting**: Keep titles ≤ 30 chars using relatable pop-culture hooks or sharp contrasts; write concise, human, witty or restrained descriptions—**zero AI clichés** (avoid "没想到吧", plot-summary templates, or forced "你觉得封神了吗？").
