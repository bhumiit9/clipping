r"""Find stream moments worth clipping from how the room reacted, then keep only the ones a stranger can follow.

usage: hype_moments.py <campaign> [options]
  --sources a,b          only these files in source\ (names without .mp4); default: every .mp4 there
  --chat FILE[@offset]   chat replay for the source (one source only): chat_replay.py's {"t","m"} .jsonl.gz, or
                         yt-dlp's .live_chat.json. offset = the stream's second at the file's first frame (default
                         0), for footage that is a window cut out of a longer stream. Without --chat, a sidecar next
                         to the file is used when there is one: source\<name>.chat.jsonl.gz or
                         source\<name>.live_chat.json, with the offset in source\<name>.chat_offset.txt.
  --chat-lag 6           seconds chat types after what it reacts to (the chat curve is moved back by this)
  --min 20 --max 45      clip length in seconds: the uncut stretch (with --tighten: as played after speech_edit.py
                         cuts the pauses)
  --top 8                moments to keep
  --cam auto|none|x,y,w,h   facecam rect (0-1 of the frame) for the streamer layout. auto (default) looks for a
                         face that stays put in one place across the source and writes analysis\<source>\cam_check.jpg
                         to check it by eye; none = no facecam.
  --floor 0.5            drop moments whose hype is under this share of the best one (0 = keep all)
  --keep-context         keep moments that need backstory (they stay flagged)
  --min-signals 1        drop moments where fewer signals fired (2 = only where audio, chat and hook words agree
                         at least two ways). Either way, moments with two or more signals rank first.
  --names "A,B"          names that count as hook words when said (characters, missions, places), on top of
                         rules.json "hook_names" (e.g. GTA 6: Lucia, Jason, Vice City, Leonida)
  --cold-open            open each clip on a 1-2 s teaser of its payoff, then the build-up (a jump cut; off by
                         default: clips are one continuous take unless a campaign asks for this)
  --tighten              the clip spec asks speech_edit.py to cut pauses and ums (jump cuts; off by default)
  --spec FILE            where to write the clips spec (default plan\clips_spec.json, or plan\clips_spec_hype.json
                         when clips_spec.json already exists; it is never overwritten)
Works on any footage file: downloaded VODs, campaign footage folders, windows cut from a stream. If
analysis\<source>\transcript.json is missing it runs transcribe.py first (word timings are needed for sentence
cuts, word captions and the backstory check).

1. Hype score, per second of the source (0-1):
   audio  sudden jumps in loudness (this second against the 4 s before it: a laugh, a shout, a scream starting)
          and loudness against the stream's own level over the surrounding 5 minutes (a streamer's normal talking
          is not hype). analysis\<source>\events.json from sound_events.py (laughter, screams, cheers) adds to it.
   chat   messages per second against the stream's own chat speed over the surrounding 5 minutes (4x = full
          score), moved back by --chat-lag.
   words  hook words in the transcript: "no way", "oh my god", "let's go", "what the", "are you kidding", laughter
          ("ha ha", "lol"), shouted ALL-CAPS words, exclamation marks, stretched words ("noooo", "bruhhh"), a
          "what?!" on its own, "bro" / "chat" called out at the start of a sentence, and the campaign's names
          (rules.json "hook_names" / --names: characters, missions, places). Cheap: no video is analysed at all.
   hype = 0.45 audio + 0.35 chat + 0.20 words with a chat replay, else 0.70 audio + 0.30 words (renormalised).
2. Candidates: the hype curve's peaks, at least 20 s apart (nearby spikes merge into one), each listing which
   signals fired around it. Peaks where two or more signals agree rank ahead of single-signal ones (a loud
   noise alone is often a gunshot or music, not a reaction). Each becomes the payoff of a 20-45 s clip cut on whole sentences that ENDS RIGHT AFTER
   THE REACTION: within a few seconds of the hype falling back under half its peak. Every start sentence in range
   is tried; the best window is kept. By default each clip is ONE CONTINUOUS STRETCH of the source, starting a few
   seconds before the action and ending right after the reaction: no cuts inside it at all.
3. No backstory needed: the transcript before and inside each window is read the way a stranger scrolling past
   would hear it. Points are lost for: opening on "he / that / and / because" or mid-sentence; starting on the
   answer to a question asked just before the cut; "like I said / remember when / told you / earlier / again / that
   guy" pointing back at earlier talk; "he / she / they" before the clip has said who; a name the clip keeps using
   that was introduced before it; the big reaction landing in the first 3 s (its cause happened before the clip).
   Under 0.6 = needs context: dropped (or kept and flagged with --keep-context). Because start sentences are
   searched, a window that can take in its own setup does so and passes.
   With --cold-open only: the clip opens on a 1-2 s cold open of the reaction itself (a hook word or exclamation at the
   peak, e.g. "No way! I made it!"; else whatever was said at the loud peak; else the reaction's own sound and
   picture when Whisper wrote no words for it), then plays the build-up and ends right after the same reaction. So the payoff lands in
   the first second or two, and the hook is in frame 1. A moment with nothing loud or said at its peak to open on,
   or whose reaction line points back at earlier talk, is dropped (--no-cold-open turns this off).
4. Picks the best --top moments, non-overlapping, and writes:
   analysis\hype_moments.json / .md   ranked moments: scores, reasons, the context check's notes
   analysis\<source>\hype_curve.json   the per-second audio, chat and hype curves
   plan\clips_spec*.json               for speech_edit.py: layout "stack" (facecam on top, the whole game frame
                                       below) when a facecam is found, else "speaker"; segments in seconds:
                                       the cold open, then the clip on its sentence boundaries; word captions
                                       come from speech_edit.py. Hooks are
                                       left blank ("hook_idea" holds the opening line): write them, facts
                                       only, at most four words (they sit on one line of the caption strip).
   Then: speech_edit.py <campaign> [--spec <file>] -> edit_viral.py -> predict.py -> finish.py, as for any clip.
   Captions and hooks stay in the safe zone through edit_viral.py and finish.py (CLAUDE.md).
These are signals from the footage, not predictions: watch every pick before it ships.
"""
from __future__ import annotations

