# Cinema Clip Editing — Pipeline Architecture & Code Reference

This reference captures the exact battle-tested 3-stage architecture proven on the *Pulp Fiction* 4m25s 16:9 widescreen edit.

---

## Stage 1 — Parallel Clip Extraction & `timeline_meta.json`

Key design patterns:
- Define `TIMELINE` as a list of `(name, rel_src, ss, dur, crop_expr, grade_extra, af_extra)`. Set `rel_src = None` for pure cinema black breathing gaps (`color=c=black:s=1920x816:r=24` + `anullsrc=r=48000:cl=stereo`).
- Render segments in parallel via `ThreadPoolExecutor(max_workers=6)` with `-c:v libx264 -preset veryfast -crf 16 -pix_fmt yuv420p -c:a pcm_s16le -ar 48000 -ac 2`.
- After encoding, probe the **actual encoded duration** of every `.mkv` segment with FFmpeg regex `Duration:\s*(\d+):(\d+):(\d+\.\d+)` and store `{"t0", "t1", "dur", "src_start"}` into `timeline_meta.json`.
- Concatenate via `-f concat -safe 0 -c copy` into `base_1920x816.mkv`, then extract `dialogue_raw.wav` (`48000 Hz`, stereo `pcm_s16le`).

Standard widescreen crops to `1920×816` (2.35:1):
- 4K letterboxed `3840×2160`: `crop=3840:1632:0:264`
- 4K native scope `3840×1636`: `crop=3840:1632:0:2`
- 1080p letterboxed `1920×1080`: `crop=1920:816:0:132`
- Any 16:9 source (resolution-agnostic): `crop=iw:round(iw*816/1920):0:round((ih-iw*816/1920)/2)`

---

## Stage 2 — 16:9 Cinema Canvas, Progress Bar & Subtitles

### Canvas & Progress Bar Sprites (PIL)
- Canvas: `1920×1080`, background RGB `(7, 7, 9)`.
- Active video window: `y = 132..947` (`1920×816`), `1px` champagne-gold hairlines `(56, 48, 35)` at `y = 131` and `y = 948`.
- Filled bar: `x = 120..1800`, `y = 84..88` (`5px` tall), gold top `(228, 192, 118)` / bottom `(196, 158, 86)`.
- Unfilled sliding cover: `1680×5` RGB `(44, 41, 36)` placed at `x = x_expr`.
- Gap matte mask: `1920×24` RGBA transparent except `14px` chapter gaps and `x < 120` / `x > 1800` filled with `BG_RGB`.
- Playhead dot: `18×18` RGBA radial glow centered at `x_expr - 9, BAR_Y - 6`, disabled when `t >= ENDCARD_T`.

### Piecewise-Linear Chapter Progress Expression
```python
def build_x_expr(chapters):
    expr = "1800"
    for _, t0, t1, x0, x1 in reversed(chapters):
        seg = f"{x0}+{x1 - x0}*max(0\\,min(1\\,(t-{t0:.2f})/{t1 - t0:.2f}))"
        expr = f"if(lt(t\\,{t1:.2f})\\,{seg}\\,{expr})"
    return expr
```

### ASS Styles (Single-Line Bottom Matte + Top Chapter Labels)
```ini
Style: ZH,Noto Sans SC,44,&H00F8F6F0,&H000000FF,&H00080808,&H80000000,-1,0,0,0,100,100,2,0,1,2.0,0.6,8,100,100,960,1
Style: ZH_GOLD,Noto Sans SC,46,&H0078C6EC,&H000000FF,&H00080808,&H80000000,-1,0,0,0,100,100,2.5,0,1,2.2,0.6,8,100,100,958,1
Style: EN,Georgia,22,&H009BA4B0,&H000000FF,&H00080808,&H80000000,0,-1,0,0,100,100,0.3,0,1,1.2,0.4,8,100,100,1024,1
Style: CH_DIM,Noto Sans SC,24,&H00666B72,&H000000FF,&H00070709,&H00000000,0,0,0,0,100,100,5,0,1,0,0,5,0,0,0,1
Style: CH_ACT,Noto Sans SC,26,&H0080C8EE,&H000000FF,&H00070709,&H00000000,-1,0,0,0,100,100,6,0,1,0,0,5,0,0,0,1
```

