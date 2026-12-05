r"""Gameplay first, then the trailer: the edit for campaigns whose footage is a publisher's gameplay recordings
plus its cinematics (no streamer). The reference is H4 "The robot arena" of the Marathon Symbiosis campaign (the
user's call, 5 Dec 2026: "H4, the robot arena edit, is the reference for future edits"; it followed "add some
fully action scene in the start that grabs the viewer and after that 5-6 seconds start the trailer" and "Do all
four like this"). Since 5 Dec 2026 the trailer part is ONE unbroken shot (his words, in Hindi: after the transition
the cinematic shots must have no cut in them; it looks very bad and pulls viewers out of the tension).

usage: action_trailer.py <campaign> [clip ids] [--check]
       then: edit_viral.py <campaign> [clip ids] -> finish.py -> predict.py -> frame_check.py, as for any clip

What makes H4 work, and what every clip made here has to have:
  action     the clip opens on a clear, well-lit firefight with the hits visible from the FIRST frame (bursts where
             the shots land, enemies in view, the action in the middle of the 9:16 crop). No dead first second, no
             walking up to the fight. Exploring, looting, menus, weapon inspection, gun-sight views and dark rooms
             are not openings: when a recording has no such stretch, it gives no clip (Marathon B-rolls 06, 07, 08
             and 12 gave none)
  one shot   about 5 s (4.5 to 9) of that gameplay as ONE unbroken shot at normal speed: nothing slowed, nothing
             repeated, no cut inside it. It may run longer when the trailer shot is short
  headline   on screen from the first frame, in the box at the top: what the gameplay shows, in two short lines
             ("ENERGY SHOTS LIGHT UP / THE WHOLE ROBOT ARENA"). Only what the picture shows or the recording's own
             title says; a number only when the footage shows it
  one zoom   ONE transition, a zoom of under half a second ("zoomin", 0.45 s) out of the gameplay into the trailer.
             No other added cut, no transition sound
  trailer    ONE unbroken shot of a cinematic, bright and moving, 4.5 s or more: no cut inside it, the trailer's
             own cuts included. A trailer is cut fast, so most of its shots are 1 to 3 s: pick the long camera
             moves (shots.py lists candidates, but flashes fool it both ways: look at every frame around each
             doubtful point before trusting a shot). The 9:16 crop holds still or pans smoothly with the subject
             (x as [from, x, until, x2] keyframes); it never jumps, because a jump inside a shot reads as a cut.
             Dark, even stretches score under the pass mark (two tries scored 79 and 74): pick a brighter shot.
             When the bright unbroken shots are short, the clip runs more gameplay and less trailer
  ending     the campaign's ending line on screen for the last 3 s or so, over the end of that shot, off faces
             (Marathon: "Try Marathon for free" / "December 8-15", wording from the brief only)
  sound      the campaign's own soundtrack from the first frame to the last; the gameplay's own sound low under it
             (-11 dB), fading out at the zoom; the cinematic's own score off, so two scores never play at once.
             No trending audio
  length     11 to 16 s in all: 14 to 16 when the unbroken shot is long enough, about 11 or 12 when it is 5 to 7 s
             (H4 itself is 11.9 s now). Never 10 s or under, never over 20
  different  every clip opens on a different recording, uses a stretch of trailer no other clip uses, and has its
             own soundtrack. A clip that is already posted is never re-cut or reused
  nothing else  no frame unless the campaign's rules ask for one, no host, no logo, no AI. 1080x1920, full quality

Before a clip is shown: look at its first 3 s frame by frame, every frame of the zoom, and the ending line on its
brightest frames; it must pass finish.py, predict.py (the channel's pass mark) and frame_check.py.

The spec is plan\action_trailer.json in the campaign folder:
  {"end_line": ["Try Marathon for free", "December 8-15"],      the ending line, two lines of one card
   "game_db": -11,                                              the gameplay's own sound under the soundtrack
   "clips": {"H4_robot_arena": {
       "hook": ["ENERGY SHOTS LIGHT UP", "THE WHOLE ROBOT ARENA"],
       "game": ["broll_01_Energy_Weapon_Mayhem", 0.0333, 5.40, 0.5],      source (in source\), start, end, crop x
       "cine": ["cine_Bishop_Short_2", 23.95, 30.90, [[0, 0.34], [26.1, 0.34, 26.9, 0.42]]],
       "trans": ["zoomin", 0.45], "end_s": 3.0,
       "track": ["ost_LP1_19_We_Stole_a_Moon.wav", 2.5, "We Stole a Moon"]}}}
Crop x is the centre of the 9:16 crop, 0 to 1 across the landscape frame: one number, or keyframes: the first is
[0, x]; [from source second, x, until, x2] is an eased pan inside the shot, starting from the x the crop already
has. A [from, x] keyframe with a new x is a jump: nothing is built with one in the trailer part. "posted": true on a clip keeps it out of every later run; so does "set_aside": true (a clip the
user took out: it stays on disk, is never rebuilt, and no longer counts against the other clips' footage).
"game_sound": false on a clip leaves the gameplay's own sound out, soundtrack only: for a recording with a voice
over the gameplay (a developer interview that cuts to gameplay while the developer keeps talking).
"track_db": -6.5 on a clip turns its soundtrack down by that much before the mix: for a section mastered so loud
(about -7 LUFS) that the finished clip would be turned down anyway; with no room left, the first loud note came out
as a peak over full scale after encoding. Aim the joined file at about -14 LUFS.

Writes source\asm_<id>.mp4 (the joined picture, near-lossless) and the clip's entry in edit.json: fill look with
"cam": false (the picture runs from the headline box down), "cuts": true (one join, asked for by the campaign),
the ending line as "end_card". `--check` only prints what a spec breaks and writes nothing.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from campaign import from_argv  # noqa: E402

PW, PH = 1080, 1472                  # the fill look's picture under the headline box when there is no facecam
SRC_W, SRC_H = 1920, 1080
GAME_S = (4.5, 9.0)                  # the gameplay opening, seconds
CINE_S = (4.5, 12.0)                 # the trailer part: one unbroken shot
TOTAL_S = (11.0, 16.5)               # what to aim for; 14 to 16 when the unbroken shot is long enough
HARD_S = (10.0, 20.0)                # over 10 s, at most 20: outside this nothing is built
END_S = (2.5, 4.5)                   # how long the ending line is on screen
TRANS_MAX = 0.5


def crop_w() -> int:
    return int(round(SRC_H * PW / PH / 2)) * 2


def crop_x(v: float, cw: int | None = None) -> int:
    """Left edge of the crop whose centre is at v (0-1) of the landscape frame, kept inside it, even."""
    cw = cw or crop_w()
    return int(round(min(max(0, SRC_W * v - cw / 2), SRC_W - cw) / 2)) * 2


def crop_expr(x, t0: float = 0.0, cw: int | None = None) -> str:
    """The crop's x for ffmpeg: a number, or an expression that steps on each keyframe (source seconds, t0 = the
    stretch's start) and pans, eased at both ends, between x and x2 for a [from, x, until, x2] keyframe."""
    if not isinstance(x, list):
        return str(crop_x(x, cw))
    px = str(crop_x(x[0][1], cw))
    for kf in x[1:]:
        frm, v = kf[0], kf[1]
        seg = str(crop_x(v, cw))
        if len(kf) == 4:
            a, b = frm - t0, kf[2] - t0
            u = f"clip((t-{a:.4f})/{b - a:.4f},0,1)"
            seg = f"({crop_x(v, cw)}+({crop_x(kf[3], cw)}-{crop_x(v, cw)})*{u}*{u}*(3-2*{u}))"
        px = f"if(lt(t,{frm - t0 - 0.004:.4f}),{px},{seg})"
    return "'" + px + "'"