import gzip
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # scripts here run with python -P
import campaign  # noqa: E402
import find_moments as fm  # noqa: E402
import speech_edit as se  # noqa: E402

SR = 8000                   # audio analysis rate
HOP = 0.25                  # loudness frame, seconds
NEEDS_CONTEXT = 0.6         # backstory score under this = a stranger would be lost
BACKREF = re.compile(
    r"\b(like i said|as i said|like we said|as we said|i told you|told you|you saw|we saw|you guys saw|"
    r"remember (when|that|what|how|the)|earlier|from before|last time|again|same (thing|one|guy)|that guy|"
    r"that thing|this guy|going back|back to (the|what)|what i (said|was saying)|as i mentioned|he's back|"
    r"that's why|this is why)\b", re.I)
PRONOUNS = {"he", "she", "they", "him", "her", "them", "his", "hers", "their", "theirs"}
PERSON_NOUNS = {"guy", "guys", "man", "woman", "dude", "girl", "boy", "kid", "friend", "bro", "brother", "sister",
                "mom", "dad", "streamer", "player", "chat", "viewer", "boss", "enemy", "teammate", "opponent"}
NOT_NAMES = {"I", "I'm", "I'll", "I've", "I'd", "OK", "Okay", "Oh", "God", "Chat", "Bro", "No", "Yes", "Yeah"}
HOOK_PHRASES = re.compile(
    r"^(no way|oh my god|oh my gosh|omg|let'?s go+|what the|holy|oh no|no no|are you kidding|you'?re kidding|"
    r"i can'?t believe|unbelievable|insane|crazy|wait wait|bro what|yo+ what|wow|clutch|get out)\b", re.I)
LAUGH = {"ha", "haha", "hahaha", "hahahaha", "lol", "lmao", "lmfao", "hehe"}
CALLOUT = {"bro", "broo", "brooo", "bruh", "bruhh", "chat", "yo"}
STRETCHED = re.compile(r"([a-z])\1\1")          # "noooo", "ahhh", "bruhhh": a word dragged out loud
NAMES: list[str] = []                              # rules.json "hook_names" + --names, lower case
W_AUDIO, W_CHAT, W_WORDS = 0.45, 0.35, 0.20      # how the three signals combine (renormalised without chat)
TEASER = (1.0, 2.2)                               # the cold open: seconds of the reaction shown first
TAIL = 3.0                                        # end at most this long after the reaction has died down
TIGHTEN = [False]                                 # --tighten: lengths as played after pauses are cut


# ---------- signals ----------

