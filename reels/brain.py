r"""The clipper's thinking, done through the Anthropic API (the user's call, 6 Dec 2026: "shift all the thinking
(choosing moments, planning edits, checking frames) to api"). Claude Code's job becomes running these steps and
passing their results on; the judgement itself is made here, by the model, with the same rules (CLAUDE.md, the
campaign's rules.json and brief, the channel's playbook) the in-session agent works under. Key, model, cost log
and the dry run: see claude_api.py.

usage: brain.py highlights <campaign> --name vod[,vod2] [--top 10] [--batch 6] [--redo] [--no-verify]
       brain.py judge      <campaign> [--min 60] [--batch 6] [--redo]
       brain.py subtitles  <campaign> [clip ids]
       brain.py text       <campaign> [clip ids] [--apply]
       brain.py frames     <campaign> [clip ids]
       brain.py plan       <campaign> --approved id1,id2 [--from plan\highlights.json]

highlights  the find-highlights skill's judging step. Needs highlights.py scan + pick first (the whole video
            heard, read and looked at; 25+ candidates over the full runtime). The model reads each candidate's
            lines and looks at its timestamped contact sheet, scores hook / stands alone / peak / payoff / share
            value 1-10, writes what happens, why it holds and a hook line, corrects start and end, drops what
            breaks a rule; a second pass over all candidates marks second takes of the same joke or play. Then
            highlights.py table ranks them, and the top ones are checked against the footage: frames and words
            around each start and end, corrected where the cut is off. Writes plan\highlights.json and
            analysis\highlights.md. Nothing is cut: the list goes to the user first.
judge       fills analysis\judge.json (find_moments.py's shortlist, nine-part score) and runs judge.py apply.
subtitles   reads each clip's lines (analysis\subtitles\<id>.json) and marks in plan\subtitles.json what must not
            be shown (game dialogue, song lyrics, lines that aren't the creator's) and misheard names. Entries
            already there are kept; run subtitles.py <campaign> <ids> afterwards to put the words in edit.json.
text        hook, headline lines, Instagram caption and YouTube title and description for each clip, from the
            brief's facts and the clip's own words only. Writes plan\text_api.json; --apply puts the hook and
            headline lines into edit.json (never on a clip marked "posted").
frames      looks at frame_check.py's sheets (run here if missing) plus a first-3-seconds sheet of each finished
            clip: face and action visible at every point, no text on the face or the game, one shot, nothing
            violent or explicit, a frozen camera, and the scroll test (would a stranger keep watching?). Writes
            analysis\frame_check\<id>_api.json and api_verdicts.md; exits 1 when any clip fails.
plan        drafts edit.json entries for moments the user approved (ids from plan\highlights.json): layout, hook,
            headline lines, where the captions sit, the stretch. Writes plan\edit_draft_api.json for the agent to
            check and place; edit.json itself is not changed.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import campaign  # noqa: E402
import claude_api as api  # noqa: E402


def load(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:  # noqa: BLE001
        return default


def save(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


def opt(a: list[str], name: str, default):
    return type(default)(a[a.index(name) + 1]) if name in a else default


def clock(t: float) -> str:
    t = int(round(t))
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}"


def chunks(xs: list, n: int):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def obj(props: dict, req: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props, "required": req or list(props), "additionalProperties": False}


def arr(item: dict) -> dict:
    return {"type": "array", "items": item}


S, N, I, B = {"type": "string"}, {"type": "number"}, {"type": "integer"}, {"type": "boolean"}
VALUE_FLAGS = {"--min", "--batch", "--top", "--name", "--approved", "--from"}


def sheet(video: Path, times: list[float], out: Path, width: int = 320, cols: int = 6) -> Path | None:
    """Frames of `video` at `times`, each stamped with its time, tiled into one picture."""
    from PIL import Image, ImageDraw, ImageFont
    tiles = []
    for t in times:
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0.0, t):.2f}", "-i", str(video), "-frames:v", "1",
                            "-vf", f"scale={width}:-2", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
        if not r.stdout:
            continue
        im = Image.open(__import__("io").BytesIO(r.stdout)).convert("RGB")
        d = ImageDraw.Draw(im)
        font = ImageFont.load_default(size=max(14, width // 16))
        d.rectangle([0, 0, width // 2.6, width // 11], fill=(0, 0, 0))
        d.text((4, 2), f"{t:.1f}s", fill=(255, 230, 0), font=font)
        tiles.append(im)
    if not tiles:
        return None
    w, h = tiles[0].size
    rows = (len(tiles) + cols - 1) // cols
    canvas = Image.new("RGB", (w * min(cols, len(tiles)), h * rows))
    for i, im in enumerate(tiles):
        canvas.paste(im, ((i % cols) * w, (i // cols) * h))
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out, "JPEG", quality=82)
    return out


def context(root: Path) -> str:
    return "Campaign folder: " + root.name + "\n\n" + api.campaign_context(root)


# ---------------- highlights

HL_SYSTEM = """You pick highlight moments for short vertical clips (Instagram Reels, YouTube Shorts, TikTok), the
judging step of the user's find-highlights skill. For each candidate you get its transcript lines with source
times and a contact sheet: one frame per second, each stamped with its source time in seconds.