def crop_jumps(x) -> list[float]:
    """Source seconds at which a keyframed crop jumps instead of holding or panning on: a [from, x] keyframe with a
    new x, or a pan that starts somewhere else than where the crop is. Inside one shot a jump reads as a cut."""
    if not isinstance(x, list):
        return []
    out, at = [], x[0][1]
    for kf in x[1:]:
        if abs(kf[1] - at) > 1e-6:
            out.append(float(kf[0]))
        at = kf[3] if len(kf) == 4 else kf[1]
    return out


def lengths(c: dict) -> tuple[float, float, float, float]:
    d1, d2, td = c["game"][2] - c["game"][1], c["cine"][2] - c["cine"][1], float(c["trans"][1])
    return d1, d2, td, d1 + d2 - td


def check(spec: dict) -> tuple[list[str], list[str]]:
    """(what stops the build, what to look at again) for a whole spec, against the H4 recipe."""
    stop, look = [], []
    if not spec.get("end_line"):
        stop.append("no \"end_line\": the campaign's ending line, from its brief")
    seen_game, seen_track, cine_used = {}, {}, []
    for cid, c in spec.get("clips", {}).items():
        if c.get("posted") or c.get("set_aside"):
            continue
        for k in ("hook", "game", "cine", "trans", "track"):
            if not c.get(k):
                stop.append(f"{cid}: no \"{k}\"")
        if any(not c.get(k) for k in ("hook", "game", "cine", "trans", "track")):
            continue
        d1, d2, td, total = lengths(c)
        if not HARD_S[0] < total <= HARD_S[1]:
            stop.append(f"{cid}: {total:.1f} s in all; it has to be over {HARD_S[0]:.0f} s and at most {HARD_S[1]:.0f}")
        if td > TRANS_MAX:
            stop.append(f"{cid}: a {td} s transition; the zoom is under half a second")
        if not GAME_S[0] <= d1 <= GAME_S[1]:
            look.append(f"{cid}: {d1:.1f} s of gameplay (the recipe is {GAME_S[0]} to {GAME_S[1]})")
        if not CINE_S[0] <= d2 <= CINE_S[1]:
            look.append(f"{cid}: {d2:.1f} s of trailer (one unbroken shot of {CINE_S[0]} to {CINE_S[1]:.0f})")
        jumps = crop_jumps(c["cine"][3])
        if jumps:
            stop.append(f"{cid}: the trailer crop jumps at {', '.join(f'{t:g}' for t in jumps)} s; the trailer part is "
                        f"one unbroken shot, so its crop holds or pans and never jumps")
        if HARD_S[0] < total <= HARD_S[1] and not TOTAL_S[0] <= total <= TOTAL_S[1]:
            look.append(f"{cid}: {total:.1f} s in all (the recipe is {TOTAL_S[0]:.0f} to {TOTAL_S[1]})")
        end_s = float(c.get("end_s", 3.0))
        if not END_S[0] <= end_s <= END_S[1]:
            look.append(f"{cid}: the ending line is on for {end_s} s (the recipe is about 3)")
        if isinstance(c["game"][3], list):
            look.append(f"{cid}: the gameplay crop moves; the opening is one unbroken shot with the action in the middle")
        if len(c["hook"]) > 2 or sum(len(line.split()) for line in c["hook"]) > 9:
            look.append(f"{cid}: the headline is two short lines")
        g = c["game"][0]
        if g in seen_game:
            look.append(f"{cid}: opens on the same recording as {seen_game[g]}")
        seen_game.setdefault(g, cid)
        t = c["track"][0]
        if t in seen_track:
            look.append(f"{cid}: the same soundtrack as {seen_track[t]}")
        seen_track.setdefault(t, cid)
        for src, a, b, other in cine_used:
            if src == c["cine"][0] and c["cine"][1] < b and a < c["cine"][2]:
                look.append(f"{cid}: its trailer stretch overlaps {other}'s")
        cine_used.append((c["cine"][0], c["cine"][1], c["cine"][2], cid))
    return stop, look


