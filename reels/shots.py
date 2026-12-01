r"""Camera shots in footage: where the picture cuts or dissolves to another camera, and the longest single shots.

usage: shots.py <campaign> [source names] [--min 8]

Every clip is ONE unbroken stretch of the source (the user's call, 1 Dec 2026: no cuts, no joins, no stitched
shots). Edited footage (a TV broadcast, a fan compilation) has camera cuts of its own, so a stretch that looks
continuous on the timeline can still jump from one camera to another. This finds them:
  hard cut   one frame that differs from the one before far more than its neighbours do
  dissolve   a run of changing frames whose picture half a second later is a different picture
             (a fast camera move can look like this too: the check errs on the side of splitting)
and writes, per source:
  analysis\<source>\shots.json        {"cuts": [[t, "cut"|"dissolve"], ...], "shots": [[start, end], ...]}
  analysis\<source>\shots_grid.jpg    one frame per second with its time, to check the cuts by eye
Prints the single shots of at least --min seconds (default 8), longest first: pick a clip inside one of them.
frame_check.py uses the same detector on every rendered clip (the facecam panel on stack clips, the picture on
full / wide clips) and flags any camera change inside it.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

FPS, SW, SH = 10, 64, 36


def frames(src: Path, t0: float = 0.0, t1: float | None = None, crop: tuple | None = None) -> np.ndarray:
    """Small grey frames at FPS. crop = (x, y, w, h) in pixels of the source, to look at one part of the picture."""
    vf = (f"crop={crop[2]}:{crop[3]}:{crop[0]}:{crop[1]}," if crop else "") + f"fps={FPS},scale={SW}:{SH},format=gray"
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{t0:.3f}"] + (["-t", f"{t1 - t0:.3f}"] if t1 else []) + \
          ["-i", str(src), "-an", "-vf", vf, "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, SH, SW).astype(np.float32)


def detect(f: np.ndarray, t0: float = 0.0) -> list[tuple[float, str]]:
    """Camera changes in a run of frames: [(seconds, "cut" | "dissolve")]."""
    n = len(f)
    if n < 3:
        return []
    d1 = np.r_[0, np.abs(np.diff(f, axis=0)).mean(axis=(1, 2))]
    lag = FPS // 2
    d5 = np.r_[np.zeros(lag), np.abs(f[lag:] - f[:-lag]).mean(axis=(1, 2))] if n > lag else np.zeros(n)
    cuts, last = [], -10 ** 9
    for i in range(1, n):                       # hard cuts first: one frame far more different than its neighbours
        near = np.r_[d1[max(1, i - 10):i], d1[i + 1:i + 11]]
        base = float(np.median(near)) if len(near) else 0.0
        if d1[i] > max(9.0, 4.0 * base) and i - last > FPS // 2:
            cuts.append(i)
            last = i
    out = [(round(t0 + i / FPS, 2), "cut") for i in cuts]
    last = -10 ** 9
    for i in range(1, n):                       # then dissolves, away from the hard cuts
        if any(i - FPS <= c <= i + 7 + FPS // 2 for c in cuts):
            continue
        w = d1[i:i + 7]
        if (len(w) == 7 and w.min() > 2.0 and w.sum() > 25 and d5[min(n - 1, i + lag)] > 14
                and i - last > FPS * 1.5):
            # confirm: 1.5 s after vs 1.5 s before is a different picture, far more than the shot changed on its
            # own in the 1.5 s before (a performer moving inside one shot fails this, a dissolve passes)
            m, k = i + 3, int(FPS * 1.5)
            a, b, c = max(0, m - k), min(n - 1, m + k), max(0, m - 2 * k)
            across = float(np.abs(f[b] - f[a]).mean())
            within = float(np.abs(f[a] - f[c]).mean()) if a > c else 0.0
            if across > 15 and across > 1.6 * within:
                out.append((round(t0 + m / FPS, 2), "dissolve"))
                last = i + 6
    out.sort()
    return out


def shots_of(cuts: list, start: float, end: float) -> list[tuple[float, float]]:
    b = [start] + [t for t, _ in cuts] + [end]
    return [(round(b[k], 2), round(b[k + 1], 2)) for k in range(len(b) - 1)]


def grid(src: Path, out: Path) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf",
                    "fps=1,scale=160:-2,drawtext=text='%{pts\\:flt}':x=2:y=2:fontsize=14:fontcolor=yellow:"
                    "box=1:boxcolor=black,tile=12x12", "-frames:v", "1", str(out)], check=False)


def main() -> None:
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    import campaign
    root = campaign.resolve(a[0])
    mn, names, k = 8.0, [], 1
    while k < len(a):
        if a[k] == "--min" and k + 1 < len(a):
            mn, k = float(a[k + 1]), k + 2
            continue
        names.append(a[k])
        k += 1
    srcs = [p for p in sorted((root / "source").glob("*.mp4")) if not names or p.stem in names]
    for src in srcs:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                    str(src)], capture_output=True, text=True).stdout.strip() or 0)
        cuts = detect(frames(src))
        shots = shots_of(cuts, 0.0, dur)
        outd = root / "analysis" / src.stem
        outd.mkdir(parents=True, exist_ok=True)
        (outd / "shots.json").write_text(json.dumps({"cuts": cuts, "shots": shots}, indent=1), encoding="utf-8")
        grid(src, outd / "shots_grid.jpg")
        long = sorted((s for s in shots if s[1] - s[0] >= mn), key=lambda s: s[0] - s[1])
        print(f"{src.stem}: {dur:.1f} s, {len(cuts)} camera changes, single shots of {mn:g} s or more: "
              + (", ".join(f"{s:g}-{e:g} ({e - s:.1f} s)" for s, e in long) or "none"))


if __name__ == "__main__":
    main()