Score each 1-10 (5 = ordinary for this footage; 8+ needs something you can point at in the lines or frames):
  hook    do the first 2 seconds stop the scroll? something is already happening
  alone   does it make sense with zero context?
  peak    a clear funny, shocking, hype, clutch or controversial moment
  payoff  ends on the punchline or reaction, doesn't trail off
  share   would someone send it to a friend or comment?
Correct start and end against the lines and frames: start a few seconds before the setup, end right after the
payoff or reaction, on a sentence end; the campaign's length rules win (default 15-45 s); one unbroken stretch.
Write "what" (what happens, with the key line quoted), "why" (why it holds viewers) and "hook_line" (the on-screen
headline: the creator's name, what happened, a number or a stake when the footage has one; capitals; only facts
from the clip or the brief; no swear, violent or explicit words). Set "drop" to a short reason, else "", when the
moment breaks a standing rule (violence, needs backstory, the stream's dead time, a frozen or missing camera,
logos the campaign bans, nothing happens). Score what is there, never what the brief hopes for; never raise a
score to get a moment over a line. Use the candidate ids exactly as given."""

HL_SCHEMA = obj({"candidates": arr(obj({
    "id": S, "start": N, "end": N, "what": S, "why": S, "hook_line": S,
    "scores": obj({"hook": I, "alone": I, "peak": I, "payoff": I, "share": I}), "drop": S}))})

SAME_SCHEMA = obj({"repeats": arr(obj({"id": S, "same_as": S, "reason": S}))})

EDGE_SCHEMA = obj({"checks": arr(obj({"id": S, "start_ok": B, "end_ok": B, "start": N, "end": N, "note": S}))})


def cmd_highlights(root: Path, a: list[str]) -> None:
    import highlights as hl
    names = opt(a, "--name", "vod").split(",")
    batch, top, redo = opt(a, "--batch", 6), opt(a, "--top", 10), "--redo" in a
    ctx = context(root)
    for name in names:
        pj = root / "plan" / f"highlights_{name}.json"
        rows = load(pj, None)
        if rows is None:
            sys.exit(f"no {pj}: run highlights.py scan and pick for '{name}' first")
        if len(rows) < 25:
            print(f"note: {name} has {len(rows)} candidates; the skill asks for at least 25 (highlights.py pick --n 30)")
        bak = pj.with_suffix(".before_api.json")
        if not bak.exists():
            shutil.copy(pj, bak)
        todo = [r for r in rows if redo or not r.get("scores")]
        print(f"== {name}: {len(rows)} candidates, {len(todo)} to judge", flush=True)
        hdir = root / "analysis" / name / "highlights"
        for k, part in enumerate(chunks(todo, batch), 1):
            content = [api.text(ctx + "\n\nCandidates follow.")]
            for r in part:
                nn = r["id"].rsplit("_", 1)[1]
                txt = (hdir / f"{nn}.txt").read_text(encoding="utf-8") if (hdir / f"{nn}.txt").exists() else r.get("text", "")
                content.append(api.text(f"### {r['id']}  first window {r['start']}-{r['end']} s\n{txt}"))
                if (hdir / f"{nn}.jpg").exists():
                    content.append(api.image(hdir / f"{nn}.jpg"))
            ans = api.ask_json(f"highlights_{name}_{k}", HL_SYSTEM, content, HL_SCHEMA, root=root, effort="high")
            if ans is None:
                continue
            by = {c["id"]: c for c in ans["candidates"]}
            for r in part:
                c = by.get(r["id"])
                if not c:
                    continue
                r.update(start=round(c["start"], 2), end=round(c["end"], 2), what=c["what"], why=c["why"],
                         hook_line=c["hook_line"], scores={k2: max(1, min(10, v)) for k2, v in c["scores"].items()},
                         scored_by=f"api {api.model()}")
                if c["drop"]:
                    r["drop"] = c["drop"]
                else:
                    r.pop("drop", None)
            save(pj, rows)
    # second takes of the same joke or play, across every batch and source
    rows_all = [r for nm in names for r in load(root / "plan" / f"highlights_{nm}.json", [])]
    scored = [r for r in rows_all if r.get("scores") and not r.get("drop")]
    if len(scored) > 1:
        listing = "\n".join(f"{r['id']} {r['start']}-{r['end']} s: {r['what']}" for r in scored)
        ans = api.ask_json("highlights_repeats", "Mark candidates that are a second take of the same joke, story or "
                           "play as another candidate (same_as = the id of the better one). List only real repeats; "
                           "an empty list is fine.", [api.text(listing)], SAME_SCHEMA, root=root, effort="medium")
        if ans:
            same = {x["id"]: x["same_as"] for x in ans["repeats"]}
            for nm in names:
                pj = root / "plan" / f"highlights_{nm}.json"
                rows = load(pj, [])
                for r in rows:
                    if r["id"] in same:
                        r["same_as"] = same[r["id"]]
                save(pj, rows)
    if api.dry():
        return
    hl.table(root, names, top)
    if "--no-verify" not in a:
        verify_edges(root, names, top)
        hl.table(root, names, top)
    print(f"\nList for the user: {root / 'analysis' / 'highlights.md'}. Nothing is cut until he approves it.")


def source_video(root: Path, name: str) -> Path | None:
    s = root / "analysis" / name / "source.txt"
    p = Path(s.read_text(encoding="utf-8").strip()) if s.exists() else None
    return p if p and p.exists() else None


def verify_edges(root: Path, names: list[str], top: int) -> None:
    """Frames and words around each top moment's start and end, checked by the model; corrections written back."""
    best = load(root / "plan" / "highlights.json", [])[:top]
    by_name = {nm: load(root / "plan" / f"highlights_{nm}.json", []) for nm in names}
    content, ids = [api.text("For each moment: is the start a few seconds before the setup (not mid-sentence, no "
                             "dead air), and does the end come right after the payoff or reaction, in a pause, "
                             "not mid-word? Give corrected times when not; keep the length rules.")], []
    for r in best:
        name = r["id"].rsplit("_", 1)[0]
        video = source_video(root, name)
        segs = load(root / "analysis" / name / "transcript.json", [])
        words = [w for s in segs for w in s.get("words", [])]
        near = lambda t: " ".join(f"{w[2]}({w[0]:.1f})" for w in words if t - 6 <= w[0] <= t + 6)  # noqa: E731
        content.append(api.text(f"### {r['id']} {r['start']}-{r['end']} s: {r['what']}\nwords near start: "
                                f"{near(r['start'])}\nwords near end: {near(r['end'])}"))
        if video:
            ts = [r["start"] + d for d in (-2, -1, 0, 1, 2, 3)] + [r["end"] + d for d in (-3, -2, -1, 0, 1, 2)]
            p = sheet(video, ts, root / "analysis" / "edge_checks" / f"{r['id']}.jpg", width=256)
            if p:
                content.append(api.image(p))
        ids.append(r["id"])
    if not ids:
        return
    ans = api.ask_json("highlights_edges", HL_SYSTEM, content, EDGE_SCHEMA, root=root, effort="high")
    if not ans:
        return
    for c in ans["checks"]:
        name = c["id"].rsplit("_", 1)[0]
        for r in by_name.get(name, []):
            if r["id"] == c["id"]:
                if not (c["start_ok"] and c["end_ok"]):
                    r["start"], r["end"] = round(c["start"], 2), round(c["end"], 2)
                r["checked"] = c["note"] or "start and end checked against frames and words"
    for nm, rows in by_name.items():
        save(root / "plan" / f"highlights_{nm}.json", rows)