def entry(cid: str, c: dict, spec: dict) -> dict:
    """The clip's edit.json entry for edit_viral.py / fill_style.py."""
    d1, d2, td, total = lengths(c)
    tf, ts, tn = c["track"]
    return {"id": cid, "layout": "fill", "cam": False, "host": False, "host_circle": False, "handle": False,
            "hook": " ".join(c["hook"]), "hook_lines": c["hook"], "cuts": True,
            "unbroken": True,       # two unbroken shots and one join: predict.py judges movement, not cuts
            "end_card": spec["end_line"], "end_card_s": float(c.get("end_s", 3.0)),
            "track": {"file": tf, "start": ts, "name": tn,
                      "game_db": float(spec.get("game_db", -11.0)) if c.get("game_sound", True) else None},
            "parts": {"gameplay": c["game"][:3], "cinematic": c["cine"][:3],
                      "transition": [c["trans"][0], td, round(d1 - td, 3)]},
            "beats": [{"src": f"asm_{cid}", "start": 0.0, "end": round(total, 3)}]}


def cine_changes(src: Path, a: float, b: float) -> list[tuple[float, str]]:
    """What shots.py takes for a camera change inside the trailer stretch (source seconds). Not proof either way:
    a flash trips it and a whip hides a cut from it, so each one is looked at frame by frame."""
    import shots
    return [(t, kind) for t, kind in shots.detect(shots.frames(src, a, b), a) if a + 0.3 < t < b - 0.1]


