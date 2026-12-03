r"""The effects edit, for TJR Reels only (the user's words, 3 Dec 2026: "We don't need to just add captions and hook.
We just need transitions, editings, glitches, and more effects on the reel."): fast cuts, transitions, glitch
hits, flashes, glow and punch-ins on his real voice. It replaces the one-take rule for that campaign only.

usage: fx_edit.py <campaign> [clip ids]        (edit_viral.py calls it for clips with "layout": "fx")

The frame (1080x1920), a dark letterboxed look:
  headline  the full line in black capitals on a white box under the apps' top bar, from the first frame
  picture   one landscape panel under it (1080x900): a crop of the source ("crop": [x, y, w, h] in source pixels,
            5:6 high: pick it so that stream badges, sponsor codes and watermarks stay out), with a soft glow, a
            blurred dark copy of itself filling the rest of the frame, and a thin accent line that fills as the clip plays
  subtitle  small, centred, under the panel: what is said, 2-3 words at a time, the spoken word in the accent colour.
            Never on the picture
edit.json, one entry per clip:
  "src": the source file's stem, "cuts": true, "beats": the kept stretches in order (jump cuts: pauses and filler
  go), each {"start", "end", "words": [[t0, t1, "word"], ...] in source time, and optionally
     "zoom": 1.0-1.5 (the punch-in), "focus": [x, y] 0-1 inside the crop (where the punch-in looks),
     "in": how the stretch arrives: "cut" (default), "glitch" (heavy: the hook and the punchline only), "flash",
           "flash_soft" (a light flash), and the smooth ones that carry the old shot into the new: "zoom" (a
           zoom-through), "slide" (a push from the right; "way": -1 from the left), "slide_up" (a push from
           below: B-roll back to him), "whip" (a fast pan), "blur" (a blur-in); "shake". Vary them: never the same one on two cuts in a row, each on a word change,
     "push": 0.05 (a slow push-in over the stretch)}
  "hits": [[source time, "flash" | "glitch" | "shake" | "punch"], ...] effects on a word inside a stretch
  "accent": "#00E676" (subtitle highlight, line and glow)
No transition sounds (no whoosh, in any clip). No text on the picture. The voice is his own: stretches are joined
with 10 ms fades and nothing is sped up.

"frame": "full" (the look since his first three TJR Reels came back, 3 Dec 2026: "no flow or story ... he wants real
editing: cutting and adding frames from other footage", the picture "under half the screen"):
  picture   fills the whole 9:16 screen: "crop" is 9:16 ([x, y, 608, 1080] of a 1080p source)
  headline  the same white box at the top, over the picture: frame him so that his face sits below it
  subtitle  ONE bold word at a time in the accent colour with a dark outline and a small pop, like his reference
            Reel; on the picture but off his face ("sub_y": the word's centre line, default 1300), never wider
            than 712 px and ending above y=1497. Swear words are left out. "face": [x0, y0, x1, y1] (finished
            frame) is the area no text may touch: finish.py checks it
  B-roll    a stretch can show another file of his own footage while his voice carries on: "pic": that file's stem
            in source\, "pic_start": where its picture starts, "pic_speed": 0.5 for slow motion, with its own
            "crop", "zoom", "focus" and "in". Cut to it in the middle of a sentence by splitting the stretch in two:
            stretches that follow each other in the source without a gap keep one unbroken run of sound
  voice     never chopped (his feedback, 3 Dec 2026: "TJR was saying something and you cut the reel in the middle"):
            the stretches follow each other in the source, so the sound is ONE run from the first word of the hook
            to the last word of the punchline. At most one join, in a silence, between two whole sentences. Every
            picture change sits in a pause or at a sentence end; the clip ends in the pause after the last word
  subtitle options: "sub_pop": [0.82, 0.92] (the word grows in), "sub_lead": 0.08 (it shows just before it is
            said), "sub_hold": how long it stays into a pause, "emph": ["MILLIONS"] (two or three key words, white
            and bigger)
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import campaign  # noqa: E402
import fill_style as fs  # noqa: E402

W, H, FPS = fs.W, fs.H, fs.FPS
PANEL_H = 900
SUB_SIZE, SUB_MAX_W = 50, fs.CAP_MAX_W
POP = (1.16, 1.07)                               # the full-frame word's first two frames, then its own size
IN_LEN = {"cut": 0, "flash": 5, "flash_soft": 4, "glitch": 6, "zoom": 9, "whip": 6, "slide": 8, "slide_up": 8, "blur": 8,
          "shake": 7, "punch": 7}
SMOOTH = ("zoom", "whip", "slide", "slide_up", "blur")   # transitions that carry the old shot into the new one


def wants(clip: dict) -> bool:
    return clip.get("layout") == "fx"


def rgb(hexa: str) -> tuple[int, int, int]:
    h = hexa.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def timeline(beats: list[dict]) -> list[dict]:
    """The kept stretches laid end to end: each with its frame count and first frame in the finished clip."""
    out, f0 = [], 0
    for b in beats:
        n = max(1, round((float(b["end"]) - float(b["start"])) * FPS))
        out.append({**b, "n": n, "f0": f0})
        f0 += n
    return out


def to_out(tl: list[dict], t: float) -> float | None:
    """A source time inside a kept stretch -> its time in the finished clip (None when that moment was cut)."""
    for s in tl:
        if float(s["start"]) <= t < float(s["start"]) + s["n"] / FPS:
            return s["f0"] / FPS + (t - float(s["start"]))
    return None


def words_out(tl: list[dict]) -> list[list]:
    """Every stretch's words on the finished clip's clock."""
    out = []
    for i, s in enumerate(tl):
        for w in s.get("words") or []:
            t0 = to_out([s], float(w[0]))
            if t0 is not None:
                out.append([t0, min(t0 + (float(w[1]) - float(w[0])), (s["f0"] + s["n"]) / FPS), w[2], i])
    return out


def full(clip: dict) -> bool:
    return clip.get("frame") == "full"


def sound_runs(tl: list[dict]) -> list[list[float]]:
    """[start, seconds] of each run of sound: stretches that follow each other in the source without a gap are one
    run (a picture cut under his voice), so no fade lands in the middle of a word."""
    runs: list[list[float]] = []
    for s in tl:
        if runs and abs(float(s["start"]) - (runs[-1][0] + runs[-1][1])) < 0.02:
            runs[-1][1] += s["n"] / FPS
        else:
            runs.append([float(s["start"]), s["n"] / FPS])
    return runs


def word_cards(words: list[list], dur: float, hold: float = 0.32, stops: tuple = (), lead: float = 0.0) -> list[dict]:
    """The full-frame subtitle: one word at a time, each from the moment it is said until the next word starts (or
    a short hold when a pause follows). A word that must not be shown (a swear word) leaves the screen empty.
    `stops`: where the sound jumps in the finished clip; a word never stays up across one, and never shows before
    one. `lead`: how long before it is spoken a word appears (the eye is ready when the ear gets it)."""
    ws = sorted(words)
    on = [max([float(w[0]) - lead, 0.0] + [x for x in stops if x <= float(w[0]) + 1e-6]) for w in ws]
    cards = []
    for i, w in enumerate(ws):
        txt = fs.clean(w[2])
        if not txt:
            continue
        t1 = min(float(w[1]) + hold, on[i + 1] if i + 1 < len(ws) else dur, dur,
                 *[x for x in stops if x > float(w[0]) + 1e-6])
        if t1 - on[i] > 0.02:
            cards.append({"t": [round(on[i], 3), round(t1, 3)], "words": [txt], "on": 0})
    return cards


def word_size(txt: str, size: int, stroke: int, pop: float = 1.0) -> int:
    """The biggest size up to `size` at which the word, popped and outlined, stays within the caption width."""
    while size > 48 and fs.line_w([(txt, fs.WHITE, size)]) * pop + 2 * stroke * pop + 8 > SUB_MAX_W:   # 8: the soft shadow
        size -= 2
    return size


def sub_cards(words: list[list], dur: float) -> list[dict]:
    """Small subtitle lines of at most three words, one picture per spoken word (the fill look's grouping, sized for
    this look). A line never runs across a cut."""
    cards, cur = [], []
    ws = [[w[0], w[1], fs.clean(w[2]), w[2], w[3] if len(w) > 3 else 0] for w in sorted(words)]

    def fits(g):
        return fs.line_w([(x, fs.WHITE, SUB_SIZE) for x in g], 14) + 12 <= SUB_MAX_W
    groups = []
    for w in ws:
        if w[2] is None:
            if cur and not (len(cur) == 1 and cur[0][2].lower().strip("!?,.") in fs.STRANDED):
                groups.append(cur)
            cur = []
            continue
        if cur and (len(cur) == 3 or w[4] != cur[-1][4] or w[0] - cur[-1][1] > 0.45 or cur[-1][3].rstrip()[-1:] in ".!?"
                    or not fits([x[2] for x in cur] + [w[2]])):
            groups.append(cur)
            cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    for gi, g in enumerate(groups):
        end = min(g[-1][1] + 0.3, groups[gi + 1][0][0] if gi + 1 < len(groups) else dur)
        for k, w in enumerate(g):
            t0 = w[0] if k else g[0][0]
            t1 = g[k + 1][0] if k + 1 < len(g) else end
            if t1 - t0 > 0.02:
                cards.append({"t": [round(t0, 3), round(t1, 3)], "words": [x[2] for x in g], "on": k})
    return cards


# ---------------- the effects (numpy, on the picture panel only)

def fx_glitch(p: np.ndarray, k: int, rng) -> np.ndarray:
    d = (26, 18, 12, 7, 4, 2)[min(k, 5)]
    out = p.copy()
    out[:, :, 2] = np.roll(p[:, :, 2], -d, axis=1)             # red left, blue right
    out[:, :, 0] = np.roll(p[:, :, 0], d, axis=1)
    for _ in range(max(1, 8 - k * 2)):                          # torn bands
        y = int(rng.integers(0, p.shape[0] - 100))
        hh = int(rng.integers(10, 96))
        out[y:y + hh] = np.roll(out[y:y + hh], int(rng.integers(-90, 90)) * (6 - k) // 6, axis=1)
    if k < 3:
        y = int(rng.integers(0, p.shape[0] - 60))
        out[y:y + 40] = 255 - out[y:y + 40]                     # one inverted band
    out[::3] = (out[::3] * 0.8).astype(np.uint8)                # scan lines
    return out


def fx_flash(p: np.ndarray, k: int) -> np.ndarray:
    a = (0.9, 0.6, 0.34, 0.16, 0.06)[min(k, 4)]
    return (p + (255 - p.astype(np.float32)) * a).astype(np.uint8)


def fx_flash_soft(p: np.ndarray, k: int) -> np.ndarray:
    a = (0.5, 0.3, 0.16, 0.07)[min(k, 3)]
    return (p + (255 - p.astype(np.float32)) * a).astype(np.uint8)


def ease(t: float) -> float:
    """Slow, fast, slow (0..1 -> 0..1)."""
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def soft(p: np.ndarray, sigma: float) -> np.ndarray:
    import cv2
    if sigma < 1.5:
        return p
    h, w = p.shape[:2]
    small = cv2.GaussianBlur(cv2.resize(p, (w // 4, h // 4), interpolation=cv2.INTER_AREA), (0, 0), sigma / 4)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)


def tr_slide(prev: np.ndarray, cur: np.ndarray, a: int, n: int, way: int = 1, smear: float = 1.0, up: bool = False) -> np.ndarray:
    """A push: the new shot slides in from the right (way=1) or the left (way=-1) and pushes the old one out, with
    the smear of a moving camera. `up`: it comes from below instead and pushes the old one out at the top.
    Frame `a` of `n`: neither end is the bare old or new shot's edge-on cut."""
    import cv2
    if up:                                                    # the same push, turned a quarter
        return np.ascontiguousarray(tr_slide(prev.transpose(1, 0, 2), cur.transpose(1, 0, 2), a, n, 1, smear).transpose(1, 0, 2))
    t = (a + 1) / (n + 1)
    w = cur.shape[1]
    sft = min(w, max(0, int(round(w * ease(t)))))
    out = np.empty_like(cur)
    if way > 0:
        out[:, :w - sft] = prev[:, sft:]
        out[:, w - sft:] = cur[:, :sft]
    else:
        out[:, sft:] = prev[:, :w - sft]
        out[:, :sft] = cur[:, w - sft:]
    k = int(w * 6 * t * (1 - t) / (n + 1) * smear) | 1        # how far the picture moves in this frame
    return cv2.blur(out, (k, 1)) if k > 2 else out


