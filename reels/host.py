r"""The page's own host: a small branded character in a corner that opens each clip with a one-line setup and
closes it with the same sign-off, so a clip carries original commentary and the page's branding. Off by default.

usage: host.py make <channel> [--name Loot] [--style chest|mic|cam] [--accent #hex] [--body #hex] [--signoff "..."]
                                                      draw the character into hosts\<channel>\ (idle.png, talk.png,
                                                      host.json); our own drawing, never a streamer's face or voice.
                                                      The pages' hosts: Loot (chest, @frameloots), Echo (mic,
                                                      @loudclipps), Cammy (cam, @clipscartell)
       host.py lines <campaign> [--force]            draft each clip's setup line from its own words into
                                                      plan\host_lines.json (edit it: facts only, one line)
       host.py voice <campaign> [--tts "cmd {text} {out}"]   optional voice files host_audio\<clip>_intro.wav and
                                                      _signoff.wav, made by any LOCAL text-to-speech command you
                                                      give (or hosts\<channel>\host.json "tts_cmd"), or recorded and
                                                      dropped there by hand. No voice = captions only.
       host.py status <campaign>                     what edit_viral.py will do for this campaign

On or off, per campaign (rules.json): "host": true or false, and "host_note" for what the brief says about added
edits, overlays, music or AI voices (read it first: some briefs forbid added edits). With "host" missing or null
the page's default applies: hosts\<channel>\host.json "default_on" (true for all three pages: Loot, Echo and
Cammy; Instagram had cut @clipscartell's reach for unoriginal content). A brief that forbids added edits or
overlays gets an explicit "host": false, which always wins.
The host follows the page: hosts\<rules.json channel>\host.json. edit_viral.py then, for every clip:
  - with the caption strip (the default since 1 Dec 2026: stack, full and wide layouts) puts the character small
    (116 px) at the strip's left end for the whole clip and its lines as strip text in the page's accent colour:
    the setup line right after the hook, the sign-off at the end. Nothing of the host is on the face, the game or
    the picture. Desk-frame clips and the old big-caption style keep the corner character with a speech bubble,
    placed where it covers none of the facecam, the in-game cam, the action or the hook (or the least of them,
    with a warning);
  - shows the setup line for ~3 s and the page's sign-off (the same in every video) for the last ~2 s
    (no sign-off when rules.json has "host_signoff": false or the clip's line has "signoff": "", for briefs
    that limit on-screen text to their own lines),
    with the mouth moving while the host "talks";
  - mixes the voice files in (game sound ducked under them) only on ORGANIC posts that set "host_voice": true
    and don't set "ai_voice_banned": campaign posts never get an added voice (CLAUDE.md), so on campaigns the
    host is captions-only. A clip with a host voice needs the AI label (check_plan.py says so);
  - records clips\host_used.json ({clip: {"host": true, "voice": false}}), which learn.py reads so the playbook
    can compare clips with and without the host.
"""
from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
HOSTS = ROOT / "hosts"
sys.path.insert(0, str(HERE))  # scripts here run with python -P
import campaign  # noqa: E402
from fonts import font as find_font  # noqa: E402

W, H = 1080, 1920
SIZE = 150                      # the character on the 1080x1920 canvas
GAP = 14
SAFE_TOP, SAFE_BOTTOM, SAFE_RIGHT, SAFE_LEFT = int(H * 0.15), int(H * 0.78), int(W * 0.83), int(W * 0.06)