# ---------------- judge (find_moments.py's shortlist)

JUDGE_SYSTEM = """You give the nine-part content score to shortlisted moments for short vertical clips. Each moment
comes with its opening and closing lines, what the signals found, and a strip of frames. Score each part 0-10
(5 = ordinary for this kind of footage, 8+ needs a reason you can point at): hook, emotion, surprise, humor (5,
not 0, for footage that isn't trying to be funny: trailers, cinematics), clarity (a stranger gets it with no
context and the sound off), payoff, talkability, shareability, rewatch. Write the one-line reason ("why") before
the numbers, a hook text (max 8 words, true to what is shown, no rage bait) and any risk under the campaign rules
or the platforms' recommendation rules (violence, misleading claims), else "". Score what is in the footage; never
raise a score to get a moment over the minimum. Use the keys exactly as given."""

DIMS = ("hook", "emotion", "surprise", "humor", "clarity", "payoff", "talkability", "shareability", "rewatch")
JUDGE_SCHEMA = obj({"moments": arr(obj({"key": S, "why": S, "scores": obj({d: I for d in DIMS}),
                                        "hook_text": S, "risk": S}))})


def cmd_judge(root: Path, a: list[str]) -> None:
    import judge
    an = root / "analysis"
    if not (an / "judge.json").exists() or "--redo" in a:
        judge.cmd_sheet(root)
    moments = load(an / "moments.json", [])
    filled = {j["key"]: j for j in load(an / "judge.json", [])}
    todo = [(i, m) for i, m in enumerate(moments, 1)
            if "--redo" in a or any(v is None for v in (filled.get(judge.key(m)) or {}).get("scores", {None: None}).values())]
    ctx = context(root)
    for k, part in enumerate(chunks(todo, opt(a, "--batch", 6)), 1):
        content = [api.text(ctx + "\n\nMoments follow.")]
        for i, m in part:
            content.append(api.text(f"### key {judge.key(m)}  ({m['end'] - m['start']:.0f} s)\nopens: {m.get('hook_line', '')[:200]}\n"
                                    f"ends: {m.get('last_line', '')[-200:]}\nsignals: {'; '.join(m.get('reasons', []))[:300]}"))
            strip = an / "moments" / f"{i:02d}_{m['source'][:40]}.jpg"
            if strip.exists():
                content.append(api.image(strip))
        ans = api.ask_json(f"judge_{k}", JUDGE_SYSTEM, content, JUDGE_SCHEMA, root=root, effort="high")
        if ans is None:
            continue
        for j in ans["moments"]:
            if j["key"] in filled:
                filled[j["key"]].update(why=j["why"], scores={d: max(0, min(10, j["scores"][d])) for d in DIMS},
                                        hook_text=j["hook_text"], risk=j["risk"], by=f"api {api.model()}")
        save(an / "judge.json", list(filled.values()))
    if not api.dry():
        judge.cmd_apply(root, float(a[a.index("--min") + 1]) if "--min" in a else None)


