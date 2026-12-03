r"""Put a clip on a green-screen room frame: the clip plays on the room's screen, the room is lit by the clip.

usage: screen_frame.py <campaign> [clip ids]      (edit_viral.py calls this for every "layout": "screen" clip)

Made for @loudclipps' frame D (reels\frames\real\loud_green_d.png, the user's pick on 2 Dec 2026: a near-black
vertical room with one landscape green screen; measurements in loud_green.json). What it draws (1080x1920):
  room      the frame picture, scaled to 1080x1920
  screen    the clip, one unbroken stretch, fitted to the screen without stretching: it fills the screen's width
            and the part that does not fit is cropped ("crop_y": the top of the band taken from a vertical clip,
            in source pixels; default the middle; "crop_h": a taller band, shown whole with black at the sides,
            when the subject moves more than the wide band holds; "fit": "whole": the whole picture, nothing
            cut, fitted inside the screen with a soft dark blur of itself filling the rest). The green is keyed out with a tolerance (image generators
            never give exact #00FF00), with a soft edge so the screen's rim stays clean
  glow      the green light the frame has on its floor and wall is taken out and put back in the clip's own
            colours, moving with the clip (the same idea as the desk frames' OLED look)
  hook      above the screen, the whole clip (text only from the campaign's own list when it has one: rules.json
            "onscreen_text"): one small line, or with "hook_style": "big" the same words in big capitals on two or
            three lines with the *marked* words in yellow ("hook_lines" picks the breaks)
  host      the page's drawn host below the screen at the left with its one line beside it for the first seconds
            (plan\host_lines.json "intro"), captions only; off when the campaign's host is off or the clip says
            "host": false
No captions over singing: lyrics are never put on screen. No text on the screen itself (finish.py checks it).
The frame pictures are AI-generated (the user's own): never for a campaign whose rules ban AI visuals; this
refuses a campaign with "ai_visuals_banned".

edit.json: {"id": ..., "layout": "screen", "frame": "loud_green_d", "hook": "*These 2 voices* together",
            "crop_y": 350, "beats": [{"src": ..., "start": ..., "end": ...}]}
Writes clips\<id>.mp4 and the clip's text boxes into clips\layout.json for finish.py and frame_check.py.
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
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import campaign  # noqa: E402
import host as hostmod  # noqa: E402

W, H, FPS = 1080, 1920, 30
REAL = HERE / "frames" / "real"
HOST_SIZE, HOST_GAP = 116, 28


def load(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:  # noqa: BLE001
        return default


def wants(clip: dict) -> bool:
    return clip.get("layout") == "screen"


def room_layers(name: str, tmp: Path) -> dict:
    """The frame as three pictures at 1080x1920: the room with its green light taken out and a hole where the
    screen is (room.png), how much screen light each point of the room gets (glow.png), and the screen's box."""
    meta = load(REAL / "loud_green.json", {}).get(f"{name}.png")
    src = REAL / f"{name}.png"
    if not meta or not src.exists():
        sys.exit(f"no such screen frame: {src} (and its entry in loud_green.json)")
    im = Image.open(src).convert("RGB")
    k = W / im.width
    im = np.asarray(im.resize((W, H), Image.LANCZOS)).astype(np.float32)
    x0, y0, x1, y1 = [int(round(v * k)) for v in meta["screen"]]
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    excess = np.clip(g - np.maximum(r, b), 0, 255)              # how green a point is
    inside = np.zeros((H, W), bool)
    inside[max(0, y0 - 3):y1 + 4, max(0, x0 - 3):x1 + 4] = True
    hole = np.where(inside, np.clip((excess - 40) / 160.0, 0, 1), 0.0)      # 1 = pure screen, 0 = room; soft rim
    room = im.copy()
    room[..., 1] = np.minimum(g, np.maximum(r, b) + 2)          # the green light out of the room (and the rim)
    alpha = (255 * (1 - hole)).astype(np.uint8)
    Image.fromarray(np.dstack([room.clip(0, 255).astype(np.uint8), alpha]), "RGBA").save(tmp / "room.png")
    glow = np.where(inside, 0.0, excess)
    glow = np.clip(glow / max(1.0, float(np.percentile(glow[glow > 4], 99)) if (glow > 4).any() else 1.0), 0, 1)
    Image.fromarray((255 * glow).astype(np.uint8), "L").convert("RGB").save(tmp / "glow.png")
    return {"room": tmp / "room.png", "glow": tmp / "glow.png", "screen": [x0, y0, x1 + 1, y1 + 1]}


