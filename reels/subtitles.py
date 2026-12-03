r"""Speech subtitles for talking clips: what the creator says, a few words at a time, timed to the voice.

usage: subtitles.py <campaign> [clip ids] [--model medium.en] [--list] [--deep] [--min-prob 0.5]

The default for every talking clip on all three pages (the user's call, 1 Dec 2026). For each clip in edit.json
(one unbroken stretch, see edit_viral.py) it transcribes exactly that stretch again, with the audio filtered to
the voice band and no voice-activity filter: a whole-VOD pass misses most of a streamer's words under the game
sound. Each line gets a number and a confidence, written to analysis\subtitles\<clip>.json and printed.

Not everything heard is the creator talking. Read the lines and mark the ones that must NOT be shown in
plan\subtitles.json, by line number:
  {"A1_sharks_dive": {"drop": {"2": "game dialogue", "5": "song lyrics"}, "fixes": {"Lucio": "Lucia"}}}
  - the game's own dialogue (characters talking in a cutscene or mission): not what the creator says
  - song lyrics (music playing, or the creator singing along): never put lyrics on screen
  - anything you can't tell: leave it out, fewer captions beat wrong ones
Then run it again: the kept lines' words go into the clip's beat in edit.json ("words"), so edit_viral.py shows
them in the caption strip 2-3 words at a time, each word lit as it's said. On top of the drops:
  - words under --min-prob confidence (default 0.5) are left out;
  - explicit and violent words never reach the screen (edit_viral.py drops them too);
  - the hook keeps the strip for its first seconds (hook_until), the captions follow.
--list only transcribes and prints (no edit.json change).
--deep listens again the way the user asked for L1 (1 Dec 2026): three models (small.en, medium.en, base), with and
without the voice filter, the whole stretch plus short windows around loud moments that have no subtitle yet;
prints the words most runs agree on (one pass per model is prompted to write down noises like "uh", "hmm",
"huh": every sound the creator makes goes on screen). Add the creator's own ones (short shouts like "WHAT?!" count; pure screams,
game dialogue and lyrics don't) as "add": [[t0, t1, "WHAT?!"], ...] in plan\subtitles.json.
Stretches where he only screams or reacts with no words get short reaction lines in the hook band above the facecam
(edit.json "reactions", 2-3 words, facts from the clip): the strip holds only his own words.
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

VOICE_BAND = "highpass=f=100,lowpass=f=7000,dynaudnorm=f=150:g=15"
# Whisper tidies away "uh", "hmm", "huh": a prompt written with them makes it write them down (one extra pass per
# model in --deep); every sound the creator makes is subtitled, only swear words, game dialogue and lyrics stay off
FILLER_PROMPT = "Umm, uh, huh? Hmm. Uh oh. Ahh! Oh. Whoa. Yo. Mm-hmm. Uh-huh."


def transcribe(src: Path, a: float, b: float, model) -> list[dict]:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", str(src), "-vn",
                          "-ac", "1", "-ar", "16000", "-af", VOICE_BAND, "-f", "s16le", "-"], capture_output=True).stdout
    audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
    segs, _ = model.transcribe(audio, word_timestamps=True, vad_filter=False, beam_size=5,
                               condition_on_previous_text=False)
    out = []
    for s in segs:
        words = [[round(w.start + a, 2), round(w.end + a, 2), w.word.strip(), round(w.probability, 2)]
                 for w in (s.words or []) if w.word.strip()]
        if words:
            out.append({"n": len(out) + 1, "start": round(s.start + a, 2), "end": round(s.end + a, 2),
                        "text": s.text.strip(), "words": words})
    return out


def loud_spots(src: Path, s0: float, e0: float, words: list) -> list[tuple[float, float]]:
    """Loud moments (a shout, a scream, a laugh) with no subtitle word near them: windows to listen to again."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{s0:.3f}", "-t", f"{e0 - s0:.3f}", "-i", str(src), "-vn", "-ac",
                          "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
    st = 4000
    db = np.array([20 * np.log10(np.sqrt(np.mean(x[i:i + st] ** 2)) + 1e-9) for i in range(0, max(0, len(x) - st), st)])
    if not len(db):
        return []
    loud = db > max(np.median(db) + 8, -22)
    out = []
    for k in np.flatnonzero(loud):
        t = s0 + k * 0.25
        if any(abs(w[0] - t) < 1.0 for w in words):
            continue
        a, b = max(s0, t - 2.0), min(e0, t + 2.5)
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return out