def audio_curve(src: Path, n: int, events: Path) -> tuple[np.ndarray, list[str]]:
    """Per-second audio hype 0..1: sudden jumps plus loudness over the stream's own level, plus heard reactions."""
    proc = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le",
                           "-"], capture_output=True)
    x = np.frombuffer(proc.stdout, np.int16).astype(np.float32) / 32768.0
    hop = int(SR * HOP)
    m = len(x) // hop
    if m < 8:
        return np.zeros(n), ["no usable audio"]
    db = 20 * np.log10(np.sqrt((x[:m * hop].reshape(m, hop) ** 2).mean(axis=1)) + 1e-5)
    fps = int(round(1 / HOP))
    voiced = db > np.percentile(db, 10) + 6              # frames with someone (or something) audible
    half = int(150 / HOP)
    usual = np.zeros(m)                                  # the usual voiced level over the surrounding 5 minutes
    for i in range(0, m, fps):
        ref = db[max(0, i - half):i + half][voiced[max(0, i - half):i + half]]
        usual[i:i + fps] = float(np.median(ref)) if len(ref) else float(np.median(db))
    jump, level = np.zeros(m), np.maximum(0.0, db - usual)
    for i in range(m):
        # this frame against how loud the voice just was: the voiced frames of the 4 s before it, or the usual
        # level after a pause (so plain talk starting after a silence is not a "jump")
        prev = db[max(0, i - 4 * fps):i][voiced[max(0, i - 4 * fps):i]]
        ref = float(np.median(prev)) if len(prev) >= fps else usual[i]
        jump[i] = max(0.0, db[i] - max(ref, usual[i] - 3))
    per = np.zeros(n)
    for s in range(n):
        a, b = s * fps, min(m, (s + 1) * fps)
        if b > a:
            # a 15 dB jump or 12 dB over the usual level is a clear shout or laugh
            per[s] = 0.5 * min(1.0, jump[a:b].max() / 12) + 0.5 * min(1.0, level[a:b].max() / 12)
    notes = []
    if events.exists():
        try:
            ev = json.loads(events.read_text(encoding="utf-8"))
            for r in ev.get("rows", []):
                s = int(r["t"])
                v = max(r.get(k, 0.0) for k in ("laughter", "scream", "cheer"))
                if 0 <= s < n and v >= 0.35:
                    per[s] = max(per[s], 0.4 + 0.6 * v)
            notes.append("reactions from sound_events.py")
        except Exception:  # noqa: BLE001
            pass
    return per, notes


def chat_times(path: Path) -> list[float]:
    """Message times (seconds of the stream) from chat_replay.py's .jsonl.gz or yt-dlp's .live_chat.json."""
    out = []
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as f:
        for line in f:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "t" in d:
                out.append(float(d["t"]))
                continue
            r = d.get("replayChatItemAction", {})
            if r.get("videoOffsetTimeMsec") is not None:
                for act in r.get("actions", []):
                    item = act.get("addChatItemAction", {}).get("item", {})
                    if item.get("liveChatTextMessageRenderer") or item.get("liveChatPaidMessageRenderer"):
                        out.append(float(r["videoOffsetTimeMsec"]) / 1000)
    return out


def find_chat(src: Path, arg: str | None) -> tuple[Path | None, float]:
    if arg:
        p, _, off = arg.partition("@")
        return Path(p), float(off or 0)
    for side in (src.with_name(src.stem + ".chat.jsonl.gz"), src.with_name(src.stem + ".live_chat.json")):
        if side.exists():
            off = src.with_name(src.stem + ".chat_offset.txt")
            return side, float(off.read_text().strip() or 0) if off.exists() else 0.0
    return None, 0.0


def chat_curve(times: list[float], offset: float, lag: float, n: int) -> np.ndarray | None:
    """Per-second chat burst 0..1: speed over the stream's own speed (4x = 1), moved back by the chat's lag."""
    t = np.array(times) - offset - lag
    t = t[(t >= 0) & (t < n)]
    if len(t) < 20:
        return None
    count = np.bincount(t.astype(int), minlength=n)[:n].astype(float)
    speed = np.convolve(count, np.ones(5) / 5, mode="same")          # messages per second over 5 s
    out = np.zeros(n)
    for s in range(n):
        ref = speed[max(0, s - 150):s + 150]
        base = max(0.2, float(np.median(ref)))
        out[s] = min(1.0, max(0.0, (speed[s] / base - 1) / 3))
    return out


def words_curve(words: list[tuple], n: int) -> np.ndarray:
    """Per-second 0..1 from the transcript: hook phrases, laughter, shouted caps and exclamation marks."""
    raw = np.zeros(n + 1)
    toks = [(a, re.sub(r"[^\w' ]", "", w).lower(), w) for a, _, w in words]
    for k, (t, low, orig) in enumerate(toks):
        if not 0 <= t < n:
            continue
        s = int(t)
        phrase = " ".join(x[1] for x in toks[k:k + 4])
        if HOOK_PHRASES.match(phrase):
            raw[s] += 0.6
        if low in LAUGH:
            raw[s] += 0.35
        elif STRETCHED.search(low) and low not in ("www",):
            raw[s] += 0.3
        sent_start = k == 0 or re.search(r"[.!?]$", toks[k - 1][2] or "")
        if low in CALLOUT and (sent_start or re.search(r"[!?,]$", orig)):
            raw[s] += 0.3
        if low == "what" and re.search(r"[!?]", orig) and (sent_start or k + 1 >= len(toks)
                                                         or re.search(r"[.!?]$", orig)):
            raw[s] += 0.4
        if any(phrase.startswith(nm) for nm in NAMES):
            raw[s] += 0.25
        if "!" in orig:
            raw[s] += 0.25
        core = re.sub(r"[^A-Za-z]", "", orig)
        if len(core) >= 3 and core.isupper():
            raw[s] += 0.25
    sm = np.array([raw[max(0, i - 1):i + 2].sum() for i in range(n)])     # a reaction spans a couple of seconds
    return np.clip(sm, 0, 1)