def build(root: Path, cid: str, c: dict, spec: dict) -> dict:
    src = root / "source"
    (gs, ga, gz, gx), (cs, ca, cz, cx) = c["game"], c["cine"]
    tr, _ = c["trans"]
    d1, d2, td, total = lengths(c)
    tf, ts, _ = c["track"]
    gain = 10 ** (float(spec.get("game_db", -11.0)) / 20)
    cw = crop_w()

    def prep(k: int, x, d: float, out: str, t0: float) -> str:
        return (f"[{k}:v]fps=30:start_time=0,crop={cw}:{SRC_H}:{crop_expr(x, t0, cw)}:0,"
                f"scale={PW}:{PH}:flags=lanczos+accurate_rnd,setsar=1,format=yuv420p,"
                f"trim=duration={d:.3f},setpts=PTS-STARTPTS,settb=AVTB[{out}]")
    fc = [prep(0, gx, d1, "g", ga), prep(1, cx, d2, "c", ca),
          f"[g][c]xfade=transition={tr}:duration={td}:offset={d1 - td:.3f},format=yuv420p[v]",
          f"[2:a]aresample=48000,aformat=channel_layouts=stereo,volume={float(c.get('track_db', 0.0)):.2f}dB,"
          f"atrim=duration={total:.3f},asetpts=PTS-STARTPTS,"
          f"afade=t=in:d=0.02,afade=t=out:st={total - 0.35:.3f}:d=0.35[m]"]
    if c.get("game_sound", True):
        # the gameplay's own sound, low, held by a limiter so a gunshot cannot clip the mix, out by the zoom
        fc += [f"[0:a]aresample=48000,aformat=channel_layouts=stereo,volume={gain:.4f},"
               f"atrim=duration={d1:.3f},asetpts=PTS-STARTPTS,alimiter=limit=0.45:attack=2:release=40:level=0,"
               f"afade=t=in:d=0.35,afade=t=out:st={d1 - td:.3f}:d={td}[ga]",
               "[m][ga]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.84:attack=2:release=60:level=0[a]"]
    else:                                # a voice talks over this gameplay: the soundtrack alone
        fc += ["[m]alimiter=limit=0.84:attack=2:release=60:level=0[a]"]
    out = src / f"asm_{cid}.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{ga:.3f}", "-t", f"{d1:.3f}", "-i", str(src / f"{gs}.mp4"),
           "-ss", f"{ca:.3f}", "-t", f"{d2:.3f}", "-i", str(src / f"{cs}.mp4"),
           "-ss", f"{ts:.3f}", "-t", f"{total + 0.5:.3f}", "-i", str(src / tf),
           "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "fast",
           "-crf", "8", "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "256k", "-t", f"{total:.3f}", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"{cid}: ffmpeg failed\n{r.stderr[-2000:]}")
    for t, kind in cine_changes(src / f"{cs}.mp4", ca, cz):
        print(f"look again: {cid}: a possible {kind} in the trailer shot at {t:.2f} s of {cs}; it has to be one "
              f"unbroken shot, so look at the frames around it")
    e = entry(cid, c, spec)
    print(f"{cid}: {total:.2f} s (gameplay {d1:.2f} s, trailer {d2:.2f} s), one {tr} at {d1 - td:.2f}-{d1:.2f} s, "
          f"ending line for the last {e['end_card_s']} s")
    return e


def main() -> None:
    root, rest = from_argv("action_trailer.py <campaign> [clip ids] [--check]")
    only_check = "--check" in rest
    want = [a for a in rest if not a.startswith("--")]
    sp = root / "plan" / "action_trailer.json"
    if not sp.exists():
        sys.exit(f"no spec: {sp} (its shape is at the top of this file)")
    spec = json.loads(sp.read_text(encoding="utf-8-sig"))
    stop, look = check(spec)
    for line in look:
        print("look again:", line)
    for line in stop:
        print("STOP:", line)
    if stop:
        sys.exit(1)
    if only_check:
        return
    ep = root / "edit.json"
    data = json.loads(ep.read_text(encoding="utf-8-sig")) if ep.exists() else []
    clips = data["clips"] if isinstance(data, dict) else data
    for cid, c in spec["clips"].items():
        if want and cid not in want:
            continue
        if c.get("posted") or c.get("set_aside"):
            print(f"{cid}: {'posted' if c.get('posted') else 'set aside'}, left as it is")
            continue
        e = build(root, cid, c, spec)
        at = next((i for i, old in enumerate(clips) if old.get("id") == cid), None)
        if at is None:
            clips.append(e)
        else:
            clips[at] = e
    ep.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
