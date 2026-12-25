# 🎬 cinema-clip-editing

An end-to-end, publication-grade AI Agent Skill for editing 2–5 minute **16:9 widescreen narrative movie clips** (Douyin / Bilibili / YouTube) using Python, FFmpeg, PIL, and SciPy.

Built and battle-tested on real 4K film footage (*Pulp Fiction* — Jules's Redemption), encoding hard-won editing, audio mastering, typography, and QA guardrails so your agent delivers cinema-ready cuts on the first try.

---

## ✨ What This Skill Does

- **Context-Safe Audio & Frame Probing (`scripts/probe_media.py`)**
  - Prevents LLM context bloat / `unexpected EOF` stream crashes by replacing heavy raw video reads with 16 kHz mono `.wav` probes and compact contact sheets.
  - Built-in subcommands:
    - `rms` — 0.1s RMS dB map to find silent cut points (zero mid-word slices or stray inhale gasps).
    - `sync` — sample-accurate (`0.0000s`) audio cross-correlation for invisible continuous splices between overlapping clips.
    - `beats` — kick-drum downbeat, BPM, and drop detector for phase-locked BGM alignment.
    - `audit-reel` — stitches `±2.5s` windows around every cut in the film into a single compact WAV reel for mandatory cut-by-cut listening QA.
    - `grid` — renders 2 fps contact sheets with burned-in subtitles to verify shot-by-shot lip/caption sync.
- **Data-Driven Zero-Drift Timeline (`timeline_meta.json`)**
  - Parallel 6-worker clip extraction (`1920×816` native 2.35:1 widescreen, zero side cropping, lossless PCM audio).
  - Probes actual encoded durations after Step 1 so all chapter boundaries, source-relative bilingual subtitles, flashback overlays, and BGM cues compute automatically with zero drift.
  - Enforces cinema breathing gaps (`0.45–0.90s` black transitions) between flashbacks, gunshots, and cross-location shifts.
- **Minimalist Cinema Typography & Top Progress Bar**
  - Clean `1920×1080` letterbox frame (`132px` top/bottom mattes, `1px` champagne-gold hairlines, no giant permanent titles).
  - Piecewise-linear glowing champagne-gold chapter progress bar synced precisely to chapter switches (clean pure-text labels, auto-hides on full-frame black serif End Card).
  - Crisp single-line bottom-matte bilingual subtitles (`Noto Sans SC` + italic `Georgia`, gold thematic highlights).
- **Phase-Locked Real-BGM Scoring & Mastering**
  - Strictly forbids cheap sine-wave synthesized strings; works with real acoustic/studio tracks (user-supplied, licensed platform library, or verified CC0 recordings).
  - Multi-layer emotional mix: low-passed subdued beds for early dialogue, clean gunshot silence gaps, 4-bar downbeat equal-power crossfades locked to the thematic climax Drop, vocal-pocket EQ (`-2.2 dB @ 1.9 kHz`), slow-release sidechain ducking (zero pumping), `-14 LUFS / -1.5 dBTP` loudness mastering, and `-c:v copy` lossless video remuxing.

---

## 📦 Installation (Antigravity / Open Agent Skills)

Copy this folder into your global or workspace skills directory:

```bash
# Global (auto-discovered across all projects)
# Windows: C:\Users\<you>\.agents\skills\cinema-clip-editing\
# macOS/Linux: ~/.agents/skills/cinema-clip-editing/
git clone https://github.com/goho12193415-a11y/cinema-clip-editing.git ~/.agents/skills/cinema-clip-editing
```

### Python Dependencies

```bash
pip install imageio-ffmpeg numpy scipy pillow
```

---

## 📁 Repository Structure

```text
cinema-clip-editing/
├── SKILL.md                           # Main agent workflow, guardrails & QA checklist
├── scripts/
│   └── probe_media.py                 # CLI probe helper (rms, sync, beats, audit-reel, grid)
├── references/
│   └── pipeline_templates.md          # Complete 3-stage FFmpeg/PIL/SciPy architecture reference
├── LICENSE                            # MIT License
└── README.md
```

---

## 🚀 Usage

Start any new agent conversation and give it your source video path (and optional BGM track):

> "用 `cinema-clip-editing` 帮我把这段电影素材剪成一个 3–4 分钟的 16:9 横屏精剪版，带顶部极简进度条和底部双语字幕。"

The agent will automatically probe cut points, build the data-driven timeline with breathing gaps, render the widescreen layout, phase-lock your BGM, run a mandatory cut-by-cut audio/visual QA audit, and guide final platform publishing.

---

## 📄 License

MIT
