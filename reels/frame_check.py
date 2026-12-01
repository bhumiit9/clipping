r"""Look at a rendered clip before calling it done: are the creator's face and the action fully visible?

usage: frame_check.py <campaign> [clip ids]

For every clips\<id>.mp4 it takes frames at 10, 30, 50, 70 and 90 % of the clip and writes
analysis\frame_check\<id>.jpg, a contact sheet to look at by eye (the step CLAUDE.md asks for). For stack clips it
also uses the face and game boxes edit_viral.py recorded in clips\layout.json:
  - a face is looked for inside the facecam panel in each frame (OpenCV), so a cam rect that misses the face, or
    a facecam the streamer turned off, shows up;
  - every text card (hook, captions, host) is checked against the facecam panel and the game frame: none may
    overlap them (finish.py fails the same thing).
Prints one line per clip: OK, or what to look at. It never edits anything.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import campaign  # noqa: E402

POINTS = (0.1, 0.3, 0.5, 0.7, 0.9)


def duration(p: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def frame(p: Path, t: float) -> np.ndarray | None:
    import cv2
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(p), "-frames:v", "1", "-f", "image2pipe",
                        "-vcodec", "png", "-"], capture_output=True)
    return cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR) if r.stdout else None


def overlaps(a, b) -> bool:
    return min(a[2], b[2]) - max(a[0], b[0]) > 2 and min(a[3], b[3]) - max(a[1], b[1]) > 2


def check(root: Path, clip: Path, cards: list[dict]) -> list[str]:
    import cv2
    det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    face = next((c["box"] for c in cards if c.get("protected") == "face"), None)
    keep = [c for c in cards if c.get("protected")]
    notes = []
    for c in cards:
        name = re.sub(r"_\d+(_\d+)?$", "", c["card"])
        if c.get("protected") or name in ("strip", "blank", "cta"):
            continue
        for k in keep:
            if name.startswith("host_") and k["protected"] != "face":
                continue
            if overlaps(c["box"], k["box"]):
                notes.append(f"{name} overlaps the {k['card']}")
    d = duration(clip)
    shots, seen = [], 0
    for f in POINTS:
        img = frame(clip, d * f)
        if img is None:
            continue
        if face:
            x0, y0, x1, y1 = face
            crop = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
            hits = det.detectMultiScale(crop, 1.1, 5, minSize=(60, 60))
            seen += len(hits) > 0
            cv2.rectangle(img, (x0, y0), (x1, y1), (0, 200, 255), 4)
        shots.append(cv2.resize(img, (270, 480)))
    if face and seen < len(shots) - 1:
        notes.append(f"a face was found in the facecam panel in only {seen} of {len(shots)} frames: check the cam rect")
    out = root / "analysis" / "frame_check"
    out.mkdir(parents=True, exist_ok=True)
    if shots:
        cv2.imwrite(str(out / f"{clip.stem}.jpg"), np.hstack(shots))
    return sorted(set(notes))


def main() -> None:
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    root = campaign.resolve(a[0])
    want = set(a[1:])
    layout = json.loads((root / "clips" / "layout.json").read_text(encoding="utf-8")) \
        if (root / "clips" / "layout.json").exists() else {}
    for clip in sorted((root / "clips").glob("*.mp4")):
        if want and clip.stem not in want and not any(clip.stem.startswith(w) for w in want):
            continue
        notes = check(root, clip, layout.get(clip.stem, []))
        print(f"{'OK  ' if not notes else 'LOOK'} {clip.stem}" + ("" if not notes else ": " + "; ".join(notes))
              + f"  (sheet: analysis/frame_check/{clip.stem}.jpg)")


if __name__ == "__main__":
    main()