def load(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:  # noqa: BLE001
        return default


def rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ---------- the character ----------

def _sparkles(d, a, spots):
    for x, y, r in spots:
        d.polygon([(x, y - r * 2), (x + r // 2, y - r // 2), (x + r * 2, y), (x + r // 2, y + r // 2),
                   (x, y + r * 2), (x - r // 2, y + r // 2), (x - r * 2, y), (x - r // 2, y - r // 2)], fill=a)


def _face(d, a, eyes: tuple, eye_y: int, mouth_y: int, talking: bool, r: int = 48) -> None:
    for cx in eyes:
        d.ellipse([cx - r, eye_y - r, cx + r, eye_y + r], fill=(255, 255, 255))
        d.ellipse([cx - 22, eye_y - 18, cx + 18, eye_y + 26], fill=(20, 20, 32))
        d.ellipse([cx - 12, eye_y - 12, cx + 2, eye_y + 2], fill=(255, 255, 255))
    mx = sum(eyes) // len(eyes)
    if talking:
        d.ellipse([mx - 38, mouth_y - 22, mx + 38, mouth_y + 32], fill=(70, 10, 30), outline=a, width=6)
    else:
        d.arc([mx - 45, mouth_y - 35, mx + 45, mouth_y + 25], 20, 160, fill=a, width=10)


def _chest(d, a, b, dark, talking):
    """Loot (@frameloots, gaming): a loot chest."""
    d.rounded_rectangle([120, 270, 480, 470], radius=36, fill=b, outline=dark, width=10)    # chest body
    d.pieslice([120, 150, 480, 390], 180, 360, fill=dark)                                  # lid
    d.rectangle([120, 262, 480, 290], fill=a)                                               # gold trim
    for x in (200, 400):
        d.rectangle([x - 14, 160, x + 14, 470], fill=a)                                     # straps
    _face(d, a, (235, 365), 348, 415, talking)
    _sparkles(d, a, ((470, 170, 18), (130, 200, 12), (500, 420, 10)))


def _mic(d, a, b, dark, talking):
    """Echo (@loudclipps, entertainment): a retro stage microphone under spotlight stars."""
    d.rounded_rectangle([272, 400, 328, 530], radius=20, fill=dark)                        # handle
    d.rectangle([232, 505, 368, 530], fill=a)                                               # stand foot
    d.ellipse([140, 90, 460, 420], fill=b, outline=dark, width=10)                          # grille head
    for k in range(5):                                                                     # grille lines
        y = 135 + 55 * k
        d.line([(178, y), (422, y)], fill=dark, width=6)
    d.rectangle([158, 196, 442, 222], fill=a)                                               # gold band
    _face(d, a, (235, 365), 292, 370, talking, r=44)
    _sparkles(d, a, ((90, 150, 16), (510, 130, 20), (480, 420, 12), (110, 400, 10)))


def _cam(d, a, b, dark, talking):
    """Cammy (@clipscartell, creators and streamers): a webcam with a live light."""
    d.rounded_rectangle([250, 440, 350, 470], radius=10, fill=dark)                        # clip foot
    d.rectangle([288, 400, 312, 445], fill=dark)                                            # neck
    d.rounded_rectangle([110, 150, 490, 420], radius=70, fill=b, outline=dark, width=10)   # body
    d.ellipse([400, 170, 440, 210], fill=(255, 60, 90), outline=(255, 255, 255), width=4)  # live light
    _face(d, a, (230, 370), 275, 362, talking, r=56)
    for cx in (230, 370):                                                                   # lens rings
        d.ellipse([cx - 62, 275 - 62, cx + 62, 275 + 62], outline=a, width=8)
    _sparkles(d, a, ((90, 120, 14), (515, 470, 16)))


STYLES = {"chest": _chest, "mic": _mic, "cam": _cam}


def draw_character(out: Path, accent="#FFD60A", body="#7B3FE4", talking=False, style="chest") -> None:
    """The page's host, drawn here (ours, no outside art or AI service). 600 px, scaled down when used."""
    S = 600
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    a, b = rgb(accent), rgb(body)
    dark = tuple(max(0, c - 70) for c in b)
    d.ellipse([10, 10, S - 10, S - 10], fill=(20, 20, 32, 255), outline=a, width=22)        # badge
    STYLES[style](d, a, b, dark, talking)
    im.save(out)


def cmd_make(channel: str, name: str, opts: dict) -> None:
    folder = HOSTS / channel
    folder.mkdir(parents=True, exist_ok=True)
    old = load(folder / "host.json", {})
    style = opts.get("--style") or old.get("style", "chest")
    if style not in STYLES:
        sys.exit(f"--style must be one of {', '.join(STYLES)}")
    cfg = {**old, "channel": channel, "name": name or old.get("name") or channel.title(), "style": style,
           "idle": "idle.png", "talk": "talk.png", "size": SIZE,
           "signoff": opts.get("--signoff") or old.get("signoff", f"Follow @{channel} for more"),
           "accent": opts.get("--accent") or old.get("accent", "#FFD60A"),
           "body": opts.get("--body") or old.get("body", "#7B3FE4"), "tts_cmd": old.get("tts_cmd")}
    draw_character(folder / "idle.png", cfg["accent"], cfg["body"], style=style)
    draw_character(folder / "talk.png", cfg["accent"], cfg["body"], talking=True, style=style)
    (folder / "host.json").write_text(json.dumps(cfg, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"host {cfg['name']} ({style}) for @{channel}: {folder}")


# ---------- the lines ----------

SWAP = {"i": "they", "i'm": "they're", "im": "they're", "my": "their", "me": "them", "myself": "themselves",
        "am": "are", "i've": "they've", "i'll": "they'll", "mine": "theirs", "we": "they", "our": "their", "us": "them"}


def third_person(text: str) -> str:
    return " ".join(SWAP.get(w.lower(), w) for w in text.split())


def draft_line(words: str) -> str:
    """A one-line setup from the clip's own words. A draft: the agent rewrites it (facts only, no spoilers)."""
    t = " ".join(words.split())
    m = re.search(r"\bwatch this (\w+(?: \w+)?)", t, re.I)
    if m:
        return f"Watch what happens on this {m.group(1).lower()}."
    m = re.search(r"\bI(?:'m| am) (?:going to|gonna|about to) ([^.,!?]{3,40})", t, re.I)
    if m:
        return f"Watch what happens when they {third_person(m.group(1).strip())}."
    m = re.search(r"\b(?:let me|I'll|I will) try (?:to )?([^.,!?]{3,40})", t, re.I)
    if m:
        return f"Watch them try to {third_person(m.group(1).strip())}."
    return "Wait for the end of this one."


def channel_of(root: Path) -> str | None:
    return load(root / "rules.json", {}).get("channel")


def cmd_lines(root: Path, force: bool) -> None:
    clips = load(root / "edit.json", [])
    if not clips:
        sys.exit(f"no edit.json in {root}: build the clips first (speech_edit.py or by hand)")
    host = load(HOSTS / (channel_of(root) or "-") / "host.json", {})
    out = root / "plan" / "host_lines.json"
    lines = load(out, {})
    for c in clips:
        if c["id"] in lines and not force:
            continue
        said = " ".join(b.get("text", "") for b in c.get("beats", []))
        lines[c["id"]] = {"intro": draft_line(said), "signoff": host.get("signoff", "Follow for more"), "draft": True}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(lines, indent=1, ensure_ascii=False), encoding="utf-8")
    for k, v in lines.items():
        print(f"{k}: \"{v['intro']}\" ... \"{v['signoff']}\"" + ("  (draft: rewrite, then remove \"draft\")" if v.get("draft") else ""))
    print(f"-> {out}")


def cmd_voice(root: Path, tts: str | None) -> None:
    rules = load(root / "rules.json", {})
    host = load(HOSTS / (channel_of(root) or "-") / "host.json", {})
    tts = tts or host.get("tts_cmd")
    if not voice_allowed(root, rules):
        sys.exit("no host voice here: " + voice_blocked_reason(root, rules) + ". The host stays captions-only.")
    if not tts:
        sys.exit("no text-to-speech command: pass --tts \"<local command with {text} and {out}>\" or set tts_cmd in "
                 "host.json, or drop recorded files in host_audio\\<clip>_intro.wav / _signoff.wav")
    lines = load(root / "plan" / "host_lines.json", {})
    folder = root / "host_audio"
    folder.mkdir(exist_ok=True)
    for cid, v in lines.items():
        for part in ("intro", "signoff"):
            out = folder / f"{cid}_{part}.wav"
            cmd = [x.replace("{text}", v[part]).replace("{out}", str(out)) for x in shlex.split(tts)]
            subprocess.run(cmd, check=True)
            print("wrote", out)


# ---------- rules ----------

def is_organic(root: Path, rules: dict) -> bool:
    return bool(rules.get("organic")) or root.name.startswith("own_")


def voice_blocked_reason(root: Path, rules: dict) -> str:
    if not is_organic(root, rules):
        return "campaign posts never get an added voice (CLAUDE.md; check_plan.py fails them)"
    if rules.get("ai_voice_banned"):
        return "rules.json says ai_voice_banned"
    if not rules.get("host_voice"):
        return 'rules.json has no "host_voice": true'
    return ""


def voice_allowed(root: Path, rules: dict) -> bool:
    return not voice_blocked_reason(root, rules)


def host_on(rules: dict) -> tuple[bool, str]:
    """Is the host on for this campaign, and why. rules.json "host": true / false decides; when it is missing or
    null, the page's own default does (hosts\\<channel>\\host.json "default_on"; on for all three pages)."""
    if rules.get("host") is not None:
        return bool(rules["host"]), "rules.json"
    cfg = load(HOSTS / str(rules.get("channel")) / "host.json", {})
    return bool(cfg.get("default_on")), f"page default (hosts/{rules.get('channel')}/host.json)"


def setup(root: Path) -> dict | None:
    """What edit_viral.py needs for this campaign, or None when the host is off. Exits on a half-set-up host."""
    rules = load(root / "rules.json", {})
    on, why = host_on(rules)
    if not on:
        return None
    ch = rules.get("channel")
    folder = HOSTS / (ch or "-")
    cfg = load(folder / "host.json", None)
    if not cfg:
        sys.exit(f'the host is on ({why}), but there is no hosts\\{ch}\\host.json: run host.py make {ch}')
    lines = load(root / "plan" / "host_lines.json", {})
    if not lines:
        sys.exit(f"the host is on ({why}), but plan\\host_lines.json is missing: run host.py lines <campaign>, "
                 "rewrite the drafts, then render")
    if rules.get("host_note"):
        print(f"host on. Campaign note: {rules['host_note']}")
    return {"cfg": cfg, "folder": folder, "lines": lines, "voice": voice_allowed(root, rules), "root": root,
            "signoff": rules.get("host_signoff", True)}   # false: a brief limits on-screen text to its own lines


# ---------- placement and overlays (called by edit_viral.py) ----------

def _overlap(a, b) -> int:
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


CAPTION_ROW = (W // 2 - 356, 1290, W // 2 + 356, SAFE_BOTTOM)   # where the word captions sit


def corners() -> list[tuple[str, int, int]]:
    return [("bottom-left", SAFE_LEFT + 6, SAFE_BOTTOM - SIZE - 12),
            ("top-left", SAFE_LEFT + 6, SAFE_TOP + 12),
            ("top-right", W - SAFE_LEFT - 6 - SIZE, SAFE_TOP + 12),
            ("bottom-right", SAFE_RIGHT - SIZE - 8, SAFE_BOTTOM - SIZE - 12)]


def bubble_spots(corner: str, x: int, y: int, bw: int, bh: int) -> list[tuple[str, int, int]]:
    """Where the speech bubble can go for a character at (x, y): beside it or above/below it, inside the safe area."""
    right_edge = SAFE_RIGHT if corner.startswith("bottom") else W - SAFE_LEFT
    out = []
    if corner.endswith("left"):
        out.append(("right", x + SIZE + GAP, y + (SIZE - bh) // 2))
    else:
        out.append(("left", x - GAP - bw, y + (SIZE - bh) // 2))
    vx = x if corner.endswith("left") else x + SIZE - bw
    out.append(("above", vx, min(y - bh - GAP, CAPTION_ROW[1] - GAP - bh)) if corner.startswith("bottom")
               else ("below", vx, y + SIZE + GAP))
    return [(w, bx, by) for w, bx, by in out
            if SAFE_LEFT <= bx and bx + bw <= right_edge and SAFE_TOP <= by and by + bh <= SAFE_BOTTOM]


def place(prot: dict, bw: int, bh: int) -> dict:
    """Character corner and bubble spot together: covers none of the protected areas (facecam, in-game cam, action,
    hook) if it can, else the least. The bubble may not sit on the caption row (it would hide the words), and the
    character only in a bottom corner, where the captions narrow for it."""
    best = None
    hard, soft = prot.get("hard", []), prot.get("soft", [])
    for rank, (corner, x, y) in enumerate(corners()):
        char = (x, y, x + SIZE, y + SIZE)
        for k, (where, bx, by) in enumerate(bubble_spots(corner, x, y, bw, bh)):
            bub = (bx, by, bx + bw, by + bh)
            cost = (1000 * sum(_overlap(char, p) + _overlap(bub, p) for p in hard)     # never the facecams
                    + 10 * sum(_overlap(char, p) for p in soft) + sum(_overlap(bub, p) for p in soft)
                    + 10 * _overlap(bub, CAPTION_ROW))
            key = (cost, rank, k)
            if best is None or key < best[0]:
                best = (key, {"corner": corner, "x": x, "y": y, "bubble": where, "bx": bx, "by": by,
                              "covers": cost})
    return best[1]


def caption_space(x: int, corner: str, default: int, hard: list[tuple] = ()) -> list:
    """[width, centre x] for the word captions. With the character beside the caption band they take the widest
    free stretch of the caption row (between the safe edges, the character and any facecam the row crosses)
    instead of shrinking around the middle."""
    if not corner.startswith("bottom"):
        return [default, W / 2]
    blocks = [(x - GAP, x + SIZE + GAP)] + [(r[0] - GAP, r[2] + GAP) for r in hard
                                           if r[1] < CAPTION_ROW[3] and r[3] > CAPTION_ROW[1]]
    free, lo = [], SAFE_LEFT
    for a, b in sorted(blocks):
        if a > lo:
            free.append((lo, min(a, SAFE_RIGHT)))
        lo = max(lo, b)
    if lo < SAFE_RIGHT:
        free.append((lo, SAFE_RIGHT))
    a, b = max(free, key=lambda f: f[1] - f[0], default=(SAFE_LEFT, SAFE_RIGHT))
    return [min(default, b - a), (a + b) / 2]


def bubble_png(path: Path, text: str, name: str, accent: str) -> tuple[int, int]:
    """A speech bubble card (no tail: it sits right next to the character). Returns its size."""
    fpath = find_font("black")
    f = ImageFont.truetype(fpath, 40) if fpath else ImageFont.load_default()
    fn = ImageFont.truetype(fpath, 26) if fpath else ImageFont.load_default()
    maxw = 520
    words, lines, cur = text.split(), [], ""
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    for w in words:
        t = (cur + " " + w).strip()
        if cur and probe.textlength(t, font=f) > maxw - 48:
            lines.append(cur)
            cur = w
        else:
            cur = t
    lines.append(cur)
    tw = max(max(probe.textlength(s, font=f) for s in lines), probe.textlength(name.upper(), font=fn))
    bw, bh = int(tw + 48), 40 + 50 * len(lines) + 20
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=26, fill=(18, 18, 28, 235), outline=rgb(accent), width=4)
    d.text((24, 12), name.upper(), font=fn, fill=rgb(accent))
    for k, line in enumerate(lines):
        d.text((24, 46 + 50 * k), line, font=f, fill=(255, 255, 255))
    im.save(path)
    return bw, bh


def duration(p: Path) -> float | None:
    if not p.exists():
        return None
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                         capture_output=True, text=True).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return None


def strip_space(default: int) -> list:
    """[width, centre x] of the strip's text area when the host sits at the strip's left end."""
    a = SAFE_LEFT + STRIP_SIZE + STRIP_GAP
    return [min(default, SAFE_RIGHT - a), (a + SAFE_RIGHT) / 2]


STRIP_SIZE = 116                  # the character's size inside the 132 px caption strip
STRIP_GAP = 40                    # clear space between the character and any text in the strip (never touching)


def strip_line_png(path: Path, text: str, accent: str, box: tuple) -> tuple[int, int]:
    """The host's line as text in the strip, right of the character, in the page's accent colour with an outline:
    one line at up to 42 px, else two lines. Returns the card's top-left corner (the card is the text area)."""
    fpath = find_font("black")
    w_area = strip_space(10 ** 6)[0]
    x0 = SAFE_LEFT + STRIP_SIZE + STRIP_GAP
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))

    def fnt(sz):
        return ImageFont.truetype(fpath, sz) if fpath else ImageFont.load_default()
    lines, size = [text], 42
    while size > 32 and probe.textlength(text, font=fnt(size)) > w_area - 12:
        size -= 2
    if probe.textlength(text, font=fnt(size)) > w_area - 12:          # two lines
        size, words, lines, cur = 36, text.split(), [], ""
        for wd in words:
            t = (cur + " " + wd).strip()
            if cur and probe.textlength(t, font=fnt(size)) > w_area - 12:
                lines.append(cur)
                cur = wd
            else:
                cur = t
        lines.append(cur)
        while size > 28 and max(probe.textlength(x, font=fnt(size)) for x in lines) > w_area - 12:
            size -= 2
    bh = box[3] - box[1]
    im = Image.new("RGBA", (w_area, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lh = int(size * 1.18)
    y = (bh - lh * len(lines)) // 2
    for k, line in enumerate(lines[:2]):
        tw = probe.textlength(line, font=fnt(size))
        d.text(((w_area - tw) / 2, y + k * lh), line, font=fnt(size), fill=rgb(accent), stroke_width=4,
               stroke_fill=(0, 0, 0))
    bb = im.getbbox() or (0, 0, 2, 2)
    im.crop(bb).save(path)
    return (x0 + bb[0], box[1] + bb[1])


def strip_overlays(h: dict, clip_id: str, tmp: Path, total: float, cta_secs: float, box: tuple,
                   after: float) -> dict:
    """The host inside the caption strip (default since 1 Dec 2026): the character small at the strip's left end for
    the whole clip, its setup line as strip text right after the hook, the sign-off as strip text at the end. Nothing
    of the host is on the face, the game or the picture."""
    cfg, folder = h["cfg"], h["folder"]
    line = h["lines"].get(clip_id)
    if not line:
        sys.exit(f"host on, but plan\\host_lines.json has no line for {clip_id}: run host.py lines <campaign>")
    if line.get("draft"):
        print(f"   host line for {clip_id} is still the draft: \"{line['intro']}\"")
    size = STRIP_SIZE
    x, y = SAFE_LEFT, box[1] + (box[3] - box[1] - size) // 2
    idle, talk = tmp / "host_idle.png", tmp / "host_talk.png"
    Image.open(folder / cfg.get("idle", "idle.png")).convert("RGBA").resize((size, size), Image.LANCZOS).save(idle)
    Image.open(folder / cfg.get("talk", "talk.png")).convert("RGBA").resize((size, size), Image.LANCZOS).save(talk)
    voice = h["voice"]
    adir = h["root"] / "host_audio"
    wi, ws = adir / f"{clip_id}_intro.wav", adir / f"{clip_id}_signoff.wav"
    di = duration(wi) if voice else None
    ds = duration(ws) if voice else None
    t_in = di or min(3.4, max(2.2, 0.36 * len(line["intro"].split())))
    a0, a1 = after, min(total - cta_secs, after + t_in)
    t_out = ds or 1.8
    out_end = total - cta_secs
    out_start = max(a1 + 0.5, out_end - t_out)
    sign = h.get("signoff", True) and line.get("signoff", cfg.get("signoff", "Follow for more"))
    page_sign = cfg.get("signoff")
    if sign and page_sign and sign != page_sign:
        print(f"   host sign-off for {clip_id} differs from the page's (\"{page_sign}\"): the same sign-off in every "
              "video is what makes it recognisable")
    accent = cfg.get("accent", "#FFD60A")
    bi, bs = tmp / "host_intro.png", tmp / "host_signoff.png"
    pi = strip_line_png(bi, line["intro"], accent, box)
    ps = strip_line_png(bs, sign, accent, box) if sign else None
    if not sign or out_start >= out_end:
        sign, ds, out_start, out_end = None, None, total + 1, total + 1
    mouth = "lt(mod(t,0.3),0.15)"
    talking = f"(between(t,{a0:.3f},{a1:.3f})+between(t,{out_start:.3f},{out_end:.3f}))"
    ovs = [(idle, 0.0, total + 1, f"not({talking}*{mouth})", (x, y)),
           (talk, 0.0, total + 1, f"{talking}*{mouth}", (x, y)),
           (bi, a0, a1, None, pi)] + ([(bs, out_start, out_end, None, ps)] if sign else [])
    audio = [(wi, a0)] if di else []
    audio += [(ws, out_start)] if ds else []
    duck = ([(a0, a0 + di)] if di else []) + ([(out_start, out_start + ds)] if ds else [])
    return {"ovs": ovs, "audio": audio, "duck": duck, "corner": "strip", "x": x, "y": y, "voice": bool(audio),
            "bubble": "strip", "hard": [], "strip_free": a1}


def overlays(h: dict, clip_id: str, tmp: Path, protected: dict, total: float, cta_secs: float,
             strip: tuple | None = None, after: float = 0.0) -> dict:
    """The host's overlays and sound for one clip: {"ovs": [(png, t0, t1, enable expr or None, (x, y))],
    "audio": [(wav, start s)], "duck": [(t0, t1)], "corner", "x", "y", "voice"}."""
    if strip:
        return strip_overlays(h, clip_id, tmp, total, cta_secs, strip, after)
    cfg, folder = h["cfg"], h["folder"]
    line = h["lines"].get(clip_id)
    if not line:
        sys.exit(f"host on, but plan\\host_lines.json has no line for {clip_id}: run host.py lines <campaign>")
    if line.get("draft"):
        print(f"   host line for {clip_id} is still the draft: \"{line['intro']}\"")
    size = SIZE
    idle, talk = tmp / "host_idle.png", tmp / "host_talk.png"
    Image.open(folder / cfg.get("idle", "idle.png")).convert("RGBA").resize((size, size), Image.LANCZOS).save(idle)
    Image.open(folder / cfg.get("talk", "talk.png")).convert("RGBA").resize((size, size), Image.LANCZOS).save(talk)
    voice = h["voice"]
    adir = h["root"] / "host_audio"
    wi, ws = adir / f"{clip_id}_intro.wav", adir / f"{clip_id}_signoff.wav"
    di = duration(wi) if voice else None
    ds = duration(ws) if voice else None
    t_in = di or min(3.4, max(2.2, 0.36 * len(line["intro"].split())))
    t_out = ds or 1.8
    out_end = total - cta_secs
    out_start = max(t_in + 0.5, out_end - t_out)
    bi, bs = tmp / "host_intro.png", tmp / "host_signoff.png"
    si = bubble_png(bi, line["intro"], cfg.get("name", "host"), cfg.get("accent", "#FFD60A"))
    sign = h.get("signoff", True) and line.get("signoff", cfg.get("signoff", "Follow for more"))
    ss = bubble_png(bs, sign, cfg.get("name", "host"), cfg.get("accent", "#FFD60A")) if sign else (0, 0)
    if not sign:                                         # no sign-off: the host only opens the clip
        ds, out_start, out_end = None, total + 1, total + 1
    spot = place(protected, max(si[0], ss[0]), max(si[1], ss[1]))     # one spot that fits both bubbles
    x, y, corner = spot["x"], spot["y"], spot["corner"]
    pi, ps = (spot["bx"], spot["by"]), (spot["bx"], spot["by"])
    if spot["covers"]:
        print(f"   host: no fully free corner, the least covered one is {corner} (bubble {spot['bubble']}): check it")
    mouth = "lt(mod(t,0.3),0.15)"                       # the mouth opens and closes while the host talks
    talking = f"(between(t,0,{t_in:.3f})+between(t,{out_start:.3f},{out_end:.3f}))"
    ovs = [(idle, 0.0, total + 1, f"not({talking}*{mouth})", (x, y)),
           (talk, 0.0, total + 1, f"{talking}*{mouth}", (x, y)),
           (bi, 0.0, t_in, None, pi)] + ([(bs, out_start, out_end, None, ps)] if sign else [])
    audio = [(wi, 0.0)] if di else []
    audio += [(ws, out_start)] if ds else []
    duck = ([(0.0, t_in)] if di else []) + ([(out_start, out_start + ds)] if ds else [])
    return {"ovs": ovs, "audio": audio, "duck": duck, "corner": corner, "x": x, "y": y, "voice": bool(audio),
            "bubble": spot["bubble"], "hard": protected.get("hard", [])}


def cmd_status(root: Path) -> None:
    rules = load(root / "rules.json", {})
    ch = rules.get("channel")
    on, why = host_on(rules)
    print(f"campaign {root.name}, channel {ch}: host {'ON' if on else 'off'} ({why})"
          + (f" · note: {rules['host_note']}" if rules.get("host_note") else ""))
    print(f"  character: {'hosts/' + str(ch) + '/host.json' if (HOSTS / str(ch) / 'host.json').exists() else 'none (host.py make)'}")
    print(f"  lines: {len(load(root / 'plan' / 'host_lines.json', {}))} clips in plan/host_lines.json")
    print("  voice: " + ("allowed (files in host_audio/)" if voice_allowed(root, rules) else
                         "captions only: " + voice_blocked_reason(root, rules)))


def main() -> None:
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "make":
        cmd_make(a[1], a[a.index("--name") + 1] if "--name" in a else "",
                 {k: a[a.index(k) + 1] for k in ("--style", "--accent", "--body", "--signoff") if k in a})
    elif len(a) >= 2 and a[0] == "lines":
        cmd_lines(campaign.resolve(a[1]), "--force" in a)
    elif len(a) >= 2 and a[0] == "voice":
        cmd_voice(campaign.resolve(a[1]), a[a.index("--tts") + 1] if "--tts" in a else None)
    elif len(a) >= 2 and a[0] == "status":
        cmd_status(campaign.resolve(a[1]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
