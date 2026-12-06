---
name: campaign-pack
description: Turn a Content Rewards campaign brief PDF into ready-to-post clips, covers, a posting-plan PDF, phone reminders to submit the links, and (after one yes) the posts scheduled in Meta Business Suite through Claude in Chrome. Use when the user drops a brief in inbox\ or says "make the pack / clips for this campaign".
---

# Campaign pack

Pipeline: **find-campaigns → campaign-pack → meta-schedule**. If the user gives no brief PDF and names no campaign
folder, start with the **find-campaigns** skill (top 5 for a channel, they pick, it joins and pulls the files),
then come back here. If `campaigns\<slug>\` already has the brief and footage (find-campaigns made it), skip the
parts of steps 1-2 that are done.

Input: a brief PDF (newest PDF in `inbox\` if none is named) and, if given, the campaign's Content
Rewards URL. Output, in `campaigns\<slug>\`:

```
clips\                      the Reels / Shorts, ready to upload
covers\                     one cover per clip, same file names
<slug>_Posting_Plan.pdf     what to schedule, when, captions, hashtags, audio, pinned comments, rules
schedule.ics                phone reminders: "SUBMIT LINK" the moment each post goes live, plus 30-day markers
schedule.csv                the same schedule as a table
```

At the end, offer to schedule the posts with the **meta-schedule** skill (Claude in Chrome, one yes for the whole
list). Without that yes, nothing is posted or scheduled. This skill never submits links or joins campaigns. Follow CLAUDE.md throughout. Python: `.venv\Scripts\python.exe -P`
from the project folder. Keep a task list.

## New batch for a campaign that already has a folder
When the campaign folder already has posted clips (find-campaigns says "continue", or the user asks for more
clips): keep `rules.json` and `brief\`, re-read the brief and campaign page for changes, then run steps 3-9 with:
- `reels\campaign_status.py` → `discover\status.json` lists `unused` footage files and `used_windows`. Build the new
  clips from unused files first; from used files only take **different scenes** (no overlap with a used window).
  Never re-render or re-post an earlier cut.
- Read our results for the earlier batch (find-campaigns `local` block, or ask). Keep what cleared the payout
  line; if nothing did, change the format, hook style or footage type instead of making more of the same, and
  say what you changed and why.
- New ids continue the series with a batch prefix (`b2_01_...`). **Append** to `edit.json` and `plan\posts.json`;
  don't remove earlier entries. Render only the new ids (`edit_viral.py <slug> b2_`).
- Respect the campaign's limits (`max_reposts`, submissions per account) across all batches.

## 0. What this channel has learned
Read `learn\<channel>\playbook.md`. If it's missing and the channel has 5+ posts, or it's older than 7 days,
run the **channel-review** skill first. Then build this batch from it: about 70% of the clips follow "Do more",
about 30% are the tests listed in the Editor's notes (one change each), and nothing under "Stop or change" is
repeated unchanged. Give every clip in `edit.json` `"tags": {"format", "game", "footage", "angle", "test"}` (`angle` = what the clip is about in two or three words, from the playbook's list, e.g. "thing or place found", "streamer reaction", "challenge", so angles can be compared on real results; in a batch, don't make more than a third of the clips the same person with the same angle). With no
playbook (new channel), work from the brief, the niche outliers and the default rules.
Also read `reels\hook_shapes.md` (the standing list of hook shapes that fit clips) and
`learn\<channel>\hook_bank.md` (hook shapes winning in the niche right now: use the shape, our own
words, and only what the brief's facts support) and follow every line under "Lessons so far" in the playbook.
If the playbook lists "Hits to remake" from this campaign, include those remakes within the campaign's limits.

## 1. Brief → rules
1. Read the whole brief; if it links a Google Doc, read that too (`/mobilebasic` URL = plain text).
2. Pick a short slug (e.g. `warzone_s1`). Copy `campaigns\_template\` to `campaigns\<slug>\`, move the PDF to `brief\`.
3. Write `rules.json` (fields as in `campaigns\_template\rules.json`) from the brief and the campaign page only.
   Add `"channel": "<id>"` (from `channels.json`; ask which channel if there is more than one). Unknown = null. If the brief or campaign page gives a deadline to submit the link after
   posting, set `"submit_within_min": <minutes>`: the reminders then say "SUBMIT BY hh:mm" with a last-call
   alert, and step 6 must use post times when the user can submit (ask them; never guess). `violence_banned` is **always true** for this account, whatever the brief says: two Reels were
   restricted for violence and got 0 views. Put official proper names that contain violent words (map, mode or
   product names) in `allowed_names`.
4. Write `brief\facts.md`: every fact captions may use (dates, names, features), each with its source.
5. Show the user a short rules card and any ambiguity as a question for the campaign team. Keep working meanwhile.

## 2. Footage
- Only from the folder the brief links. Public Google Drive: tell the user the file count and rough size, and on
  their yes use `gdown --folder <url> -O campaigns\<slug>\source` (pip install gdown into .venv if missing).
  MediaSilo, Dropbox or anything behind a sign-in: ask the user to download it into `source\` and wait.
- Non-mp4 → `ffmpeg -i in.mov -c copy out.mp4`.
- **Look through ALL of it before saying a library has nothing** (the user, on Marathon: "out of so much videos in
  the drive you cant find engaging gameplay"). List every folder and sub-folder, and make a timestamped sheet of
  every video, the ones whose names don't promise much included: Marathon's fights for two clips were inside its
  developer-interview videos, not in the gameplay folder. Confirm first that the folder is this campaign's own.

## 3. What's working
Run the **niche-research** skill for this channel with the campaign's subject added as a topic (it uses the
`last30days` plugin when installed, otherwise vidIQ or a web search, and skips topics researched in the last 7
days). Read `learn\<channel>\trends.md` and write `research\outliers.md` for this campaign: what people are
reacting to this month, winning formats with proof (numbers as shown, link), and whether the allowed footage can
do it. Tag clips made for a trend with `"trend": "<short name>"`.

## 4. Best moments, no violence
1. `reels\analyze.py <slug>`, then `reels\gore_check.py <slug> <source>` for each source.
2. `reels\find_moments.py <slug> --min 2 --max 6 --top 30 --per-source 4` for **shots** (beats), and with the
   default `--min 7 --max 15` for whole moments. It ranks hook, retention, payoff, visible change (before -> after)
   and loop, and down-ranks dark or flat windows (marked DARK). Add `--heatmap <url>` if the footage is on the
   brand's YouTube channel.
   **Talking footage (streams, shows, podcasts): run `reels\transcribe.py <slug>` first.** With a transcript,
   find_moments ranks from the words: it starts and ends on whole sentences, scores the opening line, whether the
   moment makes sense to someone who never saw the stream, and whether it ends on a finished thought, and it lists
   the problem when one fails ("opens on 'he'", "ends on a question: the answer is cut off"). Fix those by moving
   the start or end to the sentence it names, or by a hook text that names the subject; never ship a clip that
   needs the previous minute to make sense. A source gives what it honestly holds (about 3 clips under 15 min, 6
   under 30, 10 under 60, 15 beyond) and anything well below that source's best is left out: a smaller strong
   batch beats a padded one. Don't raise `--top` or lower `--floor` to hit a round number.
   It also reads `learn\<channel>\priors.json` (what the wording audit found in this channel's winners) and
   nudges matching moments up; the line "words from past winners" in `moments.md` shows where.
   **Reactions.** If `models\yamnet.tflite` and the `mediapipe` package are present, run
   `reels\sound_events.py <slug>` before find_moments: it hears laughter, screams, cheers and gasps, and moments
   with a clear reaction (most of all a late one) rank higher. If they are missing, say so once in the summary
   and carry on; getting the model is a 4 MB download that needs the user's yes.
   **Judge every shortlisted moment (the nine-part score).** `reels\judge.py sheet <slug>`, then for each moment
   open its strip, read its lines, and fill `analysis\judge.json`: one line of why first, then hook, emotion,
   surprise, humor, clarity, payoff, talkability, shareability and rewatch, each 0-10 (5 = ordinary for this
   footage, 8+ needs a reason you can point at), plus a hook text. `reels\judge.py apply <slug>` re-ranks (60%
   signals, 40% judge), drops moments under the channel's `min_judge` (default 60) and rewrites
   `clips_draft.json` with `judge` and `judge_weak` tags: keep those tags on the clips. Score what is in the
   footage; never raise a number to keep a moment. If too few moments pass, look for better ones or make fewer
   clips. The summary reports each clip's judge total next to its pre-publish score.
3. **Look at the footage yourself; the scores only shortlist.** For every source you may use, make a timestamped
   sheet and open it:
   `ffmpeg -i <src> -vf "fps=1,scale=240:-1,drawtext=text='%{pts\:flt}':fontsize=20:fontcolor=yellow:box=1:boxcolor=black,tile=8x6" -frames:v 1 sheet.jpg`
   (fps=2 for short files). With `-ss`, the printed times start at 0, so add the -ss value back.
   Pick shots where something **visibly happens** (a change, a reveal, a transformation, a face/creature reaction),
   readable on a phone (not dark, not tiny), and true to the brief's top formats. Prefer the moments the brief or
   the file names call out (wow, reveal, satisfying, matched good/evil pairs).
4. **Violence review, by eye**, on the same sheets: reject any shot with a weapon fired or aimed at a person,
   someone shot, hit, stabbed, strangled or hanged, bodies or blood, a person on fire, a fist fight, or an explosion
   hitting people. Allowed: maps, vehicles, landscapes, lava/red scenery, menus, logos, weapons on their own,
   explosions with no people. When in doubt, leave it out.

## 5. Edit (cuts, zooms, sound, captions) and covers
Clips are **edited**, not trimmed: `reels\edit_viral.py` (format in its docstring) builds each clip from `edit.json`.
1. Write `edit.json`, one entry per clip (6-10 clips). Each clip is a **story in beats**:
   - Beat 1 (0-2 s) is the strongest picture, with the hook on screen from frame 1 (max 8 words, `*one word*`
     highlighted, true to `brief\facts.md`, no violent wording). When the clip has speech, the on-screen hook uses
     different words from the spoken first line and is the shorter of the two (aim for 6 words or fewer).
   - The last beat points back at the first: a word from the hook, or the opening picture again, so a replay
     reads as a continuation.
   - ONE CONTINUOUS TAKE per clip by default (the user's call, 1 Dec 2026): a single unbroken stretch of the
     footage, starting a few seconds before the action and ending right after the payoff; no jump cuts, no
     punch-ins between beats, nothing removed from the middle, and inside ONE camera shot of the footage (run
     `reels\shots.py <slug>` on edited footage such as broadcasts or fan compilations and pick a stretch inside
     one shot; if a moment needs two shots, pick another moment). Beats only time the captions (same `zoom`,
     `"seamless": true`); `edit_viral.py` renders the whole stretch in one go and refuses joins unless the clip
     has `"cuts": true`. Fast cuts (a new beat every 1-2.5 s, punch-ins) only when a campaign asks for them.
     No whoosh or transition sounds on cuts: the user doesn't want them on any clip (21 Nov 2026); `sfx` stays
     `"none"` unless the user asks for a sound.
   - Captions (`text`) say what's happening in 2-5 words per beat; labels for comparisons (GOOD / EVIL, DAY 1).
     They render in their own strip, small and on one line, never over the creator's face, the gameplay or the
     picture (the default; `finish.py` fails text on any of them). The hook sits in the strip too: at most four
     words unless the brief sets the text; the page host sits at the strip's left end.
   - Talking clips (streams, interviews, podcasts) get speech subtitles by default: after `edit.json` exists, run
     `reels\subtitles.py <slug> --list`, mark the lines that are the game's dialogue, song lyrics or unclear in
     `plan\subtitles.json` (`{"<clip>": {"drop": {"3": "game dialogue"}, "fixes": {"Lucio": "Lucia"}}}`, `{}` for
     none), then run `reels\subtitles.py <slug>`, then `--deep` to catch what the first pass missed (short shouts
     like "WHAT?!", noises like "uh", "uh oh", "huh", "hmm") and add them as `"add"`: every sound the creator
     makes is subtitled from the first second; only swear words, game dialogue and lyrics stay off. Never put song lyrics on screen; explicit and violent words
     never show (`edit_viral.py` drops their phrase). On streamer (stack) clips the hook and any reaction lines
     (`"reactions"`, 2-3 words, facts, timed to screams with no words) sit in the band above the facecam; the strip
     holds only the streamer's own words. After rendering, run `reels\frame_check.py <slug>` and look at
     every contact sheet: face and action fully visible at each point.
     For a channel with `"stream_layout": "fill"` in `channels.json` (@frameloots since 2 Dec 2026) stack clips are
     drawn in the fill look instead (`reels\fill_style.py`): the hook as one or two lines along the bottom of the
     facecam (`"hook_lines"` picks the break), the creator's words in big capitals on the game but never in its centre (along the game's top edge by
     default; `"caption_at": "low"` when the action sits high: check the frames; set `"game_x"` so the thing the
     hook is about is in the picture and the streamer's chat column is not), and the host in a small corner circle for the first
     3.7 s: the page's reaction video (`circle_video` in host.json; AI-generated, so the post carries the AI label,
     and on a campaign with `ai_visuals_banned` only on a clip that says `"host_circle": "ai"` because the user asked
     for it there), else the drawn host (`"host_circle": "drawn"`). No reaction lines in this look. A streamer tag (`"handle"`), a credit end card (`"end_card"`) or a logo
     (`"logo": true`) is drawn only when this campaign's brief asks for or allows it: set it in rules.json then.
     The reference Reel was only for the idea; its tags, credits and logos are never copied.
   - Build to the payoff and show it fully; the last beat holds the payoff under the end card (`cta`) with the
     brand's call to action. Total 7-20 s unless the brief says otherwise.
   - `layout`: `full` (9:16 crop, for POV, characters, close action; set `focus` on the subject) or `wide`
     (square on a blurred fill, for landscapes and comparisons). `bright` for dark shots.
   - `brand`: the product name the brief wants shown.
   - **Gameplay recordings plus trailers, no streamer** (a publisher's content library, like Marathon): follow
     the **trailer-clips** skill. Every clip is built with `reels\action_trailer.py <campaign>` from
     `plan\action_trailer.json`, on the H4 "robot arena" recipe: a clear fight with hits from the first frame, the
     headline in its box, about 5 s of one unbroken gameplay shot, one zoom into ONE unbroken shot of a cinematic
     (no cut after the transition), the campaign's ending line, its soundtrack, about 12 to 16 s and never 10 s
     or under. Run `--check` first. See CLAUDE.md → "Gameplay + trailer clips follow H4".
   - **No frame for screen recordings:** when the footage is a website, app or product screen recording (not
     gameplay, trailers or cinematics), set `"layout": "wide"` on every clip so it renders without the desk frame.
   - **Channel frame:** if the channel in `channels.json` has a `frame`, `edit_viral.py` puts every clip on it
     by itself: e.g. `"frame": "setup_main"` (blue desk), with `setup_red` (red desk) on every 5th clip, never two
     in a row, and the OLED look at the approved `oled` 1.0. So leave `frame`, `layout` and `oled` out of
     `edit.json`; set `"layout": "full"` only when the brief forbids frames or needs full-screen footage. The hook
     stays above the monitor for the whole clip. This keeps campaign and organic reels looking like one page.
     The rooms are stock photos, not the user's room: no "my setup" in captions. See CLAUDE.md → Frames.
   **Page host:** on when `rules.json` has `"host": true`, or has no `host` (the page's default is on for all three
   pages: Loot, Echo, Cammy); `reels\host.py status <slug>` says which. If the brief forbids added edits or
   overlays, set `"host": false` and say why in `host_note`. When it is on, run `reels\host.py lines <slug>` first and rewrite each draft line in `plan\host_lines.json` into one short setup from the clip's own words (facts only, no spoilers), then remove `"draft"`. On campaign posts the host is captions-only.
2. `reels\edit_viral.py <slug>`. It writes `clips\<id>.mp4` (top quality, no size limit; `clips\sizes.json` records each clip's size and whether Claude can upload
   it or the user schedules it by hand because it's over 10 MB)
   and `covers\<id>.jpg` (a real frame with the hook; no AI thumbnails).
3. **Check every clip** with a 2 fps sheet of the rendered file
   (`ffmpeg -i clips\<id>.mp4 -vf "fps=2,scale=180:-1,tile=12x2" -frames:v 1 check.jpg`): each beat shows what its
   caption says, hook and captions readable and inside the safe zone, nothing from the violence list, no beat
   that's dark or empty. Fix `edit.json` and re-render until every clip passes. Check each cover too.
4. **Pass mark (no clip ships below it).** `reels\predict.py <slug>` scores every rendered clip out of 100 and
   lists the weak seconds and the fix for each. The pass mark is the channel's `min_score` in `channels.json`
   (default 80). For every clip marked FIX:
   - apply its fixes in `edit.json` with real edit changes only: open on a stronger shot, split or shorten long
     beats, cut to another shot, trim dead seconds, brighten, add the missing caption, change the length;
   - render that clip again and score it again. Up to **3 rounds** per clip.
   - Still below the mark after 3 rounds: the moment is the problem. Replace it with the next best candidate
     from step 4 and start it fresh; if there is none, drop the clip.
   - Never raise a score with flashes, shakes, noise or filler cuts that add nothing: that is low-quality
     editing, and the eye check in step 3 must still pass after every change.
   **Finish.** When a clip has passed, run `reels\finish.py <slug>`: it sets the sound to the level the apps
   expect (picture untouched), checks the file against each planned platform, and checks every text card against
   the zones the apps cover with their own buttons and captions. Fix every FAIL (text under the bottom block or
   the button column: re-render; a file problem: re-render with the standard settings) and read the warnings.
   For a campaign whose sound is attached inside the app, set `"mute": true` on the clip so its sound is left
   alone. A clip with a FAIL is not put in the plan, and `post_api.py` refuses it.
   The user does not review scores. Don't ask them to. Report in the summary only: each shipped clip's score,
   how many needed fixing, and any that were replaced or dropped and why. Scores are saved in
   `clips\scores.json` and the learning loop compares them with real results.

## 5b. Talking footage (podcasts, streams, shows, interviews)
When the footage is people talking, the clip is built from the **words**, not from visual moments:
1. `reels\transcribe.py <slug>` (GPU when it works; `--windows a-b,c-d` for only parts of a long episode). Read
   `analysis\<source>\transcript.txt` and, if the file has its own subtitles, check names against them.
2. Pick 6-10 ideas, each one complete thought that makes sense with no context: a strong claim, a story with an
   ending, a number, a disagreement, a question with its answer. The first sentence must hook on its own.
   15-40 s unless the brief says otherwise.
   **Streams (a streamer reacting, with or without chat):** start from `reels\hype_moments.py <slug>` instead of
   picking by hand. It ranks moments by loud mic spikes (shouts, laughs), hook words in the transcript ("no
   way", laughter) and, when the chat replay is there (`--chat file@offset`, or a `source\<name>.chat.jsonl.gz`
   sidecar), bursts of chat speed; drops the ones a stranger couldn't follow without earlier context ("he said",
   "like I said earlier") or with no spoken reaction to open on; and writes the clips spec for 20-45 s clips
   that are one continuous stretch starting a few seconds before the action and ending right after it, in the `stack` layout when it finds the facecam
   (check `analysis\<source>\cam_check.jpg`, or pass `--cam x,y,w,h`). Read `analysis\hype_moments.md`, watch
   each pick, write the hooks (facts only), then step 4 with `--spec` if it wrote `clips_spec_hype.json`.
3. Write `plan\clips_spec.json` (format in `reels\speech_edit.py`): for each clip its `segments` as
   [near-seconds, "first words", "last words"], the hook, tags, plus `source`, `brand`, `cta` and `fixes` for
   Whisper mishearings of names.
4. `reels\speech_edit.py <slug> --show` writes `edit.json`. By default each segment plays as one continuous take
   (no pauses or ums cut, one framing; give one segment per clip); with `--tighten` it trims pauses over 0.45 s
   and "um/uh" instead. It gives every beat its word times (captions light up exactly as each word is spoken) and sets
   `"layout": "speaker"`: the editor finds whoever is talking in each beat and fills the screen with them
   (`reels\speaker.py`), 9:16 when the source is sharp enough, otherwise 4:5 on a blur. Set `focus` (and `lock`)
   in the spec only if it keeps picking the wrong person.
5. Render with `reels\edit_viral.py` and check each clip at 2 fps as in step 5: the speaker is the one framed in
   every beat, the face is whole and not cut by a tile edge, captions match the speech, no cut lands mid-word.
   No sound effects or flashes on talking clips unless the brief's style is loud. Then the pass mark (step 5,
   point 4) applies to talking clips too.

## 6. Plan
1. Write `plan\posts.json` (fields as in `campaigns\_template\plan\posts.json`):
   - Platforms: only those the campaign pays **and** the user posts to (Instagram; YouTube Shorts when paid).
   - Times: the channel's `post_times_ist` in `channels.json` (default 20:30, then 23:00 IST). Keep posts
     120+ min apart **per channel**, counting every other plan with the same `channel` in its `rules.json` and its organic posts. Best clips first; if there's a launch date, a countdown post the
     day before.
   - Caption: keyword-first fan line + a question or send/tag prompt, required tags, then disclosure and hashtags
     exactly as `rules.json` says. Own words; never copy other clippers. `yt_title` (4-6 words) for YouTube.
   - `pinned`, `audio` (from the music rule), `why` (outlier proof).
2. **Organic posts are not part of this skill** (the `gamer-organic` skill makes them). But read any active
   `campaigns\own_*\plan\posts.json` for the same dates, so posts on the account stay
   120+ min apart. Never add a voice, mods or organic footage to campaign clips.
3. `reels\check_plan.py <slug>`; fix every FAIL and clear violent-wording WARNs, re-run until it passes. It writes
   `schedule.csv` and `schedule.ics`.

## 7. Posting-plan PDF
Copy `reels\templates\plan_pdf_template.py` to `plan\build_plan.py`. Make it read POSTS and DAYS from
`posts.json` and the rules checklist from `rules.json`, set `OUT_PDF` to `<slug>_Posting_Plan.pdf` in the campaign
folder, and include:
- a warning box with the 3 rules most different from the last campaign, plus "No violent scenes or wording";
- the plan at a glance, what's going viral, and the viral add-ons;
- **"How to schedule in Meta Business Suite"** instead of phone posting steps: Meta Business Suite → Planner (or
  Create Reel) → upload the clip from `clips\` → paste the caption exactly → add the cover from `covers\` if the
  composer offers it (otherwise set it in the Instagram app after it goes live: Edit → Edit cover) → Schedule →
  date and time from the plan. No music, no Trial Reel, Share to Feed on. For YouTube: YouTube Studio → Upload →
  title = `yt_title`, description = caption → Visibility → Schedule;
- day pages: one card per post (time, file, cover, hook, audio, caption, pinned comment, why);
- "When the reminder fires": open the post, copy the link, submit it on Content Rewards, pin the comment, reply for
  an hour;
- the rules checklist and sources.
Run it and open the PDF pages to check them.

## 8. Schedule (optional, with the user's yes)
   Posting route (the user's rules, 2 Dec 2026): Reels by hand in Meta Business Suite, Shorts by hand in YouTube
   Studio, never the API (API posts got 0-1 views). For YouTube prepare the file plus title and description (a
   download page like the one made for L4), and the upload is done by hand in YouTube Studio in his Chrome.
Ask: "Schedule these N posts in Meta Business Suite now (and YouTube Studio)?" If the user says yes, use the
**meta-schedule** skill (it shows the full list and needs one explicit yes for it). If not, they schedule by hand
from the posting-plan PDF.

## 9. Finish
Add the campaign to **Active campaigns** in `campaigns\README.md`. Then tell the user, in a few lines: the folder,
clip count, first post time, and how to get the reminders. The first time (or on a new phone), have them test with
`reels\check_plan.py <slug> --test-reminder`, which writes `reminder_test.ics` with one alert 10 minutes later.
- **iPhone:** AirDrop or email `schedule.ics` to the phone, open it, Add All. The alerts in the file are used.
- **Android / Google Calendar:** on a computer, calendar.google.com → Settings → Import → `schedule.ics`. Google may
  not keep the alerts stored in the file, so after importing open one reminder event and check it has a
  notification; if the test reminder didn't alert, use the fallback.
- **Fallback that doesn't depend on the calendar:** in the claude.ai Clips project, ask Claude to "set phone
  reminders for <slug>". It reads `schedule.csv` and creates one scheduled task per post that sends a push
  notification to the phone at the post time, with the link to submit and the comment to pin.