# ---------------- subtitles

SUB_SYSTEM = """You check the speech subtitles of a stream clip before they go on screen. The lines were
transcribed from the clip's stretch; each has a number, times and words with a confidence. Only the creator's own
sounds go on screen: words, short shouts, noises like "uh", "huh", "hmm". Mark for dropping (by line number, with a
short reason): the game's own dialogue (characters in a cutscene or mission), song lyrics (music playing or sung
along to), lines that are clearly another person on the call when the campaign is about the creator, and
transcription garbage. When it's unclear whose voice a line is, say "unclear: check by ear" as the reason instead
of guessing. List misheard names or words as fixes (wrong -> right) using names from the campaign and the
creator; an empty right side removes a made-up word. Swear words are dropped by the scripts already."""

SUB_SCHEMA = obj({"clips": arr(obj({"id": S, "drop": arr(obj({"n": I, "reason": S})),
                                    "fixes": arr(obj({"wrong": S, "right": S}))}))})


def clip_ids(root: Path, a: list[str]) -> list[str]:
    ids, skip = [], False
    for x in a:
        if skip:
            skip = False
        elif x in VALUE_FLAGS:
            skip = True
        elif not x.startswith("--"):
            ids.append(x)
    if ids:
        return ids
    ed = load(root / "edit.json", [])
    return [c["id"] for c in (ed.get("clips", []) if isinstance(ed, dict) else ed)]