def hook_rows(hook: str, given: list | None = None, caps: bool = True) -> list[str]:
    """The big hook's lines, each keeping its *marks*: "hook_lines" as given, else the hook broken into two lines
    of about the same length (three when it is long). In capitals, unless the campaign wants lowercase text
    (the clip's "caption_case": "lower")."""
    case = str.upper if caps else str.lower
    if given:
        return [case(str(g)) for g in given]
    ws, on, out = [], False, []
    for i, chunk in enumerate(case(hook).split("*")):
        ws += [(w, i % 2 == 1) for w in chunk.split()]
    n = 3 if sum(len(w) for w, _ in ws) > 34 else 2 if len(ws) > 2 else 1
    target, cur, rows = sum(len(w) + 1 for w, _ in ws) / n, [], []
    for w in ws:
        if cur and len(rows) < n - 1 and sum(len(x) + 1 for x, _ in cur) + len(w[0]) / 2 > target:
            rows.append(cur)
            cur = []
        cur.append(w)
    rows.append(cur)
    for row in rows:                                    # put the marks back, one pair per run of marked words
        txt, on = "", False
        for w, hi in row:
            txt += (" " if txt else "") + ("*" if hi and not on else "") + w
            if hi and not on:
                on = True
            if on and (not hi):
                txt = txt[:-len(w) - 1] + "* " + w
                on = False
        out.append(txt + ("*" if on else ""))
    return out