def signals_at(curves: dict, peak: int) -> list[str]:
    """Which signals fired around a candidate (within 3 s of its peak)."""
    return [k for k, c in curves.items() if c is not None and c[max(0, peak - 3):peak + 4].max(initial=0) >= 0.4]


def reaction_end(hype: np.ndarray, peak: int) -> int:
    """The second the reaction dies down: hype back under half its peak, at most 10 s after it."""
    lvl = 0.5 * hype[peak]
    k = peak
    while k + 1 < len(hype) and k - peak < 10 and hype[k + 1] >= lvl:
        k += 1
    return k


def teaser(words: list[tuple], peak: int, end: int) -> dict | None:
    """The cold open: 1-2 s of the words spoken at the reaction (a hook word, a laugh, an exclamation), shown first
    so the payoff lands in the first second or two. None when nothing was said there."""
    cand = [k for k, (a, b, w) in enumerate(words) if peak - 1.5 <= a <= end + 0.5]
    for k in cand:
        w = words[k][2]
        low = re.sub(r"[^\w' ]", "", w).lower()
        phrase = " ".join(re.sub(r"[^\w' ]", "", x[2]).lower() for x in words[k:k + 4])
        if not (HOOK_PHRASES.match(phrase) or low in LAUGH or "!" in w or (len(w) >= 3 and w.isupper())):
            continue
        while (k > 0 and not re.search(r"[.!?,]$", words[k - 1][2]) and words[k][0] - words[k - 1][1] <= 0.3
               and words[k][1] - words[k - 1][0] <= TEASER[1] / 2):
            k -= 1                                      # start on the phrase, not mid-phrase ("Pay up!", not "up!")
        j = k
        while (j + 1 < len(words) and words[j + 1][1] - words[k][0] <= TEASER[1]
               and words[j + 1][0] - words[j][1] <= 0.45):
            j += 1
        for b in range(j, k, -1):                      # stop on a finished exclamation or sentence if one fits
            if re.search(r"[.!?]$", words[b][2]) and words[b][1] - words[k][0] >= 0.6:
                j = b
                break
        if words[j][1] - words[k][0] >= TEASER[0] * 0.6 and j > k:
            text = " ".join(x[2] for x in words[k:j + 1])
            return {"start": round(words[k][0], 2), "end": round(words[j][1], 2), "text": text,
                    "length": round(words[j][1] - words[k][0] + 0.3, 2), "kind": "hook words"}
    return None


def cold_open(words: list[tuple], peak: int, end: int, audio: np.ndarray) -> dict | None:
    """The 1-2 s the clip opens on. First choice: a hook word, laugh or exclamation at the reaction. Real
    transcripts rarely write a scream as "No way!", so then: whatever was said at the loud peak itself. Then: the
    reaction's own sound and picture with no words (a scream, a laugh Whisper left out). None = nothing loud there."""
    tz = teaser(words, peak, end)
    if tz:
        return tz
    loud = int(np.argmax(audio[max(0, peak - 2):peak + 3])) + max(0, peak - 2) if len(audio) else peak
    near = [w for w in words if loud - 0.5 <= w[0] <= loud + 1.8]
    if len(near) >= 2 and not BACKREF.search(" ".join(w[2] for w in near)):
        a, b = near[0][0], min(near[-1][1], near[0][0] + TEASER[1])
        near = [w for w in near if w[1] <= b + 0.01] or near[:2]
        return {"start": round(a, 2), "end": round(near[-1][1], 2), "text": " ".join(w[2] for w in near),
                "length": round(near[-1][1] - a + 0.3, 2), "kind": "words at the peak"}
    if len(audio) and audio[loud] >= 0.5:
        return {"start": round(max(0.0, loud - 0.3), 2), "end": round(loud + 1.5, 2), "text": "",
                "length": 1.8, "kind": "the reaction's own sound"}
    return None


# ---------- backstory ----------

