---
name: trailer-clips
description: Make short clips for a campaign whose footage is a publisher's own gameplay recordings plus its trailers or cinematics (no streamer) - action from the first frame, one zoom, one unbroken cinematic shot, the campaign's ending line. Use when a campaign's library is gameplay + trailers, or when the user asks for clips "like Marathon", "like H4", "like the robot arena edit" or in the "Energy shots" style. campaign-pack hands over to this for such campaigns.
---

# Trailer clips: action first, then one cinematic shot

How the Marathon Symbiosis clips (H1 to H8, @frameloots, 4-5 Dec 2026) were made, what the user approved and
rejected on the way, and the rules that came out of it. Marathon is the worked example; the rules are for every
future campaign of this kind. The tool is `reels\action_trailer.py` (the exact recipe and the spec format are at
the top of that file); the spec of the worked example is `campaigns\marathon_symbiosis_acrune\plan\action_trailer.json`.

The reference edit is **H4, "Energy shots light up the whole robot arena"**. The user's words, relayed from his
frameloots chat: "you did a great job on Energy shots light up the whole [robot] arena... Learn from this edit and
use these type of edits in the future reference".

## The clip

| Part | What it is |
|---|---|
| Frame 1 | Real gameplay with the hits already landing, in the middle of the 9:16 picture, and the headline in its high-contrast box at the top (two short lines: what the gameplay shows). |
| 0 to about 5 s | ONE unbroken gameplay shot at normal speed (4.5 to 9 s). His words: "add some fully action scene in the start that grabs the viewer and after that 5-6 seconds start the trailer". |
| The join | ONE smooth zoom of under half a second into the cinematic. No other added cut, no transition sound. |
| After the join | ONE unbroken shot of a cinematic, bright and moving, 4.5 s or more, with no cut inside it. |
| Last 3 s | The campaign's required ending line on screen, off faces, worded from the brief only. |
| Sound | The campaign's own soundtrack from first frame to last; the gameplay's sound low under it and out by the zoom; the cinematic's own score off. |
| Length | About 12 to 16 s. Never 10 s or under, never over 20. |
| Look | Full screen, 1080x1920, no frame, no host, no logo, no AI. |

## Rules

1. **Campaign rules first.** Read the brief before any footage. Footage comes only from the campaign's own
   library: confirm that the folder you are in IS this campaign's (name, link in the brief), not a look-alike
   folder of another campaign or another creator. Note the required ending line, hashtags and disclosure tag, and
   whether the brief wants gameplay in the first 3 seconds. Those beat every default here.
2. **Search ALL the footage before saying there is no good gameplay.** List every folder and sub-folder of the
   library and look at a timestamped sheet of every video, the ones that don't look like gameplay included. On
   Marathon the "Gameplay Footage (B-Roll)" folder ran out of clear fights (B-rolls 06, 07, 08 and 12 gave none),
   and the fights for H6 and H7 were inside the "Dev Insight" interview videos, where gameplay is cut in for a few
   seconds. His words when I stopped too early: "out of so much videos in the drive you cant find engaging
   gameplay". Gameplay taken from an interview is used as a gameplay-only stretch (never a developer's face or
   voice) with `"game_sound": false`.
3. **Open on the action.** A clear, well-lit fight with hits visible from the first frame. Exploring, looting,
   menus, weapon inspection, gun-sight views and dark rooms are not openings. A recording without such a stretch
   gives no clip: say so, don't pad.
4. **The first-3-seconds test.** Before a clip is shown, watch its first 3 seconds frame by frame and ask: would
   I keep watching if I were scrolling? If the subject is not clear at a glance (a blurry creature half hidden
   behind sparks is not a subject), open on the clearest action in the recording instead. The headline is on
   screen from frame 1 and says what the picture shows.
5. **After the transition, no cuts.** His rule, 5 Dec 2026, relayed from his Marathon chat (in Hindi: "ट्रांजिशन
   के बाद जो सिनेमैटिक शॉट्स है ना उसमें कोई कट ना रखो, वो बहुत बेकार लग रहा है"): the cinematic part is ONE unbroken
   shot, the trailer's own fast cuts included, because a cut there looks bad and takes viewers out of the
   tension. A trailer's shots are mostly 1 to 3 s, so pick its long camera moves, and only bright ones (dark,
   even stretches scored 79 and 74). `reels\shots.py` is fooled both ways by flashes and whip pans: look at every
   frame around each doubtful point. The 9:16 crop holds still or pans smoothly with the subject; a jump inside a
   shot reads as a cut. If no long, bright, uncut shot is left, run more gameplay and a shorter cinematic, and
   stay over 10 s.
6. **Nothing is used twice.** Every clip has its own gameplay recording, its own trailer shot and its own
   soundtrack. Before offering clips, check what is already posted (ask him, or look at the page): a fight or a
   trailer shot that is in a posted clip is not used again, and a posted clip is never re-cut
   (`"posted": true`). A scene he rejects is set aside (`"set_aside": true`: the file stays on disk, is never
   rebuilt and never offered again; H1, after "don't use they break the shield ... scene").
7. **Say the limits up front.** Reels must be over 10 seconds. A landscape source filled to 9:16 is enlarged and
   looks softer than the original: tell him before he sees it, don't wait for him to notice (the pixel-for-pixel
   test H1n was sharper but not full screen, and scored 75).
8. **Preview only.** Nothing is posted, scheduled or submitted without his yes. He gets a private page with each
   clip playable and downloadable at full quality, with its caption.

## Steps

1. Brief and rules (rule 1). Write `rules.json` and `brief\facts.md` as campaign-pack does.
2. Footage: every folder of the library into `source\` (rule 2). If a download is refused (a host's own limit),
   it is not worked around: say which files are missing.
3. Sheets: one timestamped sheet per video, then `reels\shots.py <campaign>` for the trailers. List the
   gameplay stretches that pass rule 3 and the trailer shots that pass rule 5, with times.
4. Pair them: one gameplay stretch, one trailer shot and one soundtrack per clip (rule 6). Fewer clips rather
   than a weak one.
5. Write `plan\action_trailer.json`, run `reels\action_trailer.py <campaign> --check`, then build:
   `action_trailer.py` → `edit_viral.py` → `finish.py` → `predict.py` → `frame_check.py`.
6. Look before showing: the first 3 s frame by frame (rule 4), every frame of the zoom, the trailer shot from its
   first frame to its last for anything that reads as a cut, the ending line on its brightest frames, the contact
   sheets. `predict.py` scores these clips on whether the picture keeps moving, not on cuts (`"unbroken": true`):
   his rule leaves no cut to count.
7. The private page: clips first, the reference-like ones at the top, each with its post texts; what was left
   out and why; what to know about each clip (soft picture, a fast pan, a dark second).

## The Marathon run, for reference

- Library: the campaign's Drive folder with "Bishop" (cinematics), "Gameplay Footage (B-Roll)", "Symbiosis - Dev
  Insight" and "Marathon Soundtracks".
- H4: B-roll 01 "Energy Weapon Mayhem" 0:00 to 0:05 → one zoom → "Bishop Short 2" 0:24 to 0:31 → "Try Marathon
  for free / December 8-15"; soundtrack "We Stole a Moon"; 11.9 s; score 93.
- Round 1 used several trailer shots after the zoom: rejected (rule 5). Every clip still to post was re-cut to
  one shot and came out shorter, 10.8 to 14.7 s.
- H2 was already posted and H1 set aside when the re-cut was made: neither was touched (rule 6).
- Campaign specifics that the brief set: the ending line, `#BungiePartner` (no `#ad`), never "free now", "free
  this week" or "permanently free".