def render(root: Path, clip: dict) -> Path:
    import edit_viral as ev
    rules = load(root / "rules.json", {})
    if rules.get("ai_visuals_banned"):
        sys.exit(f"{clip['id']}: this campaign bans AI visuals and the room frame is an AI-generated picture: "
                 "use the page's normal look for it")
    bs = clip["beats"]
    for a, b in zip(bs, bs[1:]):
        if b["src"] != a["src"] or abs(float(b["start"]) - float(a["end"])) > 0.05:
            sys.exit(f"{clip['id']}: beats jump: a clip is one unbroken stretch of the source")
    src = root / "source" / f"{bs[0]['src']}.mp4"
    s0, dur = float(bs[0]["start"]), float(bs[-1]["end"]) - float(bs[0]["start"])
    pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                    "stream=width,height", "-of", "json", str(src)], capture_output=True, text=True).stdout)
    sw, sh = pr["streams"][0]["width"], pr["streams"][0]["height"]
    tmp = Path(tempfile.mkdtemp(prefix="screen_"))
    lay = room_layers(clip.get("frame", "loud_green_d"), tmp)
    x0, y0, x1, y1 = lay["screen"]
    pw, ph = x1 - x0, y1 - y0
    # fill the screen without stretching: the widest band of the source with the screen's shape
    if sw / sh > pw / ph:
        ch, cw = sh, int(sh * pw / ph)
        cx, cy = int(clip.get("crop_x", (sw - cw) / 2)), 0
    else:
        cw, ch = sw, int(sw * ph / pw)
        cx, cy = 0, int(clip.get("crop_y", (sh - ch) / 2))
    # a taller band than the screen's shape ("crop_h", source pixels): the whole band is shown at the screen's full
    # height with black at the sides, for a vertical clip whose subject moves up and down more than the wide band
    # holds (a face must never leave the screen)
    fit_w = pw
    if clip.get("crop_h") and int(clip["crop_h"]) > ch and cw == sw:
        ch = min(sh, int(clip["crop_h"]))
        fit_w = int(round(ph * cw / ch / 2)) * 2
    cx, cy = min(max(0, cx), sw - cw), min(max(0, cy), sh - ch)

    cards, inputs = [], []

    def add(img: Image.Image, card: str, t0: float, t1: float, box: list[int], timed: bool = True) -> None:
        p = tmp / f"{len(inputs):03d}_{card}.png"
        img.save(p)
        inputs.append((p, t0, t1))
        cards.append({"card": card, "box": box, **({"t": [round(t0, 3), round(t1, 3)]} if timed else {})})

    hook = clip.get("hook")
    if hook:
        allowed = [" ".join(t.split()).lower() for v in (rules.get("onscreen_text") or {}).values() for t in v]
        plain = " ".join(hook.replace("*", "").split())
        if allowed and plain.lower() not in allowed:
            sys.exit(f"{clip['id']}: this campaign's on-screen text must come from its own list; \"{plain}\" is not on it")
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        if clip.get("hook_style") == "big":
            # the eye-catching hook (the user's ask, 2 Dec 2026: "make hooks that catch people eyes"): the same words in
            # big capitals on two or three lines in the dark wall above the screen, the *marked* words in the page's
            # yellow. The wording never changes, only its size: a campaign's text list still decides the words
            lines = hook_rows(hook, clip.get("hook_lines"), caps=clip.get("caption_case") != "lower")
            size = 108
            while size > 60 and max(ev.text_w(d, ln.replace("*", ""), ev.font(size), size) for ln in lines) > W - 150:
                size -= 4
            step = int(size * 1.12)
            top = max(270, y0 - 56 - step * len(lines))             # under the apps' top bar, above the screen
            for k, ln in enumerate(lines):
                ev.rich(d, top + k * step, ln, size, stroke=9, max_w=W)
        else:
            ev.rich(d, y0 - 128, hook, 58, stroke=6, max_w=712)
        add(img, "hook", 0, dur, list(img.getbbox()), timed=False)
    h = hostmod.setup(root) if clip.get("host", True) is not False and hostmod.host_on(rules)[0] else None   # clip "host": false: none
    if h:
        cfg, line = h["cfg"], (h["lines"].get(clip["id"]) or {}).get("intro") or ""
        hx, hy = max(64, x0), y1 + 44
        t_in, t_out = float(clip.get("host_from", 1.0)), float(clip.get("host_line_until", 6.5))
        for key, t0, t1 in (("idle", 0.0, t_in), ("talk", t_in, t_out), ("idle", t_out, dur)):
            img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            img.alpha_composite(Image.open(h["folder"] / cfg.get(key, f"{key}.png")).convert("RGBA").resize((HOST_SIZE, HOST_SIZE), Image.LANCZOS), (hx, hy))
            add(img, f"host_{key}", t0, t1, [hx, hy, hx + HOST_SIZE, hy + HOST_SIZE])
        if line:
            img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            lx, size = hx + HOST_SIZE + HOST_GAP, 40
            f = ev.font(size)
            while size > 30 and ev.text_w(d, line, f, size) > 896 - 12 - lx:      # the outline counts: stay left of the buttons
                size -= 2
                f = ev.font(size)
            ev.draw_text(d, lx, hy + (HOST_SIZE - size) // 2 - 4, line, f, size, ev.hexcol(cfg.get("accent"), ev.YELLOW), 5)
            add(img, "host_line", t_in, t_out, list(img.getbbox()))

    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{s0:.3f}", "-t", f"{dur:.3f}", "-i", str(src),
           "-loop", "1", "-t", f"{dur:.3f}", "-i", str(lay["room"]), "-loop", "1", "-t", f"{dur:.3f}", "-i", str(lay["glow"])]
    for p, _, _ in inputs:
        cmd += ["-loop", "1", "-t", f"{dur:.3f}", "-i", str(p)]
    gain = float(clip.get("glow", 1.6))
    # start_time=0: when the stretch starts between two source frames the picture's first frame would come a moment
    # after t=0 and the screen would be black for one frame; this holds the first frame from t=0, sound untouched
    if clip.get("fit") == "whole":
        # the WHOLE picture, nothing cut (the user's call on E3, 2 Dec 2026: "not showing full its a cut"): fitted
        # inside the screen, with a soft dark blur of the same picture filling the rest of the screen. "crop_y" and
        # "crop_h" here only take off black bars that are part of the file
        wy, wh = int(clip.get("crop_y", 0)), int(clip.get("crop_h", sh))
        wy, wh = min(max(0, wy), sh - 2), min(wh, sh - min(max(0, wy), sh - 2))
        pic = [f"[0:v]fps={FPS}:start_time=0,crop={sw}:{wh}:0:{wy},split=2[s0][s1]",
               f"[s0]scale={pw}:{ph}:force_original_aspect_ratio=increase,crop={pw}:{ph},gblur=sigma=26,"
               "lutrgb=r='val*0.38':g='val*0.38':b='val*0.38',format=gbrp[bgp]",
               f"[s1]scale={pw}:{ph}:force_original_aspect_ratio=decrease:flags=lanczos,format=gbrp[fgp]",
               "[bgp][fgp]overlay=(W-w)/2:(H-h)/2,setsar=1,split=2[pic][p1]"]
    else:
        pic = [f"[0:v]fps={FPS}:start_time=0,crop={cw}:{ch}:{cx}:{cy},split=2[p0][p1]",
               # (format first: pad rounds an odd height down on 4:2:0 pictures and then refuses the frame)
               f"[p0]scale={fit_w}:{ph}:flags=lanczos,format=gbrp,pad={pw}:{ph}:(ow-iw)/2:0:black,setsar=1[pic]"]
    fc = [*pic,
          # the room's light: the picture's own colours, left to right, soft, a little slower than the picture
          f"[p1]scale=16:2:flags=area,scale={W}:{H}:flags=bicubic,gblur=sigma=60,tmix=frames=5,"
          f"lutrgb=r='clip(val*{gain},0,255)':g='clip(val*{gain},0,255)':b='clip(val*{gain},0,255)',format=gbrp[amb]",
          f"[2:v]fps={FPS},format=gbrp[gm]", "[amb][gm]blend=all_mode=multiply[lit]",
          f"color=c=black:s={W}x{H}:r={FPS}:d={dur:.3f},format=gbrp[bg]",
          f"[bg][pic]overlay={x0}:{y0}[v0]", f"[1:v]fps={FPS},format=rgba[room]", "[v0][room]overlay=0:0,format=gbrp[v1]",
          "[v1][lit]blend=all_mode=screen[v2]"]
    last = "v2"
    for k, (_, t0, t1) in enumerate(inputs):
        fc.append(f"[{last}][{k + 3}:v]overlay=0:0:enable='gte(t,{t0:.3f})*lt(t,{t1:.3f})'[o{k}]")
        last = f"o{k}"
    out = root / "clips" / f"{clip['id']}.mp4"
    out.parent.mkdir(exist_ok=True)
    cmd += ["-filter_complex", ";".join(fc), "-map", f"[{last}]", "-map", "0:a", "-c:v", "libx264", "-preset", "slow",
            "-crf", "15", "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart", "-t", f"{dur:.3f}", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"ffmpeg failed for {clip['id']}:\n{r.stderr[-1500:]}")
    cards.append({"card": "picture", "protected": "action", "box": [x0, y0, x1, y1]})
    lp = root / "clips" / "layout.json"
    data = load(lp, {})
    data[clip["id"]] = cards
    lp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    mb = out.stat().st_size / 1e6
    sizes = load(root / "clips" / "sizes.json", {})
    sizes[clip["id"]] = {"mb": round(mb, 1), "seconds": round(dur, 1), "upload": "claude" if mb * 1e6 <= 10 * 1024 * 1024 else "manual"}
    (root / "clips" / "sizes.json").write_text(json.dumps(sizes, indent=1), encoding="utf-8")
    used = load(root / "clips" / "host_used.json", {})
    used[clip["id"]] = {"host": bool(h), "voice": False, "corner": "below the screen, left" if h else None, "ai_frame": True}
    (root / "clips" / "host_used.json").write_text(json.dumps(used, indent=1), encoding="utf-8")
    print(f"made {out.name}: {dur:.1f}s, one take, on {clip.get('frame', 'loud_green_d')} (screen {pw}x{ph}), {mb:.1f} MB"
          + (f", {h['cfg'].get('name')} below the screen" if h else ", no host") + " (AI-generated room: check the campaign allows it)")
    return out


def main() -> None:
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    root = campaign.resolve(a[0])
    want = a[1:]
    for c in load(root / "edit.json", []):
        if wants(c) and (not want or any(c["id"].startswith(w) for w in want)):
            render(root, c)


if __name__ == "__main__":
    main()
