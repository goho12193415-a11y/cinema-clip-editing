"""Reusable audio/video probing utilities for cinema-clip-editing.

Subcommands:
  rms         Print 0.1s RMS dB map for a timestamp window to find silent cut points.
  sync        Find exact sample-accurate overlap offset between two clips from the same source.
  beats       Detect kick-drum downbeats, BPM, and 0.25s RMS transitions in a BGM track.
  audit-reel  Build a compact single WAV reel stitching +/- windows around multiple cut timestamps.
  grid        Render a contact-sheet JPG with timestamps for fast visual/subtitle QA.
"""
import argparse, math, os, subprocess, struct, wave
import numpy as np
import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()


def load_mono_f32(path, sr=16000, ss=None, dur=None):
    cmd = [FF, "-v", "error"]
    if ss is not None:
        cmd += ["-ss", f"{ss:.3f}"]
    cmd += ["-i", path]
    if dur is not None:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += ["-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def cmd_rms(args):
    sr = 16000
    y = load_mono_f32(args.input, sr=sr, ss=args.start, dur=args.dur)
    step = int(sr * args.step)
    print(f"=== RMS ({args.step}s): {os.path.basename(args.input)} [{args.start:.2f}..{args.start+args.dur:.2f}s] ===")
    row = []
    for k in range(len(y) // step):
        seg = y[k * step:(k + 1) * step]
        db = 20.0 * math.log10(max(float(np.sqrt(np.mean(seg * seg))), 1e-5))
        mark = "_" if db < -38 else ("." if db < -26 else "#")
        row.append(f"{args.start + k * args.step:.2f}:{db:.0f}{mark}")
        if len(row) == 10:
            print(" ".join(row))
            row = []
    if row:
        print(" ".join(row))


def cmd_sync(args):
    sr = 16000
    a = load_mono_f32(args.clip_a, sr=sr)
    b = load_mono_f32(args.clip_b, sr=sr)
    tpl_len = min(int(args.template_sec * sr), len(b), len(a) // 2)
    tpl = b[:tpl_len]
    lo_s = int(args.search_start * sr)
    hi_s = len(a) - tpl_len
    best_i, best_v = lo_s, -1e18
    for i in range(lo_s, hi_s, 160):
        v = float(np.dot(a[i:i + tpl_len], tpl))
        if v > best_v:
            best_v, best_i = v, i
    for i in range(max(0, best_i - 300), min(hi_s, best_i + 300)):
        v = float(np.dot(a[i:i + tpl_len], tpl))
        if v > best_v:
            best_v, best_i = v, i
    print(f"EXACT SYNC: {os.path.basename(args.clip_b)} 0.0000s == {os.path.basename(args.clip_a)} {best_i / sr:.4f}s")


def cmd_beats(args):
    from scipy.signal import butter, sosfiltfilt
    sr = 48000
    y = load_mono_f32(args.input, sr=sr)
    sos = butter(3, 150.0 / (sr / 2), btype="low", output="sos")
    low = np.abs(sosfiltfilt(sos, y))
    hop = sr // 100
    i0, i1 = int(args.start * sr), min(len(low), int(args.end * sr))
    seg = low[i0:i1]
    n = len(seg) // hop
    e = seg[:n * hop].reshape(n, hop).mean(axis=1)
    diff = np.maximum(0.0, np.diff(e, prepend=e[0]))
    ac = np.correlate(diff, diff, mode="full")[len(diff) - 1:]
    beat_lag = 35 + int(np.argmax(ac[35:90]))
    bar_lag = 140 + int(np.argmax(ac[140:360]))
    print(f"Track dur: {len(y)/sr:.2f}s | Est beat: {beat_lag*0.01:.3f}s ({60/(beat_lag*0.01):.2f} BPM) | Est bar: {bar_lag*0.01:.3f}s")
    top = np.argsort(diff)[-20:]
    peaks = sorted([args.start + idx * 0.01 for idx in top])
    merged = []
    for p in peaks:
        if not merged or p - merged[-1] > 0.35:
            merged.append(p)
    print("Strongest low-end hits:", ", ".join(f"{p:.2f}s" for p in merged))


def cmd_audit_reel(args):
    sr = 16000
    raw = subprocess.run([FF, "-v", "error", "-i", args.input, "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    y = np.frombuffer(raw, dtype=np.int16)
    t_pip = np.arange(int(0.06 * sr)) / sr
    pip = (np.sin(2 * np.pi * 660 * t_pip) * np.hanning(len(t_pip)) * 5500).astype(np.int16)
    sep = np.concatenate([np.zeros(int(0.25 * sr), dtype=np.int16), pip, np.zeros(int(0.25 * sr), dtype=np.int16)])

    parts = []
    pos = 0.0
    for ts in [float(x) for x in args.cuts.split(",") if x.strip()]:
        a = max(0, int((ts - args.pre) * sr))
        b = min(len(y), int((ts + args.post) * sr))
        seg = y[a:b]
        print(f"  reel {pos:5.2f}s (cut @ {pos + (ts - a / sr):5.2f}s) | source {ts:6.2f}s")
        parts.extend([seg, sep])
        pos += (len(seg) + len(sep)) / sr
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with wave.open(args.output, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(np.concatenate(parts).tobytes())
    print("Saved audit reel:", args.output)


def cmd_grid(args):
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    vf = f"fps={args.fps},scale={args.width}:-1,tile={args.tile}"
    subprocess.run([
        FF, "-v", "error", "-y", "-ss", f"{args.start:.3f}", "-i", args.input, "-t", f"{args.dur:.3f}",
        "-vf", vf, "-frames:v", "1", "-q:v", "3", args.output
    ], check=True)
    print("Saved contact sheet:", args.output)


def main():
    ap = argparse.ArgumentParser(description="Cinema clip editing probe helper")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("rms")
    p1.add_argument("input")
    p1.add_argument("--start", type=float, default=0.0)
    p1.add_argument("--dur", type=float, default=15.0)
    p1.add_argument("--step", type=float, default=0.1)
    p1.set_defaults(func=cmd_rms)

    p2 = sub.add_parser("sync")
    p2.add_argument("clip_a", help="Earlier clip")
    p2.add_argument("clip_b", help="Continuation clip whose 0.000s overlaps clip_a")
    p2.add_argument("--search-start", type=float, default=0.0)
    p2.add_argument("--template-sec", type=float, default=3.0)
    p2.set_defaults(func=cmd_sync)

    p3 = sub.add_parser("beats")
    p3.add_argument("input")
    p3.add_argument("--start", type=float, default=20.0)
    p3.add_argument("--end", type=float, default=120.0)
    p3.set_defaults(func=cmd_beats)

    p4 = sub.add_parser("audit-reel")
    p4.add_argument("input")
    p4.add_argument("--cuts", required=True, help="Comma-separated timestamps in seconds")
    p4.add_argument("--pre", type=float, default=2.2)
    p4.add_argument("--post", type=float, default=2.6)
    p4.add_argument("-o", "--output", required=True)
    p4.set_defaults(func=cmd_audit_reel)

    p5 = sub.add_parser("grid")
    p5.add_argument("input")
    p5.add_argument("--start", type=float, default=0.0)
    p5.add_argument("--dur", type=float, default=10.0)
    p5.add_argument("--fps", type=float, default=2.0)
    p5.add_argument("--width", type=int, default=480)
    p5.add_argument("--tile", default="4x5")
    p5.add_argument("-o", "--output", required=True)
    p5.set_defaults(func=cmd_grid)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