def backstory(before: list[dict], inside: list[dict], hype: np.ndarray, start: float) -> tuple[float, list[str]]:
    """How well a stranger follows the window with no earlier context: 1 = fully, under NEEDS_CONTEXT = lost."""
    if not inside:
        return 0.5, ["no words in the window: judge it by eye"]
    notes, pen = [], 0.0
    first = inside[0]["text"]
    ss, sn = fm.standalone_score(first)
    if ss < 0.5:
        pen += 0.35
        notes += sn
    if before and before[-1]["text"].rstrip().endswith("?") and start - before[-1]["end"] < 3:
        pen += 0.3
        notes.append(f'starts on the answer to "{before[-1]["text"][-60:]}", asked just before the cut')
    text_in = " ".join(s["text"] for s in inside)
    refs = sorted({m.group(0).lower() for m in BACKREF.finditer(text_in)})
    if refs:
        pen += min(0.45, 0.2 * len(refs))
        notes.append("points back at earlier talk: " + ", ".join(f'"{r}"' for r in refs[:4]))
    opening = " ".join(s["text"] for s in inside[:2])
    toks = re.findall(r"[A-Za-z']+", opening)
    for k, w in enumerate(toks):                         # "he" before the clip has said who
        if w.lower() in PRONOUNS:
            prior = toks[:k]
            named = any(x.lower() in PERSON_NOUNS for x in prior) or any(
                x[:1].isupper() and x not in NOT_NAMES and j > 0 for j, x in enumerate(prior))
            if not named:
                pen += 0.25
                notes.append(f'says "{w}" before saying who')
            break
    names_in = [w for s in inside for j, w in enumerate(re.findall(r"[A-Za-z']+", s["text"]))
                if j > 0 and w[:1].isupper() and w not in NOT_NAMES]
    text_before = " ".join(s["text"] for s in before)
    carried = sorted({w for w in names_in if names_in.count(w) >= 2 and re.search(rf"\b{re.escape(w)}\b", text_before)})
    if carried:
        pen += min(0.2, 0.1 * len(carried))
        notes.append("leans on names introduced before the clip: " + ", ".join(carried[:3]))
    peak = int(np.argmax(hype)) if len(hype) else 0      # hype here is the window's own curve
    if len(hype) and peak < 3 and hype.max() >= 0.5:
        pen += 0.25
        notes.append("the big reaction is in the first 3 s: what caused it happened before the clip")
    return round(max(0.0, 1.0 - pen), 2), notes


# ---------- facecam ----------

def find_cam(src: Path, duration: float, check: Path) -> list[float] | None:
    """A face that stays in one place across the source = a facecam overlay. Returns its rect (0-1) or None."""
    import cv2
    det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    boxes, frames, W = [], 0, 640
    for k in range(24):
        t = duration * (k + 0.5) / 24
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1", "-vf",
                            f"scale={W}:-2", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
        img = cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_GRAYSCALE) if r.stdout else None
        if img is None:
            continue
        frames += 1
        h, w = img.shape
        found = det.detectMultiScale(img, 1.1, 5, minSize=(w // 30, w // 30))
        if len(found):
            x, y, fw, fh = max(found, key=lambda b: b[2] * b[3])
            boxes.append((x / w, y / h, fw / w, fh / h))
    if frames < 6 or len(boxes) < 0.4 * frames:
        return None
    b = np.array(boxes)
    c = np.median(b[:, :2] + b[:, 2:] / 2, axis=0)
    near = b[np.all(np.abs(b[:, :2] + b[:, 2:] / 2 - c) < 0.05, axis=1)]
    if len(near) < 0.4 * frames:
        return None                                       # the face moves around: a full-screen camera, not a facecam
    fx, fy, fw, fh = np.median(near, axis=0)
    if fw > 0.22 or 0.35 < fx + fw / 2 < 0.65:
        return None                                       # big or centred: the camera IS the picture
    cw, ch = min(0.4, fw * 3.2), min(0.5, fh * 3.2)               # a facecam frames the head and shoulders
    cx, cy = fx + fw / 2, fy + fh / 2 + 0.2 * fh
    rect = [round(max(0.0, min(1 - cw, cx - cw / 2)), 3), round(max(0.0, min(1 - ch, cy - ch / 2)), 3),
            round(cw, 3), round(ch, 3)]
    sw = 960
    x0, y0, x1, y1 = rect[0] * sw, rect[1] * sw * 9 / 16, (rect[0] + rect[2]) * sw, (rect[1] + rect[3]) * sw * 9 / 16
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{duration / 2:.2f}", "-i", str(src), "-frames:v", "1", "-vf",
                    f"scale={sw}:-2,drawbox=x={x0:.0f}:y={y0:.0f}:w={x1 - x0:.0f}:h={y1 - y0:.0f}:color=yellow:t=4",
                    str(check)])
    return rect


# ---------- windows ----------

def tight_len(sents: list[dict]) -> float:
    """How long the clip plays after speech_edit.py cuts pauses over 0.45 s down to a breath and drops um/uh:
    the length the viewer sees, which is what --min/--max mean."""
    words = [w for x in sents for w in x.get("words", []) if se.norm(w[2]) not in se.CUT_AUDIO]
    if not words:
        return sum(x["end"] - x["start"] for x in sents)
    total = 0.0
    for k, (a, b, _) in enumerate(words):
        total += b - a
        if k + 1 < len(words):
            gap = words[k + 1][0] - b
            total += gap if gap <= se.PAUSE else se.KEEP_AFTER + se.KEEP_BEFORE
    return total + 0.3