def tr_blur(prev: np.ndarray, cur: np.ndarray, a: int, n: int) -> np.ndarray:
    """A blur-in: the old shot melts into a blur and the new one sharpens out of it."""
    t = (a + 1) / (n + 1)
    out = soft(cur, 26 * (1 - t) ** 2)
    if a < 3:
        al = (a + 1) / 4
        out = (soft(prev, 26).astype(np.float32) * (1 - al) + out.astype(np.float32) * al).astype(np.uint8)
    return out


def tr_zoom(prev: np.ndarray, cur: np.ndarray, a: int) -> np.ndarray:
    """The first frames of a zoom-through: the old shot, still growing, dissolves into the new one (which
    arrives enlarged and settles: see the zoom factor in render)."""
    import cv2
    if a >= 3:
        return cur
    h, w = cur.shape[:2]
    z = 1 + 0.10 * (a + 1)
    M = np.float32([[z, 0, (1 - z) * w / 2], [0, z, (1 - z) * h / 2]])
    grown = cv2.warpAffine(prev, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    al = (a + 1) / 4
    return (grown.astype(np.float32) * (1 - al) + cur.astype(np.float32) * al).astype(np.uint8)


def render(root: Path, clip: dict) -> Path:
    import cv2
    src = next((p for p in (root / "source").glob(f"{clip['src']}.*") if p.suffix.lower() in (".mp4", ".mkv", ".mov", ".webm")), None)
    if not src:
        sys.exit(f"{clip['id']}: source/{clip['src']} not found")
    tl = timeline(clip["beats"])
    total = tl[-1]["f0"] + tl[-1]["n"]
    dur = total / FPS
    accent = rgb(clip.get("accent", "#00E676"))
    acc_bgr = np.array(accent[::-1], dtype=np.float32)
    whole = full(clip)
    PH = H if whole else PANEL_H                              # the picture's height in the frame
    for b in [clip] + tl:                                     # a stretch can have its own "crop" (the camera moved)
        if b.get("crop") and abs(b["crop"][2] / b["crop"][3] - W / PH) > 0.02:
            sys.exit(f"{clip['id']}: \"crop\" must be {W}:{PH} ({'9:16' if whole else '5:6 high'}), e.g. "
                     f"{'[x, 0, 608, 1080]' if whole else '[x, y, 1296, 1080]'}; got {b['crop'][2:]}")
    pics = {}
    for s in tl:                                              # B-roll: the picture of a stretch from another file
        if s.get("pic"):
            pp = next((p for p in (root / "source").glob(f"{s['pic']}.*") if p.suffix.lower() in (".mp4", ".mkv", ".mov", ".webm")), None)
            if not pp:
                sys.exit(f"{clip['id']}: source/{s['pic']} not found (B-roll)")
            pics[s["pic"]] = pp
    import zlib
    rng = np.random.default_rng(zlib.crc32(clip["id"].encode()) if clip.get("seed") is None else int(clip["seed"]))
    tmp = Path(tempfile.mkdtemp(prefix="fx_"))
    layout = []

    # ---- text: the headline box, then the subtitle cards (drawn once, pasted per frame)
    overlays = []                                             # (f0, f1, x, y, rgb float, alpha float)

    def add(img: Image.Image, card: str, t0: float, t1: float, timed: bool = True) -> list[int]:
        bb = img.getbbox()
        a = np.asarray(img.crop(bb), dtype=np.float32)
        overlays.append((round(t0 * FPS), round(t1 * FPS), bb[0], bb[1], a[:, :, 2::-1].copy(), a[:, :, 3:4] / 255.0))
        layout.append({"card": card, "box": list(bb), **({"t": [round(t0, 3), round(t1, 3)]} if timed else {})})
        return list(bb)

    hook = fs.hook_lines(clip)
    panel_y = 440
    if hook:
        img, d = fs.canvas()
        size = 58
        while size > 40 and max(fs.line_w([(h, fs.BLACK, size)], 14) for h in hook) > W - 150:
            size -= 2
        step, pad = int(size * 1.16), 22
        bw = int(max(fs.line_w([(h, fs.BLACK, size)], 14) for h in hook)) + 2 * pad + 12
        top = int(clip.get("headline_y", fs.HEADLINE_Y))
        bh = step * len(hook) + 2 * pad - int(size * 0.16)
        x0 = (W - bw) // 2
        d.rounded_rectangle([x0, top, x0 + bw, top + bh], 18, fill=(252, 252, 252, 255))
        for k, h in enumerate(hook):
            d.text((W / 2, top + pad + step * k + size * 0.5), h, font=fs.font(size), fill=(12, 12, 14), anchor="mm")
        add(img, "hook", 0, dur, timed=False)
        panel_y = (top + bh + 18) // 2 * 2
    panel_y = 0 if whole else int(clip.get("panel_y", panel_y))
    sub_y = int(clip.get("sub_y", 1300)) if whole else panel_y + PANEL_H + 74
    if whole:                                                 # one bold word at a time, popping in over two frames
        base, stroke = int(clip.get("sub_size", 112)), 10
        pop = tuple(float(v) for v in clip.get("sub_pop", POP))  # (0.82, 0.92): it grows in instead of landing big
        key = {str(x).upper() for x in clip.get("emph") or []}  # two or three key words: white and bigger
        stops, t_ = [], 0.0
        for _, d_ in sound_runs(tl):
            t_ += d_
            stops.append(round(t_, 4))
        for i, c in enumerate(word_cards(words_out(tl), dur, float(clip.get("sub_hold", 0.32)), tuple(stops),
                                         float(clip.get("sub_lead", 0.0)))):
            txt = c["words"][0]
            big = txt.strip("?!") in key
            size = word_size(txt, int(base * (1.16 if big else 1.0)), stroke, max(1.0, *pop))
            f0, f1 = round(c["t"][0] * FPS), round(c["t"][1] * FPS)
            steps = [(f0 + k, f0 + k + 1, pop[k]) for k in range(len(pop)) if f0 + k < f1 - 1] + [(min(f0 + len(pop), f1 - 1), f1, 1.0)]
            for k, (a, b, sc) in enumerate(steps):
                img, d = fs.canvas()
                sz = int(size * sc)
                d.text((W / 2 + 4, sub_y + 6), txt, font=fs.font(sz), fill=(0, 0, 0, 150), anchor="mm",
                       stroke_width=int(stroke * sc), stroke_fill=(0, 0, 0, 150))
                d.text((W / 2, sub_y), txt, font=fs.font(sz), fill=fs.WHITE if big else accent, anchor="mm", stroke_width=int(stroke * sc),
                       stroke_fill=(10, 10, 12))
                box = add(img, f"cap_{i}", a / FPS, b / FPS)
                if k:                                         # one card in layout.json per word: its biggest box
                    layout.pop()
                    first = next(x for x in layout if x["card"] == f"cap_{i}")
                    first["t"][1] = round(b / FPS, 3)
                    first["box"] = [min(first["box"][0], box[0]), min(first["box"][1], box[1]),
                                    max(first["box"][2], box[2]), max(first["box"][3], box[3])]
    else:
        for i, c in enumerate(sub_cards(words_out(tl), dur)):
            img, d = fs.canvas()
            parts = [(w, accent if k == c["on"] else fs.WHITE, SUB_SIZE) for k, w in enumerate(c["words"])]
            fs.line(d, sub_y, parts, 6, 14)
            add(img, f"cap_{i}", *c["t"])

    # ---- the effect events on the finished clip's clock
    events = [(s["f0"], s.get("in", "cut")) for s in tl if s.get("in", "cut") != "cut" and s["f0"] > 0]
    for t, kind in clip.get("hits") or []:
        to = to_out(tl, float(t))
        if to is not None:
            events.append((round(to * FPS), kind))
    shake = {}                                                # frame -> (dx, dy)
    for f0, kind in events:
        if kind == "shake":
            for k in range(IN_LEN["shake"]):
                amp = 22 * (1 - k / IN_LEN["shake"])
                shake[f0 + k] = (float(rng.uniform(-amp, amp)), float(rng.uniform(-amp, amp)))

    # ---- the sound: the kept stretches end to end, 10 ms fades at the joins, nothing sped up
    wav = tmp / "a.wav"
    parts, lab = [], []
    runs = sound_runs(tl)
    for i, (a0, d_) in enumerate(runs):
        out_d = 0.08 if i == len(runs) - 1 else 0.01           # the last word fades, it is never chopped
        parts.append(f"[0:a]atrim=start={a0:.4f}:duration={d_:.4f},asetpts=PTS-STARTPTS,"
                     f"afade=t=in:d=0.01,afade=t=out:st={max(0.0, d_ - out_d):.4f}:d={out_d}[a{i}]")
        lab.append(f"[a{i}]")
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-filter_complex",
                        ";".join(parts) + f";{''.join(lab)}concat=n={len(lab)}:v=0:a=1[a]", "-map", "[a]", "-ar", "48000", str(wav)],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"ffmpeg (sound) failed for {clip['id']}:\n{r.stderr[-800:]}")

    out = root / "clips" / f"{clip['id']}.mp4"
    out.parent.mkdir(exist_ok=True)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "15",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart",
                            "-shortest", str(out)], stdin=subprocess.PIPE)
    yy = np.linspace(-1, 1, PH, dtype=np.float32)[:, None]
    xx = np.linspace(-1, 1, W, dtype=np.float32)[None, :]
    vignette = (1 - 0.22 * np.clip(xx ** 2 + yy ** 2 - 0.55, 0, 1))[:, :, None]
    if whole:                                                 # darker towards the top and bottom, where the apps draw
        rows = np.arange(H, dtype=np.float32)[:, None, None]
        vignette = vignette * (1 - 0.30 * np.clip((230 - rows) / 230, 0, 1)) * (1 - 0.42 * np.clip((rows - 1380) / 540, 0, 1))
    lut = np.clip((np.arange(256, dtype=np.float32) - 128) * 1.09 + 130, 0, 255).astype(np.uint8)
    base_bg = np.array([16, 11, 11], dtype=np.float32)        # BGR
    f = 0
    before = None
    for s in tl:
        cx, cy, cw, ch = [int(v) for v in (s.get("crop") or clip["crop"])]
        speed = float(s.get("pic_speed", 1.0)) if s.get("pic") else 1.0
        dec = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{float(s.get('pic_start', s['start']) if s.get('pic') else s['start']):.4f}",
                                "-t", f"{(s['n'] / FPS + 0.2) * speed:.4f}", "-i", str(pics[s["pic"]] if s.get("pic") else src),
                                "-vf", (f"setpts=PTS/{speed}," if speed != 1.0 else "") + f"fps={FPS},crop={cw}:{ch}:{cx}:{cy}",
                                "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                               stderr=subprocess.DEVNULL,
                               stdout=subprocess.PIPE)
        zoom0 = float(s.get("zoom", 1.0))
        fx_, fy_ = s.get("focus") or (clip.get("focus") if not s.get("pic") else None) or [0.5, 0.5]
        push = float(s.get("push", clip.get("push", 0.035)))
        last = None
        arrive = s.get("in", "cut") if s["f0"] > 0 else "cut"  # how this stretch arrives
        for k in range(s["n"]):
            raw = dec.stdout.read(cw * ch * 3)
            if len(raw) == cw * ch * 3:
                last = np.frombuffer(raw, dtype=np.uint8).reshape(ch, cw, 3)
            if last is None:
                sys.exit(f"{clip['id']}: no picture decoded at {s['start']} s of {src.name}")
            z = zoom0 * (1 + push * k / max(1, s["n"] - 1))
            active = [(kind, f - e0) for e0, kind in events if 0 <= f - e0 < IN_LEN.get(kind, 0)]
            for kind, a in active:
                if kind == "zoom":                             # arrives enlarged and settles, slowing down
                    z *= 1 + 0.24 * (1 - a / IN_LEN[kind]) ** 3
                elif kind == "punch":
                    z *= 1 + 0.14 * (1 - a / IN_LEN[kind]) ** 2
            rw, rh = cw / z, ch / z
            x0 = min(max(0.0, fx_ * cw - rw / 2), cw - rw)
            y0 = min(max(0.0, fy_ * ch - rh / 2), ch - rh)
            dx, dy = shake.get(f, (0.0, 0.0))
            sc = W / rw
            M = np.float32([[sc, 0, -x0 * sc + dx], [0, sc, -y0 * sc + dy]])
            p = cv2.warpAffine(last, M, (W, PH), flags=cv2.INTER_CUBIC if whole else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            if whole:                                         # the crop is enlarged about twice: bring the edges back
                p = cv2.addWeighted(p, 1.4, cv2.GaussianBlur(p, (0, 0), 2.0), -0.4, 0)
            p = cv2.LUT(p, lut)
            small = cv2.GaussianBlur(cv2.resize(p, (W // 4, PH // 4), interpolation=cv2.INTER_AREA), (0, 0), 9)
            glow = cv2.resize(small, (W, PH), interpolation=cv2.INTER_LINEAR).astype(np.float32)
            pf = 255 - (255 - p.astype(np.float32)) * (255 - glow * 0.26) / 255      # a soft bloom (screen)
            p = np.clip(pf * vignette, 0, 255).astype(np.uint8)
            clean = p
            hit = 0.0
            for kind, a in active:
                if kind == "glitch":
                    p = fx_glitch(p, a, rng)
                elif kind == "flash":
                    p = fx_flash(p, a)
                elif kind == "flash_soft":
                    p = fx_flash_soft(p, a)
                elif kind in SMOOTH and kind == arrive and a == k and before is not None:
                    if kind == "slide":
                        p = tr_slide(before, p, a, IN_LEN[kind], int(s.get("way", 1)))
                    elif kind == "slide_up":
                        p = tr_slide(before, p, a, IN_LEN[kind], up=True)
                    elif kind == "whip":
                        p = tr_slide(before, p, a, IN_LEN[kind], int(s.get("way", -1)), 1.7)
                    elif kind == "blur":
                        p = tr_blur(before, p, a, IN_LEN[kind])
                    else:
                        p = tr_zoom(before, p, a)
                hit = max(hit, 1 - a / IN_LEN[kind])
            # the frame: a dark blur of the picture behind everything, brighter for a moment on a hit
            if whole:
                frame = p.astype(np.float32)
            else:
                bg = cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC).astype(np.float32)
                frame = np.clip(base_bg + cv2.GaussianBlur(bg, (0, 0), 24) * (0.13 + 0.25 * hit), 0, 255)
                frame[panel_y:panel_y + PANEL_H] = p
                line_a = 0.55 + 0.45 * hit                     # accent lines: top edge, and a bottom one that fills
                frame[panel_y - 4:panel_y] = frame[panel_y - 4:panel_y] * (1 - line_a) + acc_bgr * line_a
                yb = panel_y + PANEL_H
                frame[yb:yb + 6] = 34
                frame[yb:yb + 6, :int(W * (f + 1) / total)] = acc_bgr
            for o0, o1, ox, oy, col, al in overlays:
                if o0 <= f < o1:
                    reg = frame[oy:oy + col.shape[0], ox:ox + col.shape[1]]
                    reg[:] = reg * (1 - al) + col * al
            enc.stdin.write(frame.astype(np.uint8).tobytes())
            f += 1
        before = clean                                        # the last frame of this shot, for the next transition
        dec.stdout.close()
        dec.wait()
    enc.stdin.close()
    if enc.wait():
        sys.exit(f"ffmpeg (encode) failed for {clip['id']}")

    if not whole:
        layout.append({"card": "face", "protected": "face", "box": [0, panel_y, W, panel_y + PANEL_H]})
    elif clip.get("face"):                                    # where his face is in the full frame: no text there
        layout.append({"card": "face", "protected": "face", "box": [int(v) for v in clip["face"]]})
    lp = root / "clips" / "layout.json"
    lay = fs.load(lp, {})
    lay[clip["id"]] = layout
    lp.write_text(json.dumps(lay, indent=1), encoding="utf-8")
    mb = out.stat().st_size / 1e6
    sizes = fs.load(root / "clips" / "sizes.json", {})
    sizes[clip["id"]] = {"mb": round(mb, 1), "seconds": round(dur, 1), "upload": "claude" if mb * 1e6 <= 10 * 1024 * 1024 else "manual"}
    (root / "clips" / "sizes.json").write_text(json.dumps(sizes, indent=1), encoding="utf-8")
    used = fs.load(root / "clips" / "host_used.json", {})
    used[clip["id"]] = {"host": False, "voice": False, "corner": None, "ai": False}
    (root / "clips" / "host_used.json").write_text(json.dumps(used, indent=1), encoding="utf-8")
    kinds = [k for _, k in events]
    print(f"made {out.name}: {dur:.1f}s, effects edit{' (full frame)' if whole else ''}, {len(tl)} stretches"
          f"{' (%d B-roll)' % sum(1 for s in tl if s.get('pic')) if pics else ''}, {len(kinds)} effect hits "
          f"({', '.join(f'{kinds.count(k)} {k}' for k in sorted(set(kinds)))}), {mb:.1f} MB, no host")
    return out


def main() -> None:
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    root = campaign.resolve(a[0])
    want = [x for x in a[1:] if not x.startswith("--")]
    for c in fs.load(root / "edit.json", []):
        if wants(c) and (not want or any(c["id"].startswith(w) for w in want)):
            render(root, c)


if __name__ == "__main__":
    main()
