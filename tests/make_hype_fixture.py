"""Build a synthetic stream for testing reels/hype_moments.py: no real footage, no network.

usage: make_hype_fixture.py <campaign folder>

Writes into <campaign folder>:
  source/stream.mp4               ~3 min, 1280x720 15 fps: "gameplay" with a facecam box bottom-left (0, 0.62, 0.26, 0.36)
  source/stream.chat.jsonl.gz     chat replay {"t","m"}: ~1.5 messages/s, bursts after the two loud moments
  source/part.mp4 (+ .chat.jsonl.gz, .chat_offset.txt = 60)   a window cut from 60 s on, like campaign footage files
  analysis/<name>/transcript.json word timings taken from the script below (no Whisper needed)
  rules.json

The story: Jake's bet is set up at 0:09. At ~1:30 a self-contained moment (the lava jump: build-up, a shout and a
laugh) and at ~2:45 one that only makes sense if you saw the bet ("And he said I could not do it... like I said
earlier..."). A good finder keeps the first and drops the second for needing backstory. Needs espeak-ng and ffmpeg.
"""
from __future__ import annotations

import gzip
import json
import random
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

RATE = 22050
CAM = [0.0, 0.62, 0.26, 0.36]
# (start second, text, loud)
SCRIPT = [
    (0, "Alright chat, welcome back to the stream.", False),
    (4, "Today we are fighting the hardest boss in the whole game.", False),
    (9, "My friend Jake bet me fifty dollars that I cannot beat it without healing once.", False),
    (16, "So no potions, no healing, nothing at all.", False),
    (22, "Let me check my gear before we start.", False),
    (28, "This sword has fire damage, which helps against the boss.", False),
    (34, "The first phase is mostly about dodging the slam attack.", False),
    (41, "I am staying on the left side of the arena.", False),
    (48, "Good, the first phase is done, and I took almost no damage.", False),
    (56, "The second phase is where most people lose.", False),
    (63, "Okay, the boss is in the air now, I need to get across.", False),
    (70, "Okay chat, watch this jump.", False),
    (74, "I have one health point left, and the lava is right below me.", False),
    (80, "If I miss this jump, the whole run is over.", False),
    (86, "Three, two, one, go!", False),
    (90, "No way! I made it! I actually made it across!", True),
    (94.5, "Ha ha ha ha ha ha!", True),
    (98, "That was the scariest jump of my life.", False),
    (103, "Okay, let me catch my breath for a second.", False),
    (109, "The boss has one more phase after this one.", False),
    (116, "I will try to stay patient and wait for openings.", False),
    (123, "There is the opening, two hits, back off.", False),
    (130, "It is getting low, maybe a quarter of its health left.", False),
    (137, "Just a few more clean hits and this is over.", False),
    (144, "Got it, the boss is down, the run is complete.", False),
    (150, "And he said I could not do it.", False),
    (155, "Like I said earlier, it is the same thing again.", False),
    (160, "Remember what he told you before?", False),
    (165, "Pay up! Ha ha ha! Pay up right now!", True),
    (170, "That is fifty dollars for me.", False),
    (176, "Alright, that is the stream for today.", False),
    (181, "Thanks for watching, and see you next time.", False),
]
LENGTH = 190


def speak(text: str, loud: bool, tmp: Path) -> np.ndarray:
    out = tmp / "s.wav"
    subprocess.run(["espeak-ng", "-v", "en-us", "-s", "170" if loud else "155", "-a", "200" if loud else "45",
                    "-p", "70" if loud else "45", "-w", str(out), text], check=True)
    with wave.open(str(out)) as w:
        assert w.getframerate() == RATE and w.getsampwidth() == 2
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


def words_for(text: str, t0: float, dur: float) -> list[list]:
    """Word times spread over the spoken length by word length (close enough for cuts and captions)."""
    ws = text.split()
    weights = np.array([len(w) + 2 for w in ws], float)
    edges = t0 + np.concatenate([[0], np.cumsum(weights)]) / weights.sum() * dur * 0.95
    return [[round(float(edges[i]), 2), round(float(edges[i + 1]), 2), w] for i, w in enumerate(ws)]