def windows(sents: list[dict], peak: int, n: int, lo: float, hi: float, hype: np.ndarray, sil: list,
            extra: float = 0.0, tighten: bool = False):
    """Every (start sentence, end sentence) pair that ends right after the reaction (no later than TAIL s after it
    dies down) and plays lo-hi long including `extra` (the cold open)."""
    rend = reaction_end(hype, peak)
    if not sents:
        a = max(0, rend + 2 - int((lo + hi) / 2))
        yield a, min(n, rend + 2), [], []
        return
    starts = [i for i, s in enumerate(sents) if peak - 2 * hi <= s["start"] <= peak - 0.35 * lo]
    e_min = max(peak + 0.5, rend - 0.5)                  # the reaction must have played out
    first_end = next((x["end"] for x in sents if x["end"] >= e_min), e_min)
    e_max = max(rend + TAIL, first_end)                  # no sentence ends in time: the first one after it
    for i in starts:
        for j in range(i, len(sents)):
            e = sents[j]["end"]
            if e < e_min:
                continue
            if e > e_max or e - sents[i]["start"] > 3 * hi:
                break
            # the length the viewer sees: the uncut stretch, or after the pauses are cut with --tighten
            played = (tight_len(sents[i:j + 1]) if tighten else e - sents[i]["start"] + 0.4) + extra
            if played > hi:
                break
            if played < lo:
                continue
            s0, _ = fm.snap_start(sil, sents[i]["start"], max(0.0, sents[i]["start"] - 0.15), 0.0)
            e0, _ = fm.snap_end(sil, e, e + 0.25, float(n))
            yield s0, e0, sents[i:j + 1], [x for x in sents[:i] if x["end"] > sents[i]["start"] - 120]


