r"""The "fill" look for streamer clips: facecam on top, the game filling the rest, big word captions on the game.

usage: fill_style.py <campaign> [clip ids] [--no-host]      (edit_viral.py calls this for every fill clip)

The @frameloots Instagram default since 2 Dec 2026 (the user's call, after his 27 Nov Reel "Lucia died and he lost
it": "make frame like this ... the captions are different also ... make the host small circle for the first 3-4
seconds on the video in side somewhere", then "Go ahead" on the preview). What it draws (1080x1920):
  headline  the full line (creator, what happened, a number or stake) in black capitals on a white box, in its own
            dark band at the top of the picture under the apps' top bar, from the first frame to the last (the
            default since 3 Dec 2026; "hook_lines" picks the breaks, up to three lines). The facecam starts right
            under it, so the box never sits on a face
  no camera "cam": false when the stream has no live face to show (camera off, a cartoon avatar, or a webcam hung
            on one frame: Emerome's, 3 Dec 2026): the game starts right under the headline. Never show a frozen face.
  facecam   full width under the headline, "cam_h" tall (default 440), cropped to fill; "cam_fit": "whole" shows a
            small square facecam whole, centred, with a dark blur of itself at the sides (Nogla, Emerome).
            "hook_place": "cam_bottom" is the earlier look: no band, the facecam from the very top (y 0-698) and
            the hook in white capitals along its bottom (L4 and the 2 Dec batch)
  game      fills everything below a thin line down to the progress bar, cropped to fill: "game_x" picks the part shown
            (default: the middle, pushed off the streamer's own facecam when that sits at an edge). "game_zoom" (1.0;
            e.g. 1.16) crops tighter, so "game_y" (source pixels from the top) can leave out a chat overlay along the
            top edge (Arky's) and "game_x" the streamer's own cam at the side, with the action still in the picture
  captions  the creator's words ON the game but never in its centre (the user's standing rule, 2 Dec 2026: "don't make
            the captions just in the center of the GTA clip. Make it somewhere that it doesn't block the view of the
            GTA, but it has to be in the clip also"): along the game's top edge, right under the facecam (centre line
            y=786; in third-person GTA footage that is sky, ceiling or a menu's header, while the character or the
            car sits low: checked on L2, L3, A1, A3 and R1). "caption_at": "low" puts them along the lower edge of
            what the apps leave visible instead (y=1430), for a clip whose action sits high: look at the frames and
            pick the side that covers less. Up to three words at a time, in capitals, never wider than 712 px (the
            apps' button column); the word being said is yellow and a little bigger. Swear words and violent words
            are never shown (edit_viral.py's lists). Game dialogue and lyrics stay out, as always. "caption_at":
            "middle" is the first version's place (the upper third of the game), kept only for L4, approved that way
  handle    only when the campaign asks: "handle" (clip or rules.json; false on a clip leaves it out) draws the
            creator's handle in a dark pill on the game, above the apps' caption block; "logo": true adds a purple
            block beside it. The reference Reel was only for the idea (shape, captions, hook): its tags, credits
            and logos are not copied, each campaign's own rules decide (the user's standing rule, 2 Dec 2026)
  end card  only when the campaign asks: "end_card": ["FULL STREAM ON TWITCH", "twitch.tv/<name>"] (clip or
            rules.json) for the last second
  bar       a yellow progress bar along the bottom
  host      a small circle in the game's top-left corner for the first 3.7 s ("host_circle_s"): the page's
            reaction video when hosts\<channel>\host.json names one ("circle_video", with "circle_crop": [x, y,
            size]; @frameloots: the user's own AI-generated host reacting, his call on 2 Dec 2026: "go with human ai
            clip that i gave"), else the drawn host (idle.png, then talk.png: its surprised face). On when the
            campaign's host is on (rules.json "host", else the page default) or the clip says "host_circle": true;
            "host_circle": "drawn" picks the drawn host, false and --no-host leave it out.
            The reaction video is AI-generated, and since 3 Dec 2026 the page's clips carry no AI content: it is
            used only on a clip that says "host_circle": "ai" (the clip is then listed with "ai": true in
            clips\host_used.json); otherwise the circle is left out and the render says so
One unbroken stretch of one source, like every clip: no cuts, no joins.

A clip is drawn this way when its edit.json entry says "layout": "fill", or says "layout": "stack" and the channel
has "stream_layout": "fill" in channels.json (a clip keeps the old strip look with "stream_layout": "stack").
It reads the same edit.json fields as a stack clip: beats (src, start, end, words), cam, hook ("hook_lines" to
choose the line break), plus the ones above. Writes clips\<id>.mp4 and the clip's text boxes into
clips\layout.json, so finish.py, frame_check.py and predict.py check it like any other clip.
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
import host as hostmod  # noqa: E402

W, H, FPS = 1080, 1920, 30
CAM_H, LINE, BAR = 698, 4, 12
GAME_Y = CAM_H + LINE
GAME_H = H - GAME_Y - BAR                     # 1206
YELLOW, WHITE, BLACK = (255, 221, 0), (255, 255, 255), (0, 0, 0)
SAFE_BOTTOM = 1497                            # Instagram's own caption block starts under this
# centre line of the captions: on the game, never in its centre (the user's rule, 2 Dec 2026)
CAP_AT = {"low": SAFE_BOTTOM - 67, "top": GAME_Y + 84, "middle": GAME_Y + int(0.30 * GAME_H)}
CAP_MAX_W = 712                               # the apps' button column covers the right of the lower half
HOOK_TOP = CAM_H - 178                        # the hook's band along the bottom of the facecam
HEADLINE_Y = 252                              # the headline box's top: just under the apps' top bar
CIRCLE, CIRCLE_AT, CIRCLE_S = 236, (48, GAME_Y + 36), 3.7
_MONT = "/usr/share/fonts/opentype/montserrat/Montserrat-Black.otf"
FONT = os.environ.get("CLIPPER_FONT_FILL") or (_MONT if Path(_MONT).exists() else fonts.font("black"))


def load(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:  # noqa: BLE001
        return default


def wants(root: Path, clip: dict) -> bool:
    """Is this clip drawn in the fill look: its own "layout": "fill", or a stack clip of a channel whose
    channels.json entry says "stream_layout": "fill" (the clip's own "stream_layout": "stack" keeps the strip)."""
    if clip.get("layout") == "fill":
        return True
    if clip.get("layout") != "stack" or clip.get("stream_layout") == "stack":
        return False
    ch = load(root / "rules.json", {}).get("channel")
    chans = load(ROOT / "channels.json", [])
    chans = chans if isinstance(chans, list) else [dict(v, id=k) for k, v in chans.items()]
    return any(c.get("id") == ch and c.get("stream_layout") == "fill" for c in chans)


def font(size: int):
    return ImageFont.truetype(FONT, size) if FONT else ImageFont.load_default()


def canvas():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def line_w(parts: list[tuple[str, tuple, int]], gap: int = 18) -> float:
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    return sum(d.textlength(t, font=font(s)) for t, _, s in parts) + gap * (len(parts) - 1)


def line(d, cy: int, parts: list[tuple[str, tuple, int]], stroke: int, gap: int = 18) -> list[int]:
    """One centred line of words, each with its own colour and size. Returns its box [x0, y0, x1, y1]."""
    total = line_w(parts, gap)
    x, top, bot = (W - total) / 2, cy, cy
    for t, col, s in parts:
        f = font(s)
        d.text((x, cy), t, font=f, fill=col, stroke_width=stroke, stroke_fill=BLACK, anchor="lm")
        top, bot = min(top, cy - s * 0.5), max(bot, cy + s * 0.5)
        x += d.textlength(t, font=f) + gap
    return [int((W - total) / 2 - stroke), int(top - stroke), int((W + total) / 2 + stroke), int(bot + stroke)]


def clean(word: str) -> str | None:
    """A caption word in capitals, or None when it must not be shown (swear words, violent words)."""
    from edit_viral import VIOLENT_CAPTION, explicit
    core = re.sub(r"[^\w'%]", "", word).lower()
    if not core or explicit(core) or core in VIOLENT_CAPTION:
        return None
    return word.strip().strip(",.").upper()


def card_parts(words: list[str], on: int, scale: float = 1.0) -> list[tuple[str, tuple, int]]:
    return [(w, YELLOW if i == on else WHITE, int((92 if i == on else 80) * scale)) for i, w in enumerate(words)]


def fits(words: list[str]) -> bool:
    return max(line_w(card_parts(words, k)) for k in range(len(words))) + 18 <= CAP_MAX_W


STRANDED = {"the", "a", "an", "to", "of", "so", "and", "as", "in", "on", "my", "your", "this", "that"}


def cards(words: list, s0: float, dur: float) -> list[dict]:
    """Group the words into cards of at most three that fit the caption width (a pause, a full stop or a word that
    isn't shown starts a new one). Each card is on from its first word to its last (held a moment, never into the
    next card), one picture per word being said: only one line of text is on screen at a time."""
    ws = [[w[0] - s0, w[1] - s0, clean(w[2]), w[2]] for w in sorted(words, key=lambda w: w[0]) if 0 <= w[0] - s0 < dur]
    groups, cur = [], []
    for w in ws:
        if w[2] is None:
            # a hidden word ends the card; a lone "THE" / "A" / "TO" left hanging in front of it is dropped with it
            # ("how the [hidden] my car" reads "HEY YO HOW", then "MY CAR GET", never a card that says just "THE")
            if cur and not (len(cur) == 1 and cur[0][2].lower().strip("!?,.") in STRANDED):
                groups.append(cur)
            cur = []
            continue
        if cur and (len(cur) == 3 or w[0] - cur[-1][1] > 0.55 or re.search(r"[.!?]$", cur[-1][3])
                    or not fits([x[2] for x in cur] + [w[2]])):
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


def hook_lines(clip: dict) -> list[str]:
    """The hook as one or two lines of capitals: "hook_lines" as given, else the hook without its "*" marks and
    emoji, broken near the middle when it is longer than three words."""
    if clip.get("hook_lines"):
        return [str(h).upper() for h in clip["hook_lines"]][:3]
    txt = re.sub(r"[*☀-➿️‍]|[\U0001F000-\U0001FAFF]", "", clip.get("hook") or "")
    ws = txt.upper().split()
    if len(ws) <= 3:
        return [" ".join(ws)] if ws else []
    k = min(range(1, len(ws)), key=lambda i: abs(len(" ".join(ws[:i])) - len(" ".join(ws[i:]))))
    return [" ".join(ws[:k]), " ".join(ws[k:])]


def game_crop(clip: dict, sw: float, sh: float, game_h: float, cam: list) -> tuple[float, float, float, float]:
    """The part of the source shown in the game panel (x, y, w, h in source pixels): the panel's shape, the full
    height unless "game_zoom" > 1 asks for a tighter crop, so that "game_y" can leave out a chat strip along the top
    edge and "game_x" the streamer's own cam at the side. Always inside the source."""
    zoom = max(1.0, float(clip.get("game_zoom", 1.0)))
    gw = min(sw, sh * W / game_h) / zoom
    gh = gw * game_h / W
    gx = (sw - gw) / 2
    if cam[0] * sw < gx < (cam[0] + cam[2]) * sw:               # the streamer's own cam at the left edge: step off it
        gx = (cam[0] + cam[2]) * sw
    elif cam[0] * sw < gx + gw < (cam[0] + cam[2]) * sw:        # ... or at the right edge
        gx = cam[0] * sw - gw
    gx = min(max(0.0, float(clip.get("game_x", gx))), sw - gw)
    gy = min(max(0.0, float(clip.get("game_y", (sh - gh) / 2))), sh - gh)
    return gx, gy, gw, gh


def take(root: Path, clip: dict) -> tuple[str, float, float, list]:
    """The clip's one stretch of one source and its words. A clip whose beats jump is refused: no cuts, no joins."""
    bs = clip["beats"]
    for a, b in zip(bs, bs[1:]):
        if b["src"] != a["src"] or abs(float(b["start"]) - float(a["end"])) > 0.05:
            sys.exit(f"{clip['id']}: beats jump from {a['src']} {a['end']} to {b['src']} {b['start']}: a clip is one "
                     "unbroken stretch of the source")
    return bs[0]["src"], float(bs[0]["start"]), float(bs[-1]["end"]), [w for b in bs for w in b.get("words") or []]


def host_circle(root: Path, clip: dict, rules: dict, allow: bool) -> dict | None:
    """What goes in the corner circle, or None: {"video", "crop"} for the page's reaction video, {"idle", "talk"}
    for the drawn host. The clip's "host_circle" decides, else the campaign's host setting (rules.json "host", else
    the page default)."""
    want = clip.get("host_circle")
    if not allow or want is False:
        return None
    if want is None and not hostmod.host_on(rules)[0]:
        return None
    folder = hostmod.HOSTS / str(rules.get("channel"))
    cfg = load(folder / "host.json", None)
    if not cfg:
        sys.exit(f"{clip['id']}: the host circle is on, but hosts/{rules.get('channel')}/host.json is missing")
    out = {"until": float(clip.get("host_circle_s", CIRCLE_S)), "name": cfg.get("name")}
    video = folder / cfg["circle_video"] if cfg.get("circle_video") else None
    if want != "drawn" and video:
        if not video.exists():
            sys.exit(f"{clip['id']}: the circle's reaction video is missing: {video} (kept out of git: copy it back)")
        if want != "ai":
            # no AI content on the page's clips (the user's rule, 3 Dec 2026): the AI reaction video is never the
            # default any more, whatever the campaign allows
            print(f"   {clip['id']}: no host circle: its video is AI-generated and the page's clips carry no AI content "
                  '("host_circle": "drawn" for the drawn host)')
            return None
        if rules.get("ai_visuals_banned"):
            print(f"   {clip['id']}: WARNING: an AI-generated circle on a campaign that bans AI visuals: tell the user "
                  "again before this clip is entered")
        return {**out, "video": video, "crop": cfg.get("circle_crop") or [0, 0, 720], "ai": True}
    return {**out, "idle": folder / cfg.get("idle", "idle.png"), "talk": folder / cfg.get("talk", "talk.png")}


def render(root: Path, clip: dict, with_host: bool = True) -> Path:
    rules = load(root / "rules.json", {})
    name, s0, e0, words = take(root, clip)
    src, dur = root / "source" / f"{name}.mp4", e0 - s0
    pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                    "stream=width,height", "-of", "json", str(src)], capture_output=True, text=True).stdout)
    sw, sh = pr["streams"][0]["width"], pr["streams"][0]["height"]
    cam = clip.get("cam")
    no_cam = cam is False                         # "cam": false: the streamer has no usable camera (off, a cartoon
    if not cam and not no_cam:                    # avatar, or hung on one frame): the game takes the panel's place
        sys.exit(f"{clip['id']}: a fill clip needs \"cam\": [x, y, w, h] (the streamer's facecam in the source, 0-1), "
                 "or \"cam\": false when the stream has no live camera")
    if no_cam and clip.get("hook_place", "box") != "box":
        sys.exit(f"{clip['id']}: \"cam\": false goes with the headline box (the hook has no facecam to sit on)")
    tmp = Path(tempfile.mkdtemp(prefix="fill_"))
    layout, inputs = [], []

    def add(img: Image.Image, card: str, t0: float, t1: float, box: list[int], timed: bool = True) -> None:
        p = tmp / f"{len(inputs):03d}_{card}.png"
        bb = img.getbbox() or (0, 0, 2, 2)      # only the drawn part goes to ffmpeg: a full-frame layer per caption
        bb = (bb[0] // 2 * 2, bb[1] // 2 * 2, min(W, bb[2] + 2), min(H, bb[3] + 2))   # took 8 GB on a 100-word clip
        img.crop(bb).save(p)
        inputs.append((p, t0, t1, bb[0], bb[1]))
        layout.append({"card": card, "box": box, **({"t": [round(t0, 3), round(t1, 3)]} if timed else {})})

    # ---- the headline first: its height decides where the facecam starts
    hook = hook_lines(clip)
    place = clip.get("hook_place", "box")
    cam_y, cam_h = 0, CAM_H
    if hook and place == "box":
        # the headline (every @frameloots clip since 3 Dec 2026): the full line in black on a white box, in its own
        # dark band at the top of the picture, under the apps' top bar. The facecam starts right below it, so the
        # box can never sit on a face
        img, d = canvas()
        size = 58
        while size > 40 and max(line_w([(h, BLACK, size)], 14) for h in hook) > W - 150:
            size -= 2
        step, pad = int(size * 1.16), 22
        bw = int(max(line_w([(h, BLACK, size)], 14) for h in hook)) + 2 * pad + 12
        top = int(clip.get("headline_y", HEADLINE_Y))
        bh = step * len(hook) + 2 * pad - int(size * 0.16)
        x0 = (W - bw) // 2
        d.rounded_rectangle([x0, top, x0 + bw, top + bh], 18, fill=(252, 252, 252, 255))
        f = font(size)
        for k, h in enumerate(hook):
            d.text((W / 2, top + pad + step * k + size * 0.5), h, font=f, fill=(12, 12, 14), anchor="mm")
        add(img, "hook", 0, dur, [x0, top, x0 + bw, top + bh], timed=False)
        cam_y = (top + bh + 16) // 2 * 2
        cam_h = 0 if no_cam else int(clip.get("cam_h", 440)) // 2 * 2
    game_y = cam_y + cam_h + (0 if no_cam else LINE)
    game_h = H - game_y - BAR
    face_box = [0, cam_y, W, cam_y + cam_h] if cam_y else [0, 0, W, HOOK_TOP]
    if hook and place != "box":
        img, d = canvas()
        size = 56
        while size > 36 and max(line_w([(h, WHITE, size)]) for h in hook) + 14 > CAP_MAX_W + 120:
            size -= 2
        boxes = [line(d, CAM_H - 128 + 68 * k + (34 if len(hook) == 1 else 0), [(h, WHITE, size)], 7) for k, h in enumerate(hook)]
        add(img, "hook", 0, dur, [min(b[0] for b in boxes), boxes[0][1], max(b[2] for b in boxes), boxes[-1][3]], timed=False)

    # ---- the facecam and the game
    cam = cam or [0.0, 0.0, 0.0, 0.0]
    cx, cy, cw, ch = cam[0] * sw, cam[1] * sh, cam[2] * sw, cam[3] * sh
    whole = clip.get("cam_fit") == "whole" and not no_cam   # a small square facecam: shown whole, centred, a blur of it at the sides
    if no_cam:
        face_box = None
    elif not whole:
        want = W / cam_h                          # crop the facecam to the panel's shape
        if cw / ch > want:
            nx = ch * want
            cx, cw = cx + (cw - nx) * float(clip.get("cam_focus_x", 0.5)), nx
        else:
            ny = cw / want
            cy, ch = cy + (ch - ny) * float(clip.get("cam_focus_y", 0.5)), ny
    else:
        fw = int(round(cam_h * cw / ch / 2)) * 2
        face_box = [(W - fw) // 2, cam_y, (W + fw) // 2, cam_y + cam_h]
    gx, gy, gw, gh = game_crop(clip, sw, sh, game_h, cam)
    where = clip.get("caption_at", "top")
    if where not in CAP_AT:
        sys.exit(f"{clip['id']}: \"caption_at\" is \"top\" (default), \"low\" or \"middle\", not {where!r}")
    cap_y = {"top": game_y + 84, "low": SAFE_BOTTOM - 67, "middle": game_y + int(0.30 * game_h)}[where]
    end = clip.get("end_card") or rules.get("end_card")
    end_t = dur - float(clip.get("end_card_s", 1.2)) if end else dur
    for k, card in enumerate(cards(words, s0, end_t)):
        img, d = canvas()
        parts = card_parts(card["words"], card["on"])
        scale = min(1.0, (CAP_MAX_W - 18) / line_w(parts))          # one long word: smaller, never past the column
        box = line(d, cap_y, card_parts(card["words"], card["on"], scale) if scale < 1 else parts, 9)
        add(img, f"cap_0_{k}", card["t"][0], min(card["t"][1], end_t), box)
    handle = clip["handle"] if "handle" in clip else rules.get("handle")     # "handle": false on a clip: no pill
    if handle:
        img, d = canvas()
        f = font(40)
        tw = d.textlength(handle, font=f)
        logo = 96 if clip.get("logo") else 0
        pw, ph = int(tw) + 72 + logo, 96
        # the pill keeps clear of the captions: along the game's top edge when they sit low, else above the apps' block
        x0, y0 = (W - pw) // 2, int(clip.get("handle_y", SAFE_BOTTOM - 8 - ph if where != "low" else game_y + 36))
        d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], 16, fill=(14, 14, 18, 235))
        if logo:
            d.rounded_rectangle([x0, y0, x0 + logo, y0 + ph], 16, fill=(145, 70, 255, 255))
            d.polygon([(x0 + 36, y0 + 28), (x0 + 36, y0 + 68), (x0 + 68, y0 + 48)], fill=WHITE)
        d.text((x0 + logo + 36, y0 + ph // 2), handle, font=f, fill=WHITE, anchor="lm")
        add(img, "handle", 0, dur, [x0, y0, x0 + pw, y0 + ph], timed=False)
    if end:
        img, d = canvas()
        b1 = line(d, game_y + 92, [(str(end[0]).upper(), WHITE, 50)], 6)
        b2 = line(d, game_y + 160, [(str(end[1]), YELLOW, 44)], 6) if len(end) > 1 else b1
        add(img, "endcard", end_t, dur, [min(b1[0], b2[0]), b1[1], max(b1[2], b2[2]), b2[3]])
    hc = host_circle(root, clip, rules, with_host)
    hx, hy = clip.get("host_circle_at", (CIRCLE_AT[0], game_y + 36))
    if hc and not hc.get("video"):
        swap = min(0.35, hc["until"] / 3)                        # it looks, then its surprised face
        for key, t0, t1 in (("idle", 0.0, swap), ("talk", swap, hc["until"])):
            img, _ = canvas()
            img.alpha_composite(Image.open(hc[key]).convert("RGBA").resize((CIRCLE, CIRCLE), Image.LANCZOS), (hx, hy))
            add(img, f"host_{key}", t0, t1, [hx, hy, hx + CIRCLE, hy + CIRCLE])

    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{s0:.3f}", "-t", f"{dur:.3f}", "-i", str(src)]
    for p, *_ in inputs:
        cmd += ["-loop", "1", "-t", f"{dur:.3f}", "-i", str(p)]
    if whole:
        camf = [f"[a]crop={cw:.0f}:{ch:.0f}:{cx:.0f}:{cy:.0f},split=2[a0][a1]",
                f"[a0]scale={W}:{cam_h}:force_original_aspect_ratio=increase,crop={W}:{cam_h},gblur=sigma=30,"
                "lutrgb=r='val*0.45':g='val*0.45':b='val*0.45',format=gbrp[abg]",
                f"[a1]scale=-2:{cam_h}:flags=lanczos,format=gbrp[afg]",
                "[abg][afg]overlay=(W-w)/2:0,format=yuv420p,setsar=1[cam]"]
    elif no_cam:
        camf = []
    else:
        camf = [f"[a]crop={cw:.0f}:{ch:.0f}:{cx:.0f}:{cy:.0f},scale={W}:{cam_h}:flags=lanczos,setsar=1[cam]"]
    stack = "[cam][ln][game][track]vstack=inputs=4[v0]"
    if cam_y:
        camf.append(f"color=c=0x0c0c10:s={W}x{cam_y}:r={FPS}:d={dur:.3f}[band]")
        stack = "[band][game][track]vstack=inputs=3[v0]" if no_cam else "[band][cam][ln][game][track]vstack=inputs=5[v0]"
    fc = [f"[0:v]fps={FPS}:start_time=0,format=yuv420p" + (",null[b]" if no_cam else ",split=2[a][b]"), *camf,
          f"[b]crop={gw:.0f}:{gh:.0f}:{gx:.0f}:{gy:.0f},scale={W}:{game_h}:flags=lanczos,setsar=1[game]",
          *([] if no_cam else [f"color=c=0x8a93a3:s={W}x{LINE}:r={FPS}:d={dur:.3f}[ln]"]),
          f"color=c=0x1a1a1a:s={W}x{BAR}:r={FPS}:d={dur:.3f}[track]",
          f"color=c=0xFFDD00:s={W}x{BAR}:r={FPS}:d={dur:.3f}[fill]",
          stack,
          f"[v0][fill]overlay=x='-W+W*t/{dur:.3f}':y={H - BAR}[v1]"]
    last = "v1"
    for k, (_, t0, t1, ox, oy) in enumerate(inputs):            # half-open: one card ends as the next begins
        fc.append(f"[{last}][{k + 1}:v]overlay={ox}:{oy}:enable='gte(t,{t0:.3f})*lt(t,{t1:.3f})'[o{k}]")
        last = f"o{k}"
    if hc and hc.get("video"):                                  # the reaction video, cut to a circle with a white ring
        n = len(inputs) + 1
        mask = Image.new("L", (CIRCLE, CIRCLE), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, CIRCLE - 1, CIRCLE - 1], fill=255)
        ring = Image.new("RGBA", (CIRCLE + 12, CIRCLE + 12), (0, 0, 0, 0))
        ImageDraw.Draw(ring).ellipse([3, 3, CIRCLE + 8, CIRCLE + 8], outline=WHITE, width=6)
        mask.save(tmp / "mask.png")
        ring.save(tmp / "ring.png")
        x, y, sz = hc["crop"]
        until = hc["until"]
        cmd += ["-i", str(hc["video"]), "-loop", "1", "-t", f"{dur:.3f}", "-i", str(tmp / "mask.png"),
                "-loop", "1", "-t", f"{dur:.3f}", "-i", str(tmp / "ring.png")]
        fc += [f"[{n}:v]fps={FPS},crop={sz}:{sz}:{x}:{y},scale={CIRCLE}:{CIRCLE}:flags=lanczos,format=rgba[hv]",
               f"[{n + 1}:v]format=gray,scale={CIRCLE}:{CIRCLE}[hm]", "[hv][hm]alphamerge[hcir]",
               f"[{last}][hcir]overlay={hx}:{hy}:enable='lt(t,{until:.3f})':eof_action=pass[h1]",
               f"[h1][{n + 2}:v]overlay={hx - 6}:{hy - 6}:enable='lt(t,{until:.3f})'[h2]"]
        last = "h2"
        layout.append({"card": "host_talk", "box": [hx, hy, hx + CIRCLE, hy + CIRCLE], "t": [0, round(until, 3)]})
    out = root / "clips" / f"{clip['id']}.mp4"
    out.parent.mkdir(exist_ok=True)
    cmd += ["-filter_complex", ";".join(fc), "-map", f"[{last}]", "-map", "0:a", "-c:v", "libx264", "-preset", "slow",
            "-crf", "15", "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart", "-t", f"{dur:.3f}", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"ffmpeg failed for {clip['id']}:\n{r.stderr[-1500:]}")
    # where the text sits, for finish.py and frame_check.py. The face is looked for above the hook; the game is not
    # marked as protected: in this look the captions sit on it by design
    if face_box:
        layout.append({"card": "face", "protected": "face", "box": face_box})
    lp = root / "clips" / "layout.json"
    lay = load(lp, {})
    lay[clip["id"]] = layout
    lp.write_text(json.dumps(lay, indent=1), encoding="utf-8")
    mb = out.stat().st_size / 1e6
    sizes = load(root / "clips" / "sizes.json", {})
    sizes[clip["id"]] = {"mb": round(mb, 1), "seconds": round(dur, 1), "upload": "claude" if mb * 1e6 <= 10 * 1024 * 1024 else "manual"}
    (root / "clips" / "sizes.json").write_text(json.dumps(sizes, indent=1), encoding="utf-8")
    used = load(root / "clips" / "host_used.json", {})
    used[clip["id"]] = {"host": bool(hc), "voice": False, "corner": "circle, game top-left" if hc else None,
                        "ai": bool(hc and hc.get("ai"))}        # an AI-generated host: the post needs the AI label
    (root / "clips" / "host_used.json").write_text(json.dumps(used, indent=1), encoding="utf-8")
    print(f"made {out.name}: {dur:.1f}s, one take, fill look, {mb:.1f} MB"
          + ((f", {'the AI reaction video' if hc.get('ai') else hc['name']} in the corner circle for {hc['until']:g} s"
              + (" (AI-generated: the post needs the AI label)" if hc.get("ai") else "")) if hc else ", no host"))
    return out


def main() -> None:
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    root = campaign.resolve(a[0])
    want = [x for x in a[1:] if not x.startswith("--")]
    for c in load(root / "edit.json", []):
        if (want and not any(c["id"].startswith(w) for w in want)) or not wants(root, c):
            continue
        render(root, c, with_host="--no-host" not in a)


if __name__ == "__main__":
    main()
