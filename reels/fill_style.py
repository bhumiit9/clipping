r"""The "fill" look for streamer clips: facecam on top, the game filling the rest, big word captions on the game.

usage: fill_style.py <campaign> [clip ids] [--no-host]

Asked for by the user on 2 Dec 2026 for @frameloots on Instagram, after his 27 Nov Reel ("Lucia died and he lost
it"): "make frame like this ... the captions are different also ... make the host small circle for the first 3-4
seconds on the video in side somewhere". What that Reel looks like, and what this draws (1080x1920):
  facecam   full width on top (y 0-698), cropped to fill
  hook      two short lines in white capitals with a black outline along the bottom of the facecam, the whole clip
  game      fills everything below a thin line (y 702-1908), cropped to fill: "game_x" picks the part shown
  captions  the creator's words on the upper third of the game, 2-3 at a time, in capitals; the word being said is
            yellow and a little bigger. Swear words and violent words are never shown (edit_viral.py's lists)
  handle    the creator's handle in a dark pill on the game ("logo": true adds a purple block with a play mark;
            Reach pools ban logos, so it is off unless a clip asks)
  end card  "FULL STREAM ON TWITCH" and the address under the facecam for the last second
  bar       a yellow progress bar along the bottom
  host      "host_circle": the page's reaction video in a small circle in a corner for the first 3-4 seconds
            (--no-host leaves it out: an AI-generated host can't go on a Reach campaign post)
One unbroken stretch of one source, like every clip (no cuts, no joins): start, end, nothing else.

Clips are listed in <campaign>\fill.json:
  [{"id": "L4_wasted_rage", "src": "m07", "start": 51.7, "end": 72.2, "cam": [0.01, 0, 0.25, 0.26],
    "game_x": 500, "hook": ["LACY GOT WASTED", "AND HE LOST IT"], "words": [[52.6, 53.0, "NO!"], ...],
    "handle": "@lacy", "end_card": ["FULL STREAM ON TWITCH", "twitch.tv/lacy"],
    "host_circle": {"video": "hosts/frameloots/reactions/shock_male_trim.mp4", "crop": [50, 240, 620],
                    "at": [36, 738], "size": 236, "until": 3.7}}]
Writes clips\<id>.mp4 (and clips\<id>_nohost.mp4 with --no-host) plus clips\<id>.fill.json with every text box.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import campaign  # noqa: E402
import fonts  # noqa: E402
from edit_viral import VIOLENT_CAPTION, explicit  # noqa: E402

W, H, FPS = 1080, 1920, 30
CAM_H, LINE, BAR = 698, 4, 12
GAME_Y = CAM_H + LINE
GAME_H = H - GAME_Y - BAR                     # 1206
YELLOW, WHITE, BLACK = (255, 221, 0), (255, 255, 255), (0, 0, 0)
CAP_Y = GAME_Y + int(0.30 * GAME_H)           # centre line of the captions: the upper third of the game
SAFE_BOTTOM = 1497                            # Instagram's own caption block starts under this
_MONT = "/usr/share/fonts/opentype/montserrat/Montserrat-Black.otf"
FONT = os.environ.get("CLIPPER_FONT_FILL") or (_MONT if Path(_MONT).exists() else fonts.font("black"))


def font(size: int):
    return ImageFont.truetype(FONT, size) if FONT else ImageFont.load_default()


def canvas():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def line(d, cy: int, parts: list[tuple[str, tuple, int]], stroke: int, gap: int = 18) -> list[int]:
    """One centred line of words, each with its own colour and size. Returns its box [x0, y0, x1, y1]."""
    fs = [font(s) for _, _, s in parts]
    ws = [d.textlength(t, font=f) for (t, _, _), f in zip(parts, fs)]
    total = sum(ws) + gap * (len(parts) - 1)
    x, top, bot = (W - total) / 2, cy, cy
    for (t, col, s), f, w in zip(parts, fs, ws):
        d.text((x, cy), t, font=f, fill=col, stroke_width=stroke, stroke_fill=BLACK, anchor="lm")
        top, bot = min(top, cy - s * 0.5), max(bot, cy + s * 0.5)
        x += w + gap
    return [int((W - total) / 2 - stroke), int(top - stroke), int((W + total) / 2 + stroke), int(bot + stroke)]


def clean(word: str) -> str | None:
    """A caption word in capitals, or None when it must not be shown (swear words, violent words)."""
    core = re.sub(r"[^\w'%]", "", word).lower()
    if not core or explicit(core) or core in VIOLENT_CAPTION:
        return None
    return word.strip().strip(",.").upper()


def cards(words: list, s0: float, dur: float) -> list[dict]:
    """Group the words into cards of at most three (a pause or a full stop starts a new one). Each card is on from
    its first word to its last (held a moment, never into the next card), one picture per word being said."""
    ws = [[w[0] - s0, w[1] - s0, clean(w[2]), w[2]] for w in sorted(words) if 0 <= w[0] - s0 < dur]
    groups, cur = [], []
    for k, w in enumerate(ws):
        if w[2] is None:                       # a word that isn't shown also ends the card: no "JUST ... RAGE" gap
            if cur:
                groups.append(cur)
            cur = []
            continue
        if cur and (len(cur) == 3 or w[0] - cur[-1][1] > 0.55 or re.search(r"[.!?]$", cur[-1][3])):
            groups.append(cur)
            cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    out = []
    for gi, g in enumerate(groups):
        end = min(g[-1][1] + 0.35, groups[gi + 1][0][0] if gi + 1 < len(groups) else dur)
        for k, w in enumerate(g):
            t0 = w[0] if k else g[0][0]
            t1 = g[k + 1][0] if k + 1 < len(g) else end
            if t1 - t0 > 0.02:
                out.append({"t": [round(t0, 3), round(t1, 3)], "words": [x[2] for x in g], "on": k})
    return out


def circle_mask(size: int, tmp: Path) -> tuple[Path, Path]:
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).ellipse([0, 0, size - 1, size - 1], fill=255)
    ring = Image.new("RGBA", (size + 12, size + 12), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse([3, 3, size + 8, size + 8], outline=WHITE, width=6)
    m.save(tmp / "mask.png")
    ring.save(tmp / "ring.png")
    return tmp / "mask.png", tmp / "ring.png"


def render(root: Path, c: dict, with_host: bool = True) -> Path:
    src = root / "source" / f"{c['src']}.mp4"
    s0, dur = float(c["start"]), float(c["end"]) - float(c["start"])
    pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                    "stream=width,height", "-of", "json", str(src)], capture_output=True, text=True).stdout)
    sw, sh = pr["streams"][0]["width"], pr["streams"][0]["height"]
    cx, cy, cw, ch = (c["cam"][0] * sw, c["cam"][1] * sh, c["cam"][2] * sw, c["cam"][3] * sh)
    want = W / CAM_H                              # crop the facecam to the panel's shape, centred
    if cw / ch > want:
        nx = ch * want
        cx, cw = cx + (cw - nx) / 2, nx
    else:
        ny = cw / want
        cy, ch = cy + (ch - ny) * float(c.get("cam_focus_y", 0.5)), ny
    gw = sh * W / GAME_H                          # the game: full height, the width that fills the panel
    gx = min(max(0, float(c.get("game_x", (sw - gw) / 2))), sw - gw)
    tmp = Path(tempfile.mkdtemp(prefix="fill_"))
    layout, inputs, chain = [], [], []
    host = c.get("host_circle") if with_host else None

    def add(img: Image.Image, name: str, t0: float, t1: float, box: list[int] | None) -> None:
        p = tmp / f"{len(inputs):03d}_{name}.png"
        img.save(p)
        inputs.append((p, t0, t1))
        if box:
            layout.append({"name": name, "box": box, "t": [round(t0, 3), round(t1, 3)]})

    hook = [h.upper() for h in c.get("hook") or []][:2]
    if hook:
        img, d = canvas()
        boxes = [line(d, CAM_H - 128 + 68 * k + (68 if len(hook) == 1 else 0), [(h, WHITE, 56)], 7) for k, h in enumerate(hook)]
        add(img, "hook", 0, dur, [min(b[0] for b in boxes), boxes[0][1], max(b[2] for b in boxes), boxes[-1][3]])
    end = c.get("end_card")
    end_t = dur - float(c.get("end_card_s", 1.2)) if end else dur
    for k, card in enumerate(cards(c.get("words") or [], s0, end_t)):
        img, d = canvas()
        parts = [(w, YELLOW if i == card["on"] else WHITE, 92 if i == card["on"] else 80) for i, w in enumerate(card["words"])]
        box = line(d, CAP_Y, parts, 9)
        if box[2] - box[0] > W - 80:              # too wide for the screen: smaller, never off the edge
            img, d = canvas()
            box = line(d, CAP_Y, [(w, col, int(s * 0.8)) for w, col, s in parts], 8)
        add(img, f"cap{k}", card["t"][0], min(card["t"][1], end_t), box)
    if c.get("handle"):
        img, d = canvas()
        f = font(40)
        tw = d.textlength(c["handle"], font=f)
        logo = 96 if c.get("logo") else 0
        pw, ph = int(tw) + 72 + logo, 96
        x0, y0 = (W - pw) // 2, int(c.get("handle_y", SAFE_BOTTOM - 8 - ph))
        d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], 16, fill=(14, 14, 18, 235))
        if logo:
            d.rounded_rectangle([x0, y0, x0 + logo, y0 + ph], 16, fill=(145, 70, 255, 255))
            d.polygon([(x0 + 36, y0 + 28), (x0 + 36, y0 + 68), (x0 + 68, y0 + 48)], fill=WHITE)
        d.text((x0 + logo + 36, y0 + ph // 2), c["handle"], font=f, fill=WHITE, anchor="lm")
        add(img, "handle", 0, dur, [x0, y0, x0 + pw, y0 + ph])
    if end:
        img, d = canvas()
        b1 = line(d, GAME_Y + 92, [(end[0].upper(), WHITE, 50)], 6)
        b2 = line(d, GAME_Y + 160, [(end[1], YELLOW, 44)], 6) if len(end) > 1 else b1
        add(img, "end_card", end_t, dur, [min(b1[0], b2[0]), b1[1], max(b1[2], b2[2]), b2[3]])

    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{s0:.3f}", "-t", f"{dur:.3f}", "-i", str(src)]
    for p, _, _ in inputs:
        cmd += ["-loop", "1", "-t", f"{dur:.3f}", "-i", str(p)]
    fc = [f"[0:v]fps={FPS},split=2[a][b]",
          f"[a]crop={cw:.0f}:{ch:.0f}:{cx:.0f}:{cy:.0f},scale={W}:{CAM_H}:flags=lanczos,setsar=1[cam]",
          f"[b]crop={gw:.0f}:{sh}:{gx:.0f}:0,scale={W}:{GAME_H}:flags=lanczos,setsar=1[game]",
          f"color=c=0x8a93a3:s={W}x{LINE}:r={FPS}:d={dur:.3f}[ln]",
          f"color=c=0x1a1a1a:s={W}x{BAR}:r={FPS}:d={dur:.3f}[track]",
          f"color=c=0xFFDD00:s={W}x{BAR}:r={FPS}:d={dur:.3f}[fill]",
          "[cam][ln][game][track]vstack=inputs=4[v0]",
          f"[v0][fill]overlay=x='-W+W*t/{dur:.3f}':y={H - BAR}[v1]"]
    last = "v1"
    for k, (_, t0, t1) in enumerate(inputs):
        fc.append(f"[{last}][{k + 1}:v]overlay=0:0:enable='gte(t,{t0:.3f})*lt(t,{t1:.3f})'[o{k}]")
        last = f"o{k}"
    if host:
        n = len(inputs) + 1
        size, (hx, hy), until = int(host.get("size", 236)), host.get("at", [36, GAME_Y + 36]), float(host.get("until", 3.7))
        mask, ring = circle_mask(size, tmp)
        x, y, s = host.get("crop", [0, 0, 720])
        cmd += ["-i", str(ROOT / host["video"]), "-loop", "1", "-t", f"{dur:.3f}", "-i", str(mask),
                "-loop", "1", "-t", f"{dur:.3f}", "-i", str(ring)]
        fc += [f"[{n}:v]fps={FPS},crop={s}:{s}:{x}:{y},scale={size}:{size}:flags=lanczos,format=rgba[hv]",
               f"[{n + 1}:v]format=gray,scale={size}:{size}[hm]", "[hv][hm]alphamerge[hc]",
               f"[{last}][hc]overlay={hx}:{hy}:enable='lt(t,{until:.3f})':eof_action=pass[h1]",
               f"[h1][{n + 2}:v]overlay={hx - 6}:{hy - 6}:enable='lt(t,{until:.3f})'[h2]"]
        last = "h2"
        layout.append({"name": "host_circle", "box": [hx, hy, hx + size, hy + size], "t": [0, until]})
    out = root / "clips" / (f"{c['id']}.mp4" if with_host or not c.get("host_circle") else f"{c['id']}_nohost.mp4")
    out.parent.mkdir(exist_ok=True)
    cmd += ["-filter_complex", ";".join(fc), "-map", f"[{last}]", "-map", "0:a", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-c:v", "libx264", "-preset", "slow", "-crf", "15", "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac",
            "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-t", f"{dur:.3f}", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"ffmpeg failed for {c['id']}:\n{r.stderr[-1500:]}")
    out.with_suffix(".fill.json").write_text(json.dumps({
        "id": c["id"], "src": c["src"], "span": [s0, s0 + dur], "panels": {"cam": [0, 0, W, CAM_H], "game": [0, GAME_Y, W, GAME_Y + GAME_H]},
        "cards": layout}, indent=1, ensure_ascii=False), encoding="utf-8")
    return out


def main() -> None:
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    root = campaign.resolve(a[0])
    want = [x for x in a[1:] if not x.startswith("--")]
    for c in json.loads((root / "fill.json").read_text(encoding="utf-8")):
        if want and c["id"] not in want:
            continue
        print("wrote", render(root, c, with_host="--no-host" not in a))


if __name__ == "__main__":
    main()
