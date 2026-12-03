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
     "in": how the stretch arrives: "cut" (default), "flash", "glitch", "zoom" (a snap zoom), "whip", "shake",
     "push": 0.05 (a slow push-in over the stretch)}
  "hits": [[source time, "flash" | "glitch" | "shake" | "punch"], ...] effects on a word inside a stretch
  "accent": "#00E676" (subtitle highlight, line and glow)
No transition sounds (no whoosh, in any clip). No text on the picture. The voice is his own: stretches are joined
with 10 ms fades and nothing is sped up.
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
IN_LEN = {"cut": 0, "flash": 5, "glitch": 6, "zoom": 6, "whip": 5, "shake": 7, "punch": 7}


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


def fx_whip(p: np.ndarray, k: int) -> np.ndarray:
    import cv2
    blur = (161, 101, 55, 25, 9)[min(k, 4)]
    shift = (420, 190, 80, 28, 8)[min(k, 4)]
    return np.roll(cv2.blur(p, (blur, 1)), shift, axis=1)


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
    for b in [clip] + tl:                                     # a stretch can have its own "crop" (the camera moved)
        if b.get("crop") and abs(b["crop"][2] / b["crop"][3] - W / PANEL_H) > 0.02:
            sys.exit(f"{clip['id']}: \"crop\" must be {W}:{PANEL_H} (5:6 high), e.g. [x, y, 1296, 1080]; got {b['crop'][2:]}")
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
    panel_y = int(clip.get("panel_y", panel_y))
    sub_y = panel_y + PANEL_H + 74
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
    for i, s in enumerate(tl):
        d_ = s["n"] / FPS
        parts.append(f"[0:a]atrim=start={float(s['start']):.4f}:duration={d_:.4f},asetpts=PTS-STARTPTS,"
                     f"afade=t=in:d=0.01,afade=t=out:st={max(0.0, d_ - 0.01):.4f}:d=0.01[a{i}]")
        lab.append(f"[a{i}]")
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-filter_complex",
                        ";".join(parts) + f";{''.join(lab)}concat=n={len(tl)}:v=0:a=1[a]", "-map", "[a]", "-ar", "48000", str(wav)],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"ffmpeg (sound) failed for {clip['id']}:\n{r.stderr[-800:]}")

    out = root / "clips" / f"{clip['id']}.mp4"
    out.parent.mkdir(exist_ok=True)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "15",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart",
                            "-shortest", str(out)], stdin=subprocess.PIPE)
    yy = np.linspace(-1, 1, PANEL_H, dtype=np.float32)[:, None]
    xx = np.linspace(-1, 1, W, dtype=np.float32)[None, :]
    vignette = (1 - 0.22 * np.clip(xx ** 2 + yy ** 2 - 0.55, 0, 1))[:, :, None]
    lut = np.clip((np.arange(256, dtype=np.float32) - 128) * 1.09 + 130, 0, 255).astype(np.uint8)
    base_bg = np.array([16, 11, 11], dtype=np.float32)        # BGR
    f = 0
    for s in tl:
        cx, cy, cw, ch = [int(v) for v in (s.get("crop") or clip["crop"])]
        dec = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{float(s['start']):.4f}", "-t", f"{s['n'] / FPS + 0.2:.4f}", "-i", str(src),
                                "-vf", f"fps={FPS},crop={cw}:{ch}:{cx}:{cy}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                               stderr=subprocess.DEVNULL,
                               stdout=subprocess.PIPE)
        zoom0 = float(s.get("zoom", 1.0))
        fx_, fy_ = s.get("focus") or clip.get("focus") or [0.5, 0.5]
        push = float(s.get("push", clip.get("push", 0.035)))
        last = None
        for k in range(s["n"]):
            raw = dec.stdout.read(cw * ch * 3)
            if len(raw) == cw * ch * 3:
                last = np.frombuffer(raw, dtype=np.uint8).reshape(ch, cw, 3)
            if last is None:
                sys.exit(f"{clip['id']}: no picture decoded at {s['start']} s of {src.name}")
            z = zoom0 * (1 + push * k / max(1, s["n"] - 1))
            active = [(kind, f - e0) for e0, kind in events if 0 <= f - e0 < IN_LEN.get(kind, 0)]
            for kind, a in active:
                if kind in ("zoom", "punch"):
                    z *= 1 + (0.30 if kind == "zoom" else 0.14) * (1 - a / IN_LEN[kind]) ** 2
            rw, rh = cw / z, ch / z
            x0 = min(max(0.0, fx_ * cw - rw / 2), cw - rw)
            y0 = min(max(0.0, fy_ * ch - rh / 2), ch - rh)
            dx, dy = shake.get(f, (0.0, 0.0))
            sc = W / rw
            M = np.float32([[sc, 0, -x0 * sc + dx], [0, sc, -y0 * sc + dy]])
            p = cv2.warpAffine(last, M, (W, PANEL_H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            p = cv2.LUT(p, lut)
            small = cv2.GaussianBlur(cv2.resize(p, (W // 4, PANEL_H // 4), interpolation=cv2.INTER_AREA), (0, 0), 9)
            glow = cv2.resize(small, (W, PANEL_H), interpolation=cv2.INTER_LINEAR).astype(np.float32)
            pf = 255 - (255 - p.astype(np.float32)) * (255 - glow * 0.26) / 255      # a soft bloom (screen)
            p = np.clip(pf * vignette, 0, 255).astype(np.uint8)
            hit = 0.0
            for kind, a in active:
                if kind == "glitch":
                    p = fx_glitch(p, a, rng)
                elif kind == "flash":
                    p = fx_flash(p, a)
                elif kind == "whip":
                    p = fx_whip(p, a)
                hit = max(hit, 1 - a / IN_LEN[kind])
            # the frame: a dark blur of the picture behind everything, brighter for a moment on a hit
            bg = cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC).astype(np.float32)
            frame = np.clip(base_bg + cv2.GaussianBlur(bg, (0, 0), 24) * (0.13 + 0.25 * hit), 0, 255)
            frame[panel_y:panel_y + PANEL_H] = p
            line_a = 0.55 + 0.45 * hit                         # accent lines: top edge, and a bottom one that fills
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
        dec.stdout.close()
        dec.wait()
    enc.stdin.close()
    if enc.wait():
        sys.exit(f"ffmpeg (encode) failed for {clip['id']}")

    layout.append({"card": "face", "protected": "face", "box": [0, panel_y, W, panel_y + PANEL_H]})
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
    print(f"made {out.name}: {dur:.1f}s, effects edit, {len(tl)} stretches, {len(kinds)} effect hits "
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
