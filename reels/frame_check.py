r"""Look at a rendered clip before calling it done: are the creator's face and the action fully visible?

usage: frame_check.py <campaign> [clip ids]

For every clips\<id>.mp4 it takes frames at 10, 30, 50, 70 and 90 % of the clip and writes
analysis\frame_check\<id>.jpg, a contact sheet to look at by eye (the step CLAUDE.md asks for). For stack clips it
also uses the face and game boxes edit_viral.py recorded in clips\layout.json:
  - a face is looked for inside the facecam panel in each frame (OpenCV), so a cam rect that misses the face, or
    a facecam the streamer turned off, shows up;
  - the facecam panel is watched through the WHOLE clip, two frames a second: a streamer's webcam can hang on one
    frame for minutes while the game goes on (Emerome's did, E1, 3 Dec 2026), and five still frames can't show it.
    A panel that barely changes for 5 s in a row, or for half the clip, is reported as a frozen camera;
  - every text card (hook, captions, host) is checked against the facecam panel and the game frame: none may
    overlap them (finish.py fails the same thing);
  - the clip must be ONE unbroken shot: on full / wide clips (edited footage) shots.py's detector looks for a
    camera cut or dissolve inside the picture and lists any it finds with a before | after image
    (analysis\frame_check\<id>_changes.jpg): a performer moving close to the camera can be flagged too, so look.
    Stack clips are one stretch of one stream file (edit_viral.py refuses anything else).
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
import shots  # noqa: E402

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


STILL = 1.5          # mean change (0-255) between frames 1 s apart, on a 64x64 copy: a hung webcam stays under it
                     # (only the encoder's keyframe pulse is left, up to ~1.4), a live face is 1.6 and up even at rest


def cam_motion(clip: Path, box) -> np.ndarray:
    """How much the facecam panel changes from one second to the next, sampled twice a second over the whole clip."""
    x0, y0, x1, y1 = box
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(clip), "-vf",
                        f"crop={x1 - x0}:{y1 - y0}:{x0}:{y0},fps=2,scale=64:64:flags=area,format=gray",
                        "-f", "rawvideo", "-"], capture_output=True).stdout
    f = np.frombuffer(r[:len(r) // 4096 * 4096], np.uint8).reshape(-1, 64, 64).astype(np.int16)
    return np.abs(f[2:] - f[:-2]).mean(axis=(1, 2)) if len(f) > 2 else np.zeros(0)


def frozen(d: np.ndarray) -> str | None:
    """The note for a facecam that hangs: None when it moves all the way through."""
    if not len(d):
        return None
    still = d < STILL
    best = run = start = at = 0
    for k, v in enumerate(still):
        if v:
            if not run:
                start = k
            run += 1
            if run > best:
                best, at = run, start
        else:
            run = 0
    share = float(still.mean())
    if best / 2 >= 5 or share >= 0.5:
        return (f"the facecam barely changes for {best / 2:.0f} s from {at / 2:.0f} s ({100 * share:.0f}% of the clip is still): "
                "the streamer's camera may be frozen in the stream; watch the clip, and pick another moment if it is")
    return None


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
        if c.get("protected") or name in ("strip", "blank", "cta", "cutin"):
            continue
        for k in keep:
            if name.startswith("host_") and k["protected"] != "face":
                continue
            if overlaps(c["box"], k["box"]):
                notes.append(f"{name} overlaps the {k['card']}")
    d = duration(clip)
    sheet, seen = [], 0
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
        sheet.append(cv2.resize(img, (270, 480)))
    if face:
        note = frozen(cam_motion(clip, face))
        if note:
            notes.append(note)
    if face and seen < len(sheet) - 1:
        notes.append(f"a face was found in the facecam panel in only {seen} of {len(sheet)} frames: check the cam rect")
    # edited footage (full / wide clips: broadcasts, fan videos) can cut or dissolve inside a stretch; a stream's
    # facecam is one live capture and edit_viral.py already refuses a clip that isn't one stretch of one file, so
    # stack clips skip this (a streamer moving close to the cam, or a keyed cam with the game behind, looks like a
    # cut to the detector)
    pic = None if face else next((c["box"] for c in cards if c.get("card") == "picture"), None)
    region = (pic[0], pic[1], pic[2] - pic[0], pic[3] - pic[1]) if pic else None
    changes = shots.detect(shots.frames(clip, crop=region)) if pic else []
    if changes:
        # before / after each flagged second, side by side, so it takes a glance to tell a cut from movement
        pairs = []
        for t, _k in changes:
            a, b = frame(clip, max(0.0, t - 0.4)), frame(clip, min(d - 0.05, t + 0.4))
            if a is not None and b is not None:
                pairs.append(np.hstack([cv2.resize(a, (270, 480)), cv2.resize(b, (270, 480))]))
        out = root / "analysis" / "frame_check"
        out.mkdir(parents=True, exist_ok=True)
        if pairs:
            rows = [np.hstack(pairs[k:k + 3] + [np.zeros_like(pairs[0])] * (3 - len(pairs[k:k + 3])))
                    for k in range(0, len(pairs), 3)]
            cv2.imwrite(str(out / f"{clip.stem}_changes.jpg"), np.vstack(rows))
        notes.append("possible camera change at " + ", ".join(f"{t:g} s ({k})" for t, k in changes)
                     + f": a clip is one unbroken shot; look at analysis/frame_check/{clip.stem}_changes.jpg "
                     "(before | after each one) to tell a cut from movement")
    out = root / "analysis" / "frame_check"
    out.mkdir(parents=True, exist_ok=True)
    if sheet:
        cv2.imwrite(str(out / f"{clip.stem}.jpg"), np.hstack(sheet))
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