def build(root: Path) -> None:
    root = Path(root)
    (root / "source").mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    track = rng.normal(0, 0.004, LENGTH * RATE).astype(np.float32)       # quiet game noise
    segs = []
    with tempfile.TemporaryDirectory() as td:
        for t0, text, loud in SCRIPT:
            x = speak(text, loud, Path(td))
            a = int(t0 * RATE)
            track[a:a + len(x)] += x[:len(track) - a]
            dur = len(x) / RATE
            lead = 0.08                                                   # espeak's own lead-in silence
            segs.append({"start": round(t0 + lead, 2), "end": round(t0 + dur - 0.1, 2), "text": text,
                         "words": words_for(text, t0 + lead, dur - 0.2)})
        wav = Path(td) / "track.wav"
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(RATE)
            w.writeframes((np.clip(track, -1, 1) * 32767).astype(np.int16).tobytes())
        room = Path(__file__).resolve().parents[1] / "reels" / "frames" / "real" / "neon_room.jpg"
        cx, cy, cw, ch = (int(v * s) for v, s in zip(CAM, (1280, 720, 1280, 720)))
        # scale the photos once: a looped full-size photo would be decoded and scaled again on every frame
        from PIL import Image, ImageOps
        bg, cam = Path(td) / "bg.png", Path(td) / "cam.png"
        ImageOps.fit(Image.open(room).convert("RGB"), (1280, 720)).save(bg)
        ImageOps.fit(Image.open(room.with_name("desk_blue.jpg")).convert("RGB"), (cw, ch)).save(cam)
        vf = (f"[0:v]drawbox=x='200+330*sin(t/4)':y=330:w=120:h=120:color=orange@0.9:t=fill[g];"
              f"[g][1:v]overlay={cx}:{cy},drawbox=x={cx}:y={cy}:w={cw}:h={ch}:color=white:t=4[v]")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "15", "-i", str(bg),
                        "-loop", "1", "-framerate", "15", "-i", str(cam), "-i", str(wav), "-filter_complex", vf,
                        "-map", "[v]", "-map", "2:a", "-t", str(LENGTH), "-r", "15", "-c:v", "libx264",
                        "-preset", "veryfast", "-tune", "stillimage", "-crf", "30", "-g", "30", "-c:a", "aac",
                        str(root / "source" / "stream.mp4")], check=True)
    # chat: steady background, bursts 2-14 s after the loud moments (chat reacts late)
    rnd = random.Random(3)
    msgs = []
    for s in range(LENGTH):
        rate = 1.5 + (9 if 92 <= s < 104 or 167 <= s < 179 else 0)
        for _ in range(int(rate) + (rnd.random() < rate % 1)):
            msgs.append({"t": round(s + rnd.random(), 2), "m": rnd.choice(["LUL", "W", "no way", "lets go", "gg", "?"])})
    with gzip.open(root / "source" / "stream.chat.jsonl.gz", "wt", encoding="utf-8") as f:
        for m in sorted(msgs, key=lambda m: m["t"]):
            f.write(json.dumps(m) + "\n")
    (root / "analysis" / "stream").mkdir(parents=True, exist_ok=True)
    (root / "analysis" / "stream" / "transcript.json").write_text(json.dumps(segs, indent=1))
    # a footage file that is a window of the stream (60 s on), with its chat as a sidecar and the offset
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "60", "-i", str(root / "source" / "stream.mp4"), "-t", "130",
                    "-c", "copy", str(root / "source" / "part.mp4")], check=True)
    (root / "source" / "part.chat.jsonl.gz").write_bytes((root / "source" / "stream.chat.jsonl.gz").read_bytes())
    (root / "source" / "part.chat_offset.txt").write_text("60\n")
    part = [{**s, "start": round(s["start"] - 60, 2), "end": round(s["end"] - 60, 2),
             "words": [[round(a - 60, 2), round(b - 60, 2), w] for a, b, w in s["words"]]}
            for s in segs if s["start"] >= 60 and s["end"] <= 190]
    (root / "analysis" / "part").mkdir(parents=True, exist_ok=True)
    (root / "analysis" / "part" / "transcript.json").write_text(json.dumps(part, indent=1))
    (root / "rules.json").write_text(json.dumps({"name": "hype fixture", "channel": "clipscartell"}))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    build(Path(sys.argv[1]))
    print("fixture written to", sys.argv[1])