def cmd_subtitles(root: Path, a: list[str]) -> None:
    sd = root / "analysis" / "subtitles"
    plan_p = root / "plan" / "subtitles.json"
    plan = load(plan_p, {})
    ids = [i for i in clip_ids(root, a) if (sd / f"{i}.json").exists()]
    if not ids:
        sys.exit("no analysis\\subtitles\\<clip>.json: run subtitles.py <campaign> --list first")
    ctx = context(root)
    for k, part in enumerate(chunks(ids, 4), 1):
        content = [api.text(ctx + "\n\nClips follow.")]
        for cid in part:
            lines = load(sd / f"{cid}.json", [])
            body = "\n".join(f"{ln['n']}. {ln['start']:.2f}-{ln['end']:.2f}: {ln['text']}  (low-confidence: "
                             f"{', '.join(w[2] for w in ln.get('words', []) if len(w) > 3 and w[3] < 0.5) or 'none'})"
                             for ln in lines)
            deep = load(sd / f"{cid}_deep.json", [])
            if deep:
                body += "\nwords most of the extra listening runs agree on: " + ", ".join(
                    f"{d['word']}({d['start']:.1f}, {d['runs']}/{d['of']})" for d in deep[:80])
            content.append(api.text(f"### {cid}\n{body}"))
        ans = api.ask_json(f"subtitles_{k}", SUB_SYSTEM, content, SUB_SCHEMA, root=root, effort="medium")
        if ans is None:
            continue
        for c in ans["clips"]:
            e = plan.setdefault(c["id"], {})
            drop, fixes = e.setdefault("drop", {}), e.setdefault("fixes", {})
            for d in c["drop"]:
                drop.setdefault(str(d["n"]), d["reason"])
            for f in c["fixes"]:
                fixes.setdefault(f["wrong"], f["right"])
            e["_api"] = f"marked by {api.model()}; entries that were already here kept"
        save(plan_p, plan)
    if not api.dry():
        print(f"-> {plan_p}. Next: subtitles.py {root.name} {' '.join(ids)}  (puts the kept words in edit.json)")


# ---------------- text: hooks, headline, captions, titles

TEXT_SYSTEM = """You write the words for finished short clips: the on-screen hook, the headline box lines, the
Instagram caption and the YouTube Shorts title and description. Facts only from the brief, the brand's official
pages quoted in the brief (facts.md) or what the clip itself shows and says; nothing invented. Follow the
campaign's rules: required hashtags and tags, how many extra hashtags, disclosure, banned words, length of text.
The headline (hook_lines, one or two lines, capitals) names the creator, what happened and a number or a stake
when the clip has one, and sits off faces. The Instagram caption's first ~125 characters must work alone (the
feed cuts there): one line retelling the moment with a number or a question, then the hashtags; at most 5 hashtags
in all on Instagram; no creator promo lines, no outside links. No swear, violent or explicit words, no "POV", no
rage bait. In "checks", list every rule you applied and anything you were unsure of."""

TEXT_SCHEMA = obj({"clips": arr(obj({"id": S, "hook": S, "hook_lines": arr(S), "ig_caption": S, "yt_title": S,
                                     "yt_description": S, "checks": S}))})


def clips_by_id(root: Path) -> tuple[list[dict], dict]:
    ed = load(root / "edit.json", [])
    clips = ed.get("clips", []) if isinstance(ed, dict) else ed
    return clips, {c["id"]: c for c in clips}


def spoken(c: dict) -> str:
    return " ".join(w[2] for b in c.get("beats", []) for w in b.get("words", []) if len(w) > 2)