def score_window(s0, e0, inside, before, hype, audio, chat, sents_all, tz=None, words=None):
    seg = hype[int(s0):int(np.ceil(e0))]
    if not len(seg):
        return None
    top = np.sort(seg)[-max(1, len(seg) // 3):]
    peak_at = int(np.argmax(seg))
    h = 0.6 * float(seg.max()) + 0.4 * float(top.mean())
    late = peak_at >= 0.5 * len(seg)
    bs, bnotes = backstory(before, inside, seg, s0)
    if tz and BACKREF.search(tz["text"]):              # the first thing heard can't point back at earlier talk
        bs = round(max(0.0, bs - 0.3), 2)
        bnotes = bnotes + [f'the cold open "{tz["text"]}" points back at earlier talk']
    line, lnotes = fm.line_score(inside[0]["text"]) if inside else (0.5, [])
    nxt = next((x for x in sents_all if x["start"] >= e0 - 0.3), None)
    end, enotes = fm.ending_score(inside[-1]["text"], (nxt["start"] - inside[-1]["end"]) if nxt else 2.0) \
        if inside else (0.5, [])
    if tz:
        late = True                                     # the payoff is shown first and lands again at the end
    total = 0.45 * h + 0.3 * bs + 0.15 * line + 0.1 * end + (0.03 if late else -0.05)
    tail = e0 - (s0 + peak_at)
    return {"start": round(s0, 2), "end": round(e0, 2),
            "length": round((tight_len(inside) if (inside and TIGHTEN[0]) else e0 - s0) + (tz["length"] if tz else 0), 1),
            "teaser": tz, "payoff_at": 0.0 if tz else round(tight_len([x for x in inside if x["start"] < s0 + peak_at]), 1),
            "after_peak_s": round(tail, 1),
            "words": None if words is None else round(float(words[int(s0):int(np.ceil(e0))].max()), 2),
            "source_length": round(e0 - s0, 1), "score": round(total, 3),
            "hype": round(h, 3), "audio": round(float(audio[int(s0):int(np.ceil(e0))].max()), 2),
            "chat": None if chat is None else round(float(chat[int(s0):int(np.ceil(e0))].max()), 2),
            "peak_s": round(s0 + peak_at, 1), "payoff_late": late, "backstory": bs,
            "needs_context": bs < NEEDS_CONTEXT, "context_notes": bnotes, "notes": lnotes + enotes,
            "opening": inside[0]["text"] if inside else "", "closing": inside[-1]["text"] if inside else "",
            "context_before": " ".join(x["text"] for x in before[-3:])[-300:],
            "first_words": " ".join(inside[0]["text"].split()[:3]) if inside else "",
            "last_words": " ".join(inside[-1]["text"].split()[-3:]) if inside else ""}


def peaks(hype: np.ndarray, gap: int = 20, floor: float = 0.25) -> list[int]:
    sm = np.convolve(hype, np.ones(3) / 3, mode="same")
    order = np.argsort(-sm)
    out = []
    for i in order:
        if sm[i] < floor:
            break
        if all(abs(int(i) - j) >= gap for j in out):
            out.append(int(i))
    return out


def slug(text: str) -> str:
    w = [x for x in re.findall(r"[a-z0-9]+", text.lower()) if x not in fm.FILLER_OPEN][:4]
    return "_".join(w) or "moment"


# ---------- main ----------

def main() -> None:
    a = sys.argv[1:]
    if not a or a[0].startswith("-"):
        sys.exit(__doc__)

    def opt(k, d=None):
        return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d

    root = campaign.resolve(a[0])
    try:
        rules = json.loads((root / "rules.json").read_text(encoding="utf-8-sig"))
    except Exception:  # noqa: BLE001
        rules = {}
    NAMES[:] = [x.strip().lower() for x in list(rules.get("hook_names") or []) + opt("--names", "").split(",")
                if x.strip()]
    lo, hi, top = float(opt("--min", 20)), float(opt("--max", 45)), int(opt("--top", 8))
    want = set(opt("--sources", "").split(",")) - {""}
    srcs = [p for p in sorted((root / "source").glob("*.mp4")) if not want or p.stem in want]
    if not srcs:
        sys.exit(f"no .mp4 files in {root / 'source'}" + (f" named {', '.join(want)}" if want else ""))
    if opt("--chat") and len(srcs) > 1:
        sys.exit("--chat goes with one source: name it with --sources, or put a sidecar chat file next to each")
    analysis = root / "analysis"
    cam_arg = opt("--cam", "auto")
    cold = "--cold-open" in a and "--no-cold-open" not in a
    tighten = "--tighten" in a
    TIGHTEN[0] = tighten
    found, cams = [], {}
    for src in srcs:
        name = src.stem
        meta = fm.probe(src)
        n = int(meta["duration"])
        tr = analysis / name / "transcript.json"
        if not tr.exists():
            print(f"{name}: no transcript yet, running transcribe.py", flush=True)
            subprocess.run([sys.executable, "-P", str(HERE / "transcribe.py"), str(root), name], check=True)
        sents = fm.transcript_sentences(analysis, name)
        audio, anotes = audio_curve(src, n, analysis / name / "events.json")
        cpath, coff = find_chat(src, opt("--chat"))
        chat = chat_curve(chat_times(cpath), coff, float(opt("--chat-lag", 6)), n) if cpath else None
        allw = fm.transcript_words(analysis, name)
        words = words_curve(allw, n)
        if chat is not None:
            hype = W_AUDIO * audio + W_CHAT * chat + W_WORDS * words
        else:
            hype = (W_AUDIO * audio + W_WORDS * words) / (W_AUDIO + W_WORDS)
        (analysis / name).mkdir(parents=True, exist_ok=True)
        (analysis / name / "hype_curve.json").write_text(json.dumps(
            {"audio": audio.round(3).tolist(), "chat": None if chat is None else chat.round(3).tolist(),
             "words": words.round(3).tolist(), "hype": hype.round(3).tolist()}), encoding="utf-8")
        sil = fm.silences(src, analysis, name, meta["duration"])
        if cam_arg == "auto":
            cam = find_cam(src, meta["duration"], analysis / name / "cam_check.jpg")
            cams[name] = [round(float(v), 3) for v in cam] if cam else None
        elif cam_arg != "none":
            cams[name] = [float(v) for v in cam_arg.split(",")]
        else:
            cams[name] = None
        pk = peaks(hype)
        print(f"{name}: {n} s, {len(sents)} sentences, chat: "
              + (f"{cpath.name} (offset {coff:g} s)" if chat is not None else "none") + f", {len(pk)} hype peaks"
              + (f", facecam at {cams[name]}" if cams[name] else ", no facecam") + (f" ({'; '.join(anotes)})" if anotes else ""),
              flush=True)
        for p in pk:
            tz = cold_open(allw, p, reaction_end(hype, p), audio) if cold else None
            alts = []                                   # every window for this peak, best first
            for s0, e0, inside, before in windows(sents, p, n, lo, hi, hype, sil, tz["length"] if tz else 0.0, tighten):
                w = score_window(s0, e0, inside, before, hype, audio, chat, sents, tz, words)
                if w:
                    w["source"] = name
                    w["signals"] = signals_at({"audio": audio, "chat": chat, "words": words}, p)
                    if cold and not tz:
                        w["context_notes"] = w["context_notes"] + [
                            "nothing loud or said at the peak to open on: the payoff wouldn't land in the first 2 s"]
                        w["needs_context"] = True
                    alts.append(w)
            if alts:
                found.append(sorted(alts, key=lambda w: -w["score"]))
    # two or more signals agreeing (loud + chat, loud + hook words, ...) rank ahead of a single one
    min_sig = int(opt("--min-signals", 1))
    found = [alts for alts in found if len(alts[0].get("signals") or []) >= min_sig]
    found.sort(key=lambda alts: (len(alts[0].get("signals") or []) < 2, -alts[0]["score"]))
    keep_ctx = "--keep-context" in a
    floor = float(opt("--floor", 0.5)) * max((alts[0]["hype"] for alts in found), default=0)
    picked, dropped = [], []
    for alts in found:
        # this peak's best window that doesn't overlap a moment already kept (an earlier, shorter start often fits)
        m = next((w for w in alts if not any(w["source"] == p["source"] and w["start"] < p["end"] and
                                             p["start"] < w["end"] for p in picked)), None)
        if m is None or m["hype"] < floor:
            continue
        if m["needs_context"] and not keep_ctx:
            if not any(m["source"] == d["source"] and abs(m["peak_s"] - d["peak_s"]) < 5 for d in dropped):
                dropped.append(m)
            continue
        picked.append(m)
        if len(picked) >= top:
            break
    for k, m in enumerate(picked, 1):
        m["rank"], m["id"] = k, f"{k:02d}_{slug(m['opening'])}"
    analysis.mkdir(exist_ok=True)
    (analysis / "hype_moments.json").write_text(json.dumps({"min": lo, "max": hi, "moments": picked,
                                                            "dropped_needs_context": dropped}, indent=1,
                                                           ensure_ascii=False), encoding="utf-8")

    def row(m):
        sig = f"audio {m['audio']:.2f}" + (f" · chat {m['chat']:.2f}" if m["chat"] is not None else "") \
            + (f" · words {m['words']:.2f}" if m.get("words") is not None else "")
        if m.get("teaser"):
            sig += f" · opens on \"{m['teaser']['text'][:40]}\""
        return (f"| {m.get('rank', '-')} | {m['score']:.2f} | {m['source']} | {m['start']:.1f}-{m['end']:.1f} ({m['length']:g} s) "
                f"| {sig} · peak {m['peak_s']:g} s{' (late)' if m['payoff_late'] else ''} | {m['backstory']:.2f} "
                f"| {'+'.join(m.get('signals') or []) or '-'} "
                f"| {'needs backstory' if m['needs_context'] else 'gets it in 1 s'} "
                f"| \"{m['opening'][:70]}\" | {'; '.join(m['context_notes'] + m['notes'])} |")
    hdr = ["| # | score | source | window | hype | backstory | signals | stranger test | opens on | notes |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    md = [f"# Hype moments ({lo:g}-{hi:g} s)", "", *hdr, *map(row, picked), "",
          f"## Dropped: a stranger would need backstory, or no payoff to open on ({len(dropped)})", "", *hdr,
          *map(row, dropped)]
    (analysis / "hype_moments.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    spec_path = Path(opt("--spec")) if opt("--spec") else (
        root / "plan" / ("clips_spec_hype.json" if (root / "plan" / "clips_spec.json").exists() else "clips_spec.json"))
    if spec_path.exists():
        sys.exit(f"{spec_path} exists: name another one with --spec (it is never overwritten)")
    talkers = [m for m in picked if m["first_words"]]
    if talkers:
        one = len({m["source"] for m in talkers}) == 1
        src0 = talkers[0]["source"]
        cam0 = cams.get(src0)
        spec = {"source": src0, "layout": "stack" if cam0 else "speaker", "clips": [], "tighten": tighten}
        if cam0:
            spec["cam"] = cam0
        for m in talkers:
            c = {"id": m["id"], "hook": "", "hook_idea": m["opening"][:90],
                 "tags": {"finder": "hype_moments", "hype": m["hype"], "audio": m["audio"], "chat": m["chat"],
                          "words": m.get("words"), "signals": m.get("signals"), "backstory": m["backstory"],
                          "cold_open": bool(m.get("teaser"))},
                 # in seconds (speech_edit.py takes the words between them): the cold open, then the clip
                 "segments": ([[m["teaser"]["start"], m["teaser"]["end"]]] if m.get("teaser") else [])
                 + [[m["start"], m["end"]]]}
            if not one:
                c["source"] = m["source"]
                cm = cams.get(m["source"])
                c["layout"] = "stack" if cm else "speaker"
                if cm:
                    c["cam"] = cm
            spec["clips"].append(c)
        spec_path.parent.mkdir(parents=True, exist_ok=True)
        spec_path.write_text(json.dumps(spec, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\n{len(picked)} moments kept, {len(dropped)} dropped (backstory or no payoff to open on) -> {analysis / 'hype_moments.md'}")
    for m in picked:
        print(f"  #{m['rank']} {m['score']:.2f}  {m['source']} {m['start']:.1f}-{m['end']:.1f} ({m['length']:g} s)  "
              f"signals {'+'.join(m.get('signals') or []) or '-'}  backstory {m['backstory']:.2f}  "
              + (f"opens on \"{m['teaser']['text']}\"" if m.get("teaser") else f"\"{m['opening'][:60]}\""))
    for m in dropped:
        print(f"  dropped {m['source']} {m['start']:.1f}-{m['end']:.1f}: {'; '.join(m['context_notes'])[:150]}")
    if talkers:
        print(f"clips spec -> {spec_path}  (write the hooks, then speech_edit.py)")


if __name__ == "__main__":
    main()