def deep_listen(src: Path, s0: float, e0: float, kept: list, names=("small.en", "medium.en", "base")) -> list[dict]:
    """Re-listen the way the user asked for L1: several models, with and without the voice filter, the whole
    stretch and short windows around loud moments. Returns words most runs agree on that the subtitles don't
    have yet: [{"start", "end", "word", "runs", "of"}]."""
    from faster_whisper import WhisperModel
    spots = loud_spots(src, s0, e0, kept)
    runs = []
    for name in names:
        m = WhisperModel(name, device="cpu", compute_type="int8")
        for a, b in [(s0, e0)] + spots:
            for filt, prompt in ((False, None), (True, None), (True, FILLER_PROMPT)):
                raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", str(src), "-vn",
                                      "-ac", "1", "-ar", "16000", *(["-af", VOICE_BAND] if filt else []), "-f", "s16le",
                                      "-"], capture_output=True).stdout
                audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
                segs, _ = m.transcribe(audio, word_timestamps=True, vad_filter=False, beam_size=5,
                                       condition_on_previous_text=False, no_speech_threshold=0.9,
                                       initial_prompt=prompt)
                runs.append([(w.start + a, w.end + a, w.word.strip()) for sg in segs for w in (sg.words or [])
                             if w.word.strip()])
    norm = lambda w: re.sub(r"[^a-z0-9%]", "", w.lower().replace("percent", "%"))  # noqa: E731
    found = []
    for r, ws in enumerate(runs):
        for t0, t1, w in ws:
            n = norm(w)
            if not n or any(abs(k[0] - t0) < 0.5 for k in kept):
                continue
            c = next((c for c in found if c["n"] == n and abs(c["start"] - t0) < 1.2), None)
            if c is None:
                found.append({"n": n, "start": t0, "end": t1, "word": w, "runs": {r}})
            else:
                c["runs"].add(r)
    need = max(3, int(0.35 * len(runs)))
    out = [{"start": round(c["start"], 2), "end": round(c["end"], 2), "word": c["word"], "runs": len(c["runs"]),
            "of": len(runs)} for c in found if len(c["runs"]) >= need]
    return sorted(out, key=lambda c: c["start"])


def main() -> None:
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    root = campaign.resolve(a[0])

    def opt(k, d=None):
        return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d
    skip = {opt("--model"), opt("--min-prob")}
    want = [x for x in a[1:] if not x.startswith("--") and x not in skip]
    min_p = float(opt("--min-prob", 0.5))
    listing = "--list" in a
    ep = root / "edit.json"
    clips = json.loads(ep.read_text(encoding="utf-8"))
    plan = json.loads((root / "plan" / "subtitles.json").read_text(encoding="utf-8")) \
        if (root / "plan" / "subtitles.json").exists() else {}
    outd = root / "analysis" / "subtitles"
    outd.mkdir(parents=True, exist_ok=True)
    model = None
    for c in clips:
        if want and c["id"] not in want:
            continue
        bs = c["beats"]
        src, s0, e0 = bs[0]["src"], float(bs[0]["start"]), float(bs[-1]["end"])
        cache = outd / f"{c['id']}.json"
        lines = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else None
        if not lines or lines and (lines[0].get("_span") != [s0, e0]):
            if model is None:
                from faster_whisper import WhisperModel
                model = WhisperModel(opt("--model", "medium.en"), device="cpu", compute_type="int8")
            lines = transcribe(root / "source" / f"{src}.mp4", s0, e0, model)
            if lines:
                lines[0]["_span"] = [s0, e0]
            cache.write_text(json.dumps(lines, indent=1, ensure_ascii=False), encoding="utf-8")
        drop = {int(k): v for k, v in (plan.get(c["id"], {}).get("drop") or {}).items()}
        print(f"== {c['id']} ({src} {s0:g}-{e0:g} s)")
        for ln in lines:
            low = min((w[3] for w in ln["words"]), default=0)
            print(f"  {ln['n']:>2} [{ln['start']:7.2f}-{ln['end']:7.2f}] p>={low:.2f}"
                  + (f"  DROP ({drop[ln['n']]})" if ln["n"] in drop else "") + f"  {ln['text']}")
        if "--deep" in a:
            kept = [w for ln in lines for w in ln["words"]]
            extra = deep_listen(root / "source" / f"{src}.mp4", s0, e0, kept)
            (outd / f"{c['id']}_deep.json").write_text(json.dumps(extra, indent=1, ensure_ascii=False), encoding="utf-8")
            print("   heard again (words most runs agree on, not in the lines above):")
            for x in extra:
                print(f"     {x['start']:7.2f}-{x['end']:7.2f}  {x['word']}  ({x['runs']}/{x['of']} runs)")
            print("   add his own words to plan\\subtitles.json \"add\": [[t0, t1, \"WHAT?!\"], ...] (not game "
                  "dialogue, not lyrics)")
        if listing:
            continue
        if c["id"] not in plan:
            print("   not in plan\\subtitles.json yet: mark the lines to drop (even {} for none), then run again")
            continue
        fixes = plan.get(c["id"], {}).get("fixes") or {}          # names Whisper mishears: {"Lucio": "Lucia"}

        def fix(word):
            core = re.sub(r"[^\w']", "", word)
            return word.replace(core, fixes[core]) if core in fixes else word
        mp = float(plan.get(c["id"], {}).get("min_prob", min_p))   # lower it where --deep confirmed the quiet words
        words = [[w[0], w[1], fix(w[2])] for ln in lines if ln["n"] not in drop for w in ln["words"]
                 if w[3] >= mp and s0 <= w[0] < e0]
        words = [w for w in words if w[2].strip()]                 # a fix to "" takes a misheard word out
        # words heard again with --deep (several models agreeing) that the first pass missed: shouts like "WHAT?!"
        words = sorted(words + [list(x) for x in plan.get(c["id"], {}).get("add") or []])
        # one take: one beat holds the whole stretch and its words (edit_viral.py renders it in one go)
        first = {k: v for k, v in bs[0].items() if k not in ("words", "text")}
        first["start"], first["end"], first["words"] = s0, e0, words
        c["beats"] = [first]
        c["subtitles"] = {"model": opt("--model", "medium.en"), "min_prob": min_p,
                          "dropped": {str(k): v for k, v in drop.items()}}
        print(f"   {len(words)} words on screen ({sum(len(l['words']) for l in lines)} heard)")
    if not listing:
        ep.write_text(json.dumps(clips, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