### Source-Relative Subtitle Helper
```python
def s_abs(meta, seg, src_t):
    return meta[seg]["t0"] + (src_t - meta[seg]["src_start"])
```

### End Card (`endcard_full.mkv`)
- Pure dark canvas `(5, 5, 7)`, `Source Han Serif SC Heavy` (`84px`, tracking `32px`) for Chinese title, `128×2px` champagne-gold divider, `Georgia` (`26px`, tracking `5px`) for English title & film name; `fade=t=in:st=0:d=0.45,fade=t=out:st=1.95:d=0.45`.
- Overlay at `0:0:enable='gte(t,ENDCARD_T)'` after the `ass=` filter so progress bar and labels cleanly vanish.

---

## Stage 3 — Multi-Layer Real-BGM Mastering & Lossless Remux

### Essential Audio DSP Helpers (`numpy` + `scipy.signal`)
- `soften_bed(arr, cutoff_hz=1500..2200)`: 2nd-order Butterworth lowpass so early narrative beds sit warmly behind dialogue and preserve full-spectrum brightness for the climax.
- `eq_power_xfade(a, b, xsec)`: Equal-power (`cos`/`sin`) crossfade on exact downbeats (`0.30–0.50s` for beat-locked rhythmic splices, `1.20–2.00s` for ambient/piano transitions).
- **Slow-release sidechain ducking**: Lowpass speech envelope at `1.4 Hz` (`butter(2, 1.4 / (sr/2))`), map speech activity to `0.64..1.0` gain, and release ducking to `1.0` after final dialogue so the outro blooms freely.

### FFmpeg Master Chain & Lossless Video Remux
```python
af = (
    "[0:a]highpass=f=65,"
    "acompressor=threshold=-20dB:ratio=3.0:attack=8:release=150:makeup=3.2dB,"
    "equalizer=f=2800:width_type=q:width=1.4:g=1.5,"
    "alimiter=limit=0.92[dlg];"
    "[1:a]equalizer=f=1900:width_type=q:width=1.0:g=-2.2,volume=0.58[bgm];"
    "[dlg][bgm]amix=inputs=2:duration=first:normalize=0,"
    "loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
)
# Remux without re-encoding video:
# ffmpeg -i video_with_subs.mp4 -i master_audio.wav -map 0:v:0 -map 1:a:0 \
#   -c:v copy -c:a aac -b:a 256k -ar 48000 -ac 2 -movflags +faststart -shortest out.mp4
```

---

## Quick Verification Commands

```powershell
# 1. Check silent cut points (0.1s RMS dB map)
& $py "C:\Users\go ho\.agents\skills\cinema-clip-editing\scripts\probe_media.py" rms clip.mp4 --start 10 --dur 15

# 2. Find exact 0.0000s overlap between two clips
& $py "C:\Users\go ho\.agents\skills\cinema-clip-editing\scripts\probe_media.py" sync part1.mp4 part2.mp4

# 3. Detect BGM BPM & downbeats
& $py "C:\Users\go ho\.agents\skills\cinema-clip-editing\scripts\probe_media.py" beats bgm.mp3 --start 20 --end 120

# 4. Generate cut-by-cut audio audit reel
& $py "C:\Users\go ho\.agents\skills\cinema-clip-editing\scripts\probe_media.py" audit-reel final.mp4 --cuts 5.0,61.0,72.4,128.0,168.9,232.5 -o audit_reel.wav

# 5. Generate 2fps subtitle/shot alignment grid
& $py "C:\Users\go ho\.agents\skills\cinema-clip-editing\scripts\probe_media.py" grid final.mp4 --start 137 --dur 10 --fps 2 --tile 4x5 -o sub_grid.jpg
```
