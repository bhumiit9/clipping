r"""The whole-video pass behind the find-highlights skill: every second of a long video is heard, read and looked at,
and at least 25 candidate moments spread over the full runtime come out for the agent to score.

Why this exists (3 Dec 2026): Nogla's 2 h 42 min stream gave one clip. Nothing had failed a threshold: the old route
only measured loudness over the whole stream (audio_peaks.py, one peak per 3 minutes), read no words and looked at no
picture outside one 128 s window, and stopped at the first good moment. This script never stops early.

usage: highlights.py scan  <campaign> <video file> [--name vod] [--model base.en] [--threads 4]
       highlights.py pick  <campaign> [--name vod] [--range 898-8744] [--n 30] [--gap 40] [--min 15] [--max 45]
       highlights.py table <campaign> [--name vod[,vod2]] [--top 10]

scan   writes <campaign>\analysis\<name>\: transcript.json (the WHOLE video, word times; a fast model is enough to
       find moments), events.json (laughter, screams, cheers, gasps: sound_events.py's model) and motion.json (how
       much the picture changes each second: sudden action, a cut to a result screen). Each part is skipped when its
       file is already there. A small copy of the video (360p) is enough.
pick   builds four per-second curves: sound (jumps in loudness, loudness over the stream's own level, heard
       reactions), words (hook phrases, shouts, laughter, stretched words, the campaign's names), reactions alone,
       and picture. Candidates are the peaks of the combined curve PLUS the best peaks of each single curve (a quiet
       funny line and a silent fail both get in) PLUS the best remaining peak of every slice of the runtime, so the
       shortlist covers the video from start to finish. Each candidate gets a first window (--min to --max seconds,
       cut on sentences, starting before the setup and ending after the reaction), its transcript, the signals
       that fired, and a timestamped contact sheet. Writes plan\highlights_<name>.json and
       analysis\<name>\highlights\NN.jpg + NN.txt.
       The agent then reads and looks at every candidate, corrects "start" / "end" against the footage, and fills in
       "scores": {"hook", "alone", "peak", "payoff", "share"} (1-10 each), "what", "why", "hook_line", and
       "same_as": <id> for a second take of the same joke or play, or "drop": "<reason>".
table  ranks the scored candidates (mean of the five scores), leaves out drops, overlaps and repeats, and writes
       analysis\highlights.md: rank, start-end, length, what happens, why it holds, score, hook line.
       Nothing is cut here: the list goes to the user first.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import campaign  # noqa: E402

CRITERIA = ("hook", "alone", "peak", "payoff", "share")
CHUNK = 600                                    # seconds of audio handed to the speech model at a time


def opt(a: list[str], name: str, default):
    return type(default)(a[a.index(name) + 1]) if name in a else default


def clock(t: float) -> str:
    t = int(round(t))
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}"


def duration(src: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                                capture_output=True, text=True).stdout.strip() or 0)


# ---------------- scan

def transcribe(src: Path, dst: Path, model: str, threads: int) -> None:
    from faster_whisper import WhisperModel
    m = WhisperModel(model, compute_type="int8", cpu_threads=threads)
    dur, segs, t0 = duration(src), [], 0.0
    while t0 < dur:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t0}", "-t", f"{CHUNK}", "-i", str(src), "-vn", "-ac", "1",
                              "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout
        x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
        if len(x) > 8000:
            out, _ = m.transcribe(x, word_timestamps=True, vad_filter=True, beam_size=1)
            for s in out:
                ws = [[round(t0 + w.start, 2), round(t0 + w.end, 2), w.word.strip()] for w in (s.words or [])]
                if ws:
                    segs.append({"start": ws[0][0], "end": ws[-1][1], "text": s.text.strip(), "words": ws})
        t0 += CHUNK
        print(f"  words: {clock(min(t0, dur))} of {clock(dur)}", flush=True)
    dst.write_text(json.dumps(segs), encoding="utf-8")


def motion(src: Path, dst: Path) -> None:
    """Mean change between frames, twice a second, on a 64x36 grey copy: one number per second."""
    w, h = 64, 36
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(src), "-an", "-vf", f"fps=2,scale={w}:{h},format=gray", "-f",
                          "rawvideo", "-"], stdout=subprocess.PIPE)
    prev, vals = None, []
    while True:
        b = p.stdout.read(w * h)
        if len(b) < w * h:
            break
        f = np.frombuffer(b, np.uint8).astype(np.int16)
        vals.append(0.0 if prev is None else float(np.abs(f - prev).mean()))
        prev = f
    p.wait()
    per = [round(max(vals[i:i + 2]), 2) for i in range(0, len(vals), 2)]
    dst.write_text(json.dumps(per), encoding="utf-8")


def scan(root: Path, src: Path, name: str, model: str, threads: int) -> None:
    out = root / "analysis" / name
    out.mkdir(parents=True, exist_ok=True)
    (out / "source.txt").write_text(str(src), encoding="utf-8")
    if not (out / "motion.json").exists():
        motion(src, out / "motion.json")
        print(f"{name}: picture read", flush=True)
    if not (out / "events.json").exists():
        import sound_events
        n = sound_events.run(src, out / "events.json")
        print(f"{name}: {n} seconds heard for laughter, screams, cheers, gasps", flush=True)
    if not (out / "transcript.json").exists():
        transcribe(src, out / "transcript.json", model, threads)
    segs = json.loads((out / "transcript.json").read_text(encoding="utf-8"))
    print(f"{name}: scanned {clock(duration(src))}, {sum(len(s['words']) for s in segs)} words in {len(segs)} lines")


# ---------------- pick

def over_usual(x: np.ndarray, half: int = 150) -> np.ndarray:
    """Each second against the median of the 5 minutes around it, 0..1 (4x the usual spread = 1)."""
    out = np.zeros(len(x))
    for i in range(len(x)):
        ref = x[max(0, i - half):i + half]
        med = float(np.median(ref))
        mad = float(np.median(np.abs(ref - med))) + 1e-6
        out[i] = min(1.0, max(0.0, (x[i] - med) / (8 * mad)))
    return out


def curves(root: Path, name: str, src: Path, n: int) -> dict[str, np.ndarray]:
    import hype_moments as hm
    out = root / "analysis" / name
    rules = json.loads((root / "rules.json").read_text(encoding="utf-8")) if (root / "rules.json").exists() else {}
    hm.NAMES[:] = [str(x).lower() for x in rules.get("hook_names", [])]
    segs = json.loads((out / "transcript.json").read_text(encoding="utf-8"))
    words = [(w[0], w[1], w[2]) for s in segs for w in s["words"]]
    sound, _ = hm.audio_curve(src, n, out / "no_events.json")            # loudness only: reactions are their own curve
    react = np.zeros(n)
    for r in json.loads((out / "events.json").read_text(encoding="utf-8")).get("rows", []):
        s = int(r["t"])
        if 0 <= s < n:
            react[s] = max(react[s], r.get("laughter", 0), r.get("scream", 0), r.get("cheer", 0), 0.7 * r.get("gasp", 0))
    mo = np.array(json.loads((out / "motion.json").read_text(encoding="utf-8")), dtype=float)
    mo = np.pad(mo, (0, max(0, n - len(mo))))[:n]
    return {"sound": sound, "words": hm.words_curve(words, n), "reaction": np.clip(react * 1.4, 0, 1), "picture": over_usual(mo)}


def top_peaks(c: np.ndarray, gap: int, floor: float, lo: int, hi: int) -> list[int]:
    sm = np.convolve(c, np.ones(5) / 5, mode="same")
    sm[:lo] = 0
    sm[hi:] = 0
    out = []
    for i in np.argsort(-sm):
        if sm[i] < floor:
            break
        if all(abs(int(i) - j) >= gap for j in out):
            out.append(int(i))
    return out


def window(segs: list[dict], hype: np.ndarray, peak: int, lo: float, hi: float, r0: float, r1: float) -> tuple[float, float]:
    """A first window around a peak: from a sentence that starts 8-25 s before it (the setup) to the end of the
    sentence in which the reaction has died down. The agent corrects it against the footage."""
    end = peak
    top = max(float(hype[max(0, peak - 2):peak + 3].max()), 1e-6)
    while end + 1 < len(hype) and end - peak < 14 and hype[end + 1:end + 4].max(initial=0) >= 0.45 * top:
        end += 1
    ends = [s["end"] for s in segs if end <= s["end"] <= end + 5]
    e = min(r1, (ends[0] if ends else end + 2) + 0.6)
    starts = [s["start"] for s in segs if peak - 25 <= s["start"] <= peak - 8]
    s = max(r0, (starts[0] if starts else peak - 15) - 0.4)
    if e - s > hi:
        later = [x for x in starts if e - x <= hi]
        s = max(r0, (later[0] - 0.4) if later else e - hi)
    if e - s < lo:
        s = max(r0, e - lo)
    return round(s, 1), round(e, 1)


def pick(root: Path, name: str, rng: tuple[float, float] | None, want: int, gap: int, lo: float, hi: float) -> None:
    out = root / "analysis" / name
    src = Path((out / "source.txt").read_text(encoding="utf-8").strip())
    n = int(duration(src))
    r0, r1 = (int(rng[0]), min(n, int(rng[1]))) if rng else (0, n)
    cv = curves(root, name, src, n)
    hype = 0.40 * cv["sound"] + 0.25 * cv["reaction"] + 0.20 * cv["words"] + 0.15 * cv["picture"]
    found: dict[int, str] = {}

    slices = 12                                                # every part of the runtime gets looked at
    step = (r1 - r0) / slices
    cap = max(3, want // slices + 2)                           # no part of the video takes the whole shortlist

    def part(p):
        return min(slices - 1, int((p - r0) / step))

    def add(peaks, why, limit):
        k = 0
        for p in peaks:
            if k >= limit:
                break
            if all(abs(p - q) >= gap for q in found) and sum(part(q) == part(p) for q in found) < cap:
                found[p] = why
                k += 1

    add(top_peaks(hype, gap, 0.12, r0, r1), "all signals together", want // 2)
    for key, label in (("reaction", "laughter / scream / cheer"), ("words", "what is said"), ("sound", "loudness"),
                       ("picture", "the picture changes fast")):
        add(top_peaks(cv[key], gap, 0.35, r0, r1), label, max(3, want // 8))
    for k in range(slices):
        a, b = int(r0 + k * step), int(r0 + (k + 1) * step)
        have = sum(a <= p < b for p in found)
        if have < 2:
            add(top_peaks(hype, gap, 0.05, a, b), "best of this part of the video", 2 - have)
    add(top_peaks(hype, gap, 0.08, r0, r1), "all signals together", max(0, want - len(found)))

    segs = json.loads((out / "transcript.json").read_text(encoding="utf-8"))
    hl = out / "highlights"
    hl.mkdir(exist_ok=True)
    for old in hl.glob("*"):
        old.unlink()
    rows = []
    for i, p in enumerate(sorted(found), 1):
        s, e = window(segs, hype, p, lo, hi, r0, r1)
        fired = {k: round(float(c[max(0, p - 3):p + 4].max()), 2) for k, c in cv.items()}
        lines = [f"{x['start']:8.1f} {clock(x['start'])}  {x['text']}" for x in segs if s - 20 <= x["start"] <= e + 12]
        (hl / f"{i:02d}.txt").write_text(f"candidate {i:02d}  peak {p} s ({clock(p)})  window {s}-{e}  found by: {found[p]}\n"
                                         f"signals {fired}\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
        a, b = max(0.0, s - 6), e + 6
        dt = f"drawtext=text='%{{eif\\:t+{a:.0f}\\:d}}':fontsize=15:fontcolor=yellow:box=1:boxcolor=black@0.7:x=2:y=2"
        cols = 10
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a}", "-t", f"{b - a}", "-i", str(src), "-vf",
                        f"fps=1,scale=256:-2,{dt},tile={cols}x{int((b - a) // cols) + 1}", "-frames:v", "1", "-q:v", "4",
                        str(hl / f"{i:02d}.jpg")], check=False)
        rows.append({"id": f"{name}_{i:02d}", "peak": p, "start": s, "end": e, "found_by": found[p], "signals": fired,
                     "text": " ".join(x["text"] for x in segs if s <= x["start"] <= e)[:600],
                     "scores": {}, "what": "", "why": "", "hook_line": ""})
    (root / "plan").mkdir(exist_ok=True)
    (root / "plan" / f"highlights_{name}.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    spread = [sum(r0 + k * step <= r["peak"] < r0 + (k + 1) * step for r in rows) for k in range(slices)]
    print(f"{name}: {len(rows)} candidates over {clock(r0)}-{clock(r1)} (per twelfth of the runtime: {spread})")
    for r in rows:
        print(f"  {r['id']}  {clock(r['start'])}-{clock(r['end'])}  {r['end'] - r['start']:4.1f}s  {r['found_by']:32} {r['text'][:80]}")


# ---------------- table

def ranked(rows: list[dict], top: int) -> list[dict]:
    """Scored candidates, best first; no drops, no overlaps, no second take of the same joke or play."""
    ok = [r for r in rows if not r.get("drop") and all(k in (r.get("scores") or {}) for k in CRITERIA)]
    for r in ok:
        r["score"] = round(sum(float(r["scores"][k]) for k in CRITERIA) / len(CRITERIA), 1)
    ok.sort(key=lambda r: -r["score"])
    kept: list[dict] = []
    for r in ok:
        src = r["id"].rsplit("_", 1)[0]
        clash = any((k["id"].rsplit("_", 1)[0] == src and r["start"] < k["end"] and k["start"] < r["end"])
                    or r.get("same_as") in (k["id"], k.get("same_as") or "-") or k.get("same_as") == r["id"] for k in kept)
        if not clash:
            kept.append(r)
    return kept[:top]


def table(root: Path, names: list[str], top: int) -> None:
    rows = []
    for nm in names:
        rows += json.loads((root / "plan" / f"highlights_{nm}.json").read_text(encoding="utf-8"))
    best = ranked(rows, top)
    scored = sum(1 for r in rows if r.get("scores"))
    md = [f"# Highlights: {', '.join(names)}", "",
          f"{len(rows)} candidates shortlisted over the whole runtime, {scored} scored, {len(best)} kept "
          f"(mean of hook, stands alone, peak, payoff, share value; 1-10).", "",
          "| # | Source | Start-end | Length | What happens | Why it holds | Score | Hook line |", "|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(best, 1):
        md.append(f"| {i} | {r['id']} | {clock(r['start'])}-{clock(r['end'])} | {r['end'] - r['start']:.0f} s | {r['what']} | "
                  f"{r['why']} | {r['score']} | {r['hook_line']} |")
    (root / "analysis" / "highlights.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (root / "plan" / "highlights.json").write_text(json.dumps(best, indent=1, ensure_ascii=False), encoding="utf-8")
    print("\n".join(md))


def main() -> None:
    a = sys.argv[1:]
    if len(a) < 2 or a[0] not in ("scan", "pick", "table"):
        sys.exit(__doc__)
    root = campaign.resolve(a[1])
    name = opt(a, "--name", "vod")
    if a[0] == "scan":
        if len(a) < 3:
            sys.exit(__doc__)
        scan(root, Path(a[2]).resolve(), name, opt(a, "--model", "base.en"), opt(a, "--threads", 4))
    elif a[0] == "pick":
        rng = tuple(float(v) for v in a[a.index("--range") + 1].split("-")) if "--range" in a else None
        pick(root, name, rng, opt(a, "--n", 30), opt(a, "--gap", 40), opt(a, "--min", 15.0), opt(a, "--max", 45.0))
    else:
        table(root, name.split(","), opt(a, "--top", 10))


if __name__ == "__main__":
    main()