def cmd_text(root: Path, a: list[str]) -> None:
    clips, by = clips_by_id(root)
    ids = [i for i in clip_ids(root, a) if i in by]
    out_p = root / "plan" / "text_api.json"
    out = load(out_p, {})
    ctx = context(root)
    for k, part in enumerate(chunks(ids, 4), 1):
        content = [api.text(ctx + "\n\nClips follow.")]
        for cid in part:
            c = by[cid]
            beats = "; ".join(f"{b.get('src')} {b.get('start')}-{b.get('end')}" for b in c.get("beats", []))
            content.append(api.text(f"### {cid}\ncurrent hook: {c.get('hook', '')}\ncurrent headline: {c.get('hook_lines', '')}\n"
                                    f"stretch: {beats}\nwhat is said: {spoken(c)[:1500] or '(no words recorded)'}"))
            sheet_p = root / "analysis" / "frame_check" / f"{cid}.jpg"
            if sheet_p.exists():
                content.append(api.image(sheet_p))
        ans = api.ask_json(f"text_{k}", TEXT_SYSTEM, content, TEXT_SCHEMA, root=root, effort="medium")
        if ans is None:
            continue
        for t in ans["clips"]:
            out[t["id"]] = {**t, "by": api.model()}
        save(out_p, out)
    if api.dry():
        return
    print(f"-> {out_p}")
    if "--apply" in a:
        p = root / "edit.json"
        shutil.copy(p, p.with_suffix(".before_api.json"))
        n = 0
        for cid in ids:
            c, t = by[cid], out.get(cid)
            if t and not c.get("posted"):
                c["hook"], c["hook_lines"] = t["hook"], t["hook_lines"]
                n += 1
        ed = load(p, [])
        if isinstance(ed, dict):
            ed["clips"] = clips
        else:
            ed = clips
        save(p, ed)
        print(f"hook and headline written to edit.json for {n} clips (backup: edit.before_api.json); re-render them")


# ---------------- frames

FRAMES_SYSTEM = """You check finished short clips by looking at them before anyone shares them. For each clip you
get: a contact sheet at 10, 30, 50, 70 and 90 % of its length (from frame_check.py), a sheet of its first three
seconds, sometimes a before|after sheet of possible camera changes, and frame_check.py's own findings. Check:
the creator's face (when the layout has a facecam) and the action are fully visible at every point; no text sits
on the face, the game or the picture; the clip is one unbroken shot (a game's own cutscene cut doesn't count);
nothing violent, explicit or sexual is shown or written; the facecam is live, not frozen on one frame; and the
scroll test: in the first three seconds, would a stranger scrolling past keep watching? (something already
happening, the subject clear at a glance, the headline readable). pass = false when any of these fails; say what
to fix in plain words."""

FRAMES_SCHEMA = obj({"clips": arr(obj({
    "id": S, "pass": B, "face_and_action_visible": B, "text_clear": B, "one_shot": B, "clean": B, "camera_live": B,
    "first_3s_keeps_watching": B, "issues": arr(S), "fix": S}))})


def cmd_frames(root: Path, a: list[str]) -> None:
    fc = root / "analysis" / "frame_check"
    ids = [i for i in clip_ids(root, a) if (root / "clips" / f"{i}.mp4").exists()]
    if not ids:
        sys.exit("no finished clips in clips\\ for these ids")
    r = subprocess.run([sys.executable, "-P", str(HERE / "frame_check.py"), str(root), *ids], capture_output=True, text=True)
    report = (r.stdout + r.stderr).strip()
    print(report)
    verdicts = {}
    for k, part in enumerate(chunks(ids, 3), 1):
        content = [api.text(context(root)[:6000] + "\n\nframe_check.py said:\n" + report[:4000] + "\n\nClips follow.")]
        for cid in part:
            clip = root / "clips" / f"{cid}.mp4"
            content.append(api.text(f"### {cid}"))
            for p in (fc / f"{cid}.jpg", sheet(clip, [0, 0.5, 1, 1.5, 2, 2.5, 3], fc / f"{cid}_first3s.jpg", width=270, cols=7),
                      fc / f"{cid}_changes.jpg"):
                if p and Path(p).exists():
                    content.append(api.image(Path(p)))
        ans = api.ask_json(f"frames_{k}", FRAMES_SYSTEM, content, FRAMES_SCHEMA, root=root, effort="high")
        if ans is None:
            continue
        for v in ans["clips"]:
            verdicts[v["id"]] = v
            save(fc / f"{v['id']}_api.json", {**v, "by": api.model()})
    if api.dry():
        return
    L = ["| clip | verdict | issues | fix |", "|---|---|---|---|"]
    for cid in ids:
        v = verdicts.get(cid, {})
        L.append(f"| {cid} | {'OK' if v.get('pass') else 'FAIL'} | {'; '.join(v.get('issues', []))} | {v.get('fix', '')} |")
        print(f"{cid}: {'OK' if v.get('pass') else 'FAIL: ' + '; '.join(v.get('issues', []))}")
    (fc / "api_verdicts.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    if any(not verdicts.get(c, {}).get("pass") for c in ids):
        sys.exit(1)


# ---------------- plan

PLAN_SYSTEM = """You plan the edit of short clips from moments the user approved, following the standing rules
for this channel and campaign (layout, one unbroken take unless the campaign asks otherwise, headline box, where
captions sit, no text on faces or the game's centre, host rules, AI and logo bans). For each moment give an
edit.json entry draft: id (short, like N9_what_happens), layout, hook, hook_lines, caption_at (top / low /
middle, the side that covers less of the action in the frames), the stretch (start, end in the source), tags
(format, cut, look, angle), and notes for what the scripts must still measure (facecam rect, game crop). Use the
example entry's fields and style; never invent fields."""

PLAN_SCHEMA = obj({"entries": arr(obj({"from": S, "id": S, "layout": S, "hook": S, "hook_lines": arr(S),
                                       "caption_at": S, "start": N, "end": N,
                                       "tags": obj({"format": S, "cut": S, "look": S, "angle": S}), "notes": S}))})


def cmd_plan(root: Path, a: list[str]) -> None:
    if "--approved" not in a:
        sys.exit("plan needs --approved id1,id2: only moments the user approved are planned")
    want = a[a.index("--approved") + 1].split(",")
    moments = {m["id"]: m for m in load(root / opt(a, "--from", "plan/highlights.json"), [])}
    missing = [w for w in want if w not in moments]
    if missing:
        sys.exit(f"not in the list: {', '.join(missing)}")
    clips, _ = clips_by_id(root)
    example = dict(clips[0]) if clips else {}
    for b in example.get("beats", []):
        b["words"] = b.get("words", [])[:3] + ["..."]
    content = [api.text(context(root) + "\n\nExample entry already in this campaign's edit.json:\n"
                        + json.dumps(example, ensure_ascii=False)[:3000] + "\n\nApproved moments follow.")]
    for w in want:
        m = moments[w]
        content.append(api.text(f"### {w} {m['start']}-{m['end']} s\nwhat: {m.get('what')}\nhook line: {m.get('hook_line')}\n"
                                f"lines: {m.get('text', '')[:1200]}"))
        nn = w.rsplit("_", 1)
        img = root / "analysis" / nn[0] / "highlights" / f"{nn[-1]}.jpg"
        if img.exists():
            content.append(api.image(img))
    ans = api.ask_json("plan", PLAN_SYSTEM, content, PLAN_SCHEMA, root=root, effort="high")
    if ans is None:
        return
    p = root / "plan" / "edit_draft_api.json"
    save(p, {"by": api.model(), "entries": ans["entries"]})
    print(f"-> {p}: {len(ans['entries'])} drafts. Check each against the frames, then place it in edit.json.")


CMDS = {"highlights": cmd_highlights, "judge": cmd_judge, "subtitles": cmd_subtitles, "text": cmd_text,
        "frames": cmd_frames, "plan": cmd_plan}


def main() -> None:
    a = sys.argv[1:]
    if len(a) < 2 or a[0] not in CMDS:
        sys.exit(__doc__)
    root = campaign.resolve(a[1])
    try:
        CMDS[a[0]](root, a[2:])
    except api.Declined as e:
        sys.exit(f"stopped: {e}")


if __name__ == "__main__":
    main()
