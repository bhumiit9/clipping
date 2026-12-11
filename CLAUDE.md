# Clipper

Local tool for making paid short-form clips for Content Rewards campaigns (Instagram Reels, YouTube Shorts,
TikTok) and clips from long videos. See README.md (long-video engine, `server\`) and campaigns\README.md (campaign
engine, `reels\`). Python: `.venv\Scripts\python.exe -P` from the project folder on Windows,
`.venv/bin/python -P` on macOS/Linux (paths below are written Windows-style; use `/` there).

## Commands and skills
- **find-campaigns** skill ("find campaigns for <channel>"): reads Content Rewards in Chrome, ranks the top 5 for
  that channel (`channels.json`, `reels\rank_campaigns.py`, `reels\campaign_status.py`; enrolled campaigns that ran out of
  clips count as options when they still have footage and budget), and after the user picks and says yes, joins it,
  downloads brief + footage, and continues into campaign-pack. Full pipeline: find-campaigns → campaign-pack →
  meta-schedule.
- **The thinking runs on the Anthropic API** (the user, 6 Dec 2026: "shift all the thinking (choosing moments,
  planning edits, checking frames) to api"; "i want clipper tool in it to use api"): `reels\brain.py` makes the
  judgement calls through `reels\claude_api.py`, under the same rules (this file, the campaign's rules.json and
  brief, the channel's playbook): `highlights` (find-highlights scoring of every candidate, repeats across the
  list, start and end checked against frames and words), `judge` (the nine-part score), `subtitles` (which lines
  stay off screen, misheard names), `text` (hooks, headline lines, captions, titles), `frames` (looking at each
  finished clip, the first-3-seconds test) and `plan` (edit.json drafts for moments he approved). Claude Code's job
  is to run these steps and pass their results on, not to make those calls itself; it still reads what they return
  before anything reaches the user, and every rule here stays (his approval before cutting, the pass mark,
  posting by hand). Key: `CLIPPER_ANTHROPIC_API_KEY` (or `ANTHROPIC_API_KEY`, which Claude Code itself may also pick up and
  bill its own chat to) from the environment (cloud: the environment's settings, for sessions started after it was
  saved; laptop: a line in .env, which the script reads and never prints). Model
  `CLIPPER_MODEL`, default claude-opus-5-5. Every call is logged with its tokens and cost in
  `analysis\api_log.jsonl`; `CLIPPER_API_DRY=1` writes the requests without sending. Without a key a step stops
  and says so; the agent then tells the user and does that step itself only if he asks.
- **find-highlights** skill (the user's own, added 3 Dec 2026: "the problem we are facing is ... finding the exact
  highlight ... perfectly"): how moments are picked from now on, before any clip is cut from a campaign video. The
  whole video start to finish, at least 25 candidates, each scored 1-10 on hook, stands alone, peak, payoff and
  share value, a ranked top 10 with timestamps checked against the footage, and **nothing is cut until he approves
  the list**. `find_moments.py`, `hype_moments.py`, `judge.py` and `sound_events.py` are still there as tools for
  its steps (transcript, loud moments, sounds), not as the picker; whether they go is his call.
- **trailer-clips** skill ("clips like Marathon / like H4"): how the Marathon clips were made and what was learned,
  as rules for every campaign whose footage is a publisher's gameplay recordings plus trailers (the user,
  6 Dec 2026: "update the clipping skill on how we made marathon clip and what we learned from it"). campaign-pack
  hands over to it for such campaigns; `reels\action_trailer.py` is its tool.
- **originality** skill (the user, 11 Dec 2026: viral-clip findings): read before planning any batch. One edit per
  page (never the same file on @frameloots, Gamezzonee, Murphy and Charlie; each page gets its own cut), every clip
  adds something original, no disguise tricks (1.05x speed, pitch shift, mirror, borders, grain, watermarks), a
  hook-first headline with the stakes or a number in frame 1, and where reaction memes are allowed. Where a finding
  clashes with a rule here (H4's one unbroken cinematic shot, footage only from the campaign's folder, the user's
  voice on organic posts only), the rule here holds until he changes it; the skill names each clash.
- **channel-review** skill ("review <channel>"): the learning loop (plus `reels\scout.py`: weekly watchlist scout →
  `hook_bank.md` and `content_map.md`; hits get 3 remakes, flops get one lesson via `learn.py lesson`). Pulls post results in Chrome, joins them with
  each clip's recipe (`reels\learn.py`) and writes `learn\<channel>\playbook.md`: do more, stop, test next. One
  playbook per channel; the other skills read it before every batch and tag clips so results can be traced.
- **Results brain** (`reels\ig_results.py`): pulls every reel's results through the Instagram Graph API for each
  channel (read-only, token from `IG_TOKEN__<CH>`), records Content Rewards payouts (`cr`), rebuilds the playbooks
  and commits `learn\` to git (`--commit --push`). `learn\` is tracked in this private repo; never put a token in it.
- **campaign-pack** skill (`/campaign-pack`, or "make the pack for this brief"): brief PDF in `inbox\` → edited
  clips, covers, posting-plan PDF, phone reminders (`schedule.ics`), then (one yes) scheduling via meta-schedule.
- **meta-schedule** skill: schedules a plan's posts after one explicit yes for the whole listed schedule, in Meta
  Business Suite and YouTube Studio through Claude in Chrome (needs `claude --chrome`; a cloud session has no
  browser and hands over a download page instead). Not through the APIs: see "Posting route" in the rules below.
- **ig-\* and yt-\* skills** (third-party, MIT, see `setup\THIRD_PARTY.md`): writing helpers for **organic posts
  only**: `/ig-reel`, `/ig-caption`, `/ig-human`, `/ig-carousel`, `/ig-story`, `/ig-profile`, `/ig-plan`, `/ig-viral`,
  `/ig-comment`, `/ig-reply`, `/ig-dm`, `/ig-repurpose`, `/ig-audit`, and `/yt-script`, `/yt-shorts`, `/yt-package`,
  `/yt-seo`, `/yt-retention`, `/yt-edit`, `/yt-chapters`, `/yt-plan`, `/yt-viral`, `/yt-comment`, `/yt-audit`. They
  only write drafts: nothing they produce is posted, sent or scheduled without the user's yes, and comments,
  replies and DMs are always sent by the user by hand. Campaign posts keep following the brief and campaign-pack;
  every rule below beats anything these skills suggest.
- `/daily-clips`: the daily trending job (never post its output unless a campaign covers that source).
- **gamer-organic** skill (`/gamer-organic`): the user's own gameplay in `own\<game>\` → organic (non-ad) posts,
  mainly the POV NPC-reaction series, planned around the campaign posts.
- Voice for organic posts: one-time `setup_voice.ps1`, then `reels\voice.py enroll <recording>`; per clip
  `voice.py make` → `render.py` → `voice.py mix`. The voice sample lives in `likeness\` and never leaves this PC.
  Two engines: Chatterbox (default) or VoiceStudio (`voice.py make <folder> --engine voicestudio`; the VoiceStudio
  app must be installed and open; it is reached only at 127.0.0.1, see `reels\voice_vs.py`). VoiceStudio's default
  model is non-commercial: use a model whose licence allows commercial use.
- **niche-research** skill ("research <channel or topic>"): what people in the niche are reacting to this month,
  written to `learn\<channel>\trends.md` (topics, questions, arguments, angles) for the next batch. Uses the
  third-party `last30days` plugin when installed (`/plugin marketplace add mvanhorn/last30days-skill`,
  `/plugin install last30days`): always without browser cookies or a logged-in Reddit session; keys are the user's
  to add. Falls back to vidIQ or web search. Channel topics: `research_topics` in `channels.json`.
- **AI-generated video** (`aigen\`, open-higgsfield-skills, MIT; install with `setup\setup_aigen.ps1`): organic
  posts only, never campaigns; runs on Google Colab, not this laptop's GPU; every such post carries the AI label;
  no real people, brand or game characters. Rules and how to run: `aigen\README.md`.

## Scripts (reels\)
analyze.py · subs.py · gore_check.py · host.py (the page's optional host: a small branded character of ours in the caption strip (a safe corner on desk-frame clips) that opens each clip with a one-line setup and closes with the page's sign-off; off unless rules.json "host": true; `make`, `lines`, `voice`, `status`) · hype_moments.py (streams, no video analysis: ranks moments by loud mic spikes, chat-speed bursts and hook words in the transcript ("no way", laughter, shouts, stretched words, "what?!", "bro"/"chat" call-outs, the campaign's `hook_names`); moments where two signals agree rank first; drops those that need backstory; each clip is one continuous 20-45 s stretch starting a few seconds before the action and ending right after the reaction (a cold open only with --cold-open); writes a stack-layout clips spec for speech_edit.py; works on footage files, with chat as a sidecar + offset) · find_moments.py (ranks moments; with a transcript, talking footage is ranked from the words: whole sentences, opening line, stands alone, finished ending, and the channel's priors.json from learn.py's wording audit; otherwise hook, retention, payoff, visible change, loop,
brightness, YouTube replay heatmap) · edit_viral.py (beats: cuts, zooms, word captions, end card; no whoosh; top quality, no size limit) · fill_style.py (the fill look, the @frameloots default for stream clips: facecam on top, the game filling the rest, the hook along the bottom of the facecam, big word captions on the game, handle pill, end card, progress bar, the page's reaction video (or drawn host) in a small corner circle for the first 3.7 s; edit_viral.py calls it for `"layout": "fill"` clips and for stack clips of a channel with `"stream_layout": "fill"`) ·
make_photo_frame.py (builds the desk frames in frames\ from the real desk photos) · speech_edit.py + speaker.py + transcribe.py (talking footage: word-timed captions over one continuous take; pause/um trimming only with --tighten,
full-screen framing on whoever is speaking, GPU transcription) · make_setup_frame.py (old
drawn frame, not used) · render.py (old TV-frame style) · sound_events.py (hears laughter, screams, cheers, gasps; optional, needs mediapipe + models\yamnet.tflite) · brain.py + claude_api.py (the judgement steps on the Anthropic API, see "The thinking runs on the Anthropic API" above) · judge.py (the nine-part content score given to each shortlisted moment (`brain.py judge` fills it): hook, emotion, surprise, humor, clarity, payoff, talkability, shareability, rewatch; under the channel's `min_judge`, default 60, is dropped) · post_api.py (the Instagram and YouTube APIs: status and read-only checks; posting through it is off since 2 Dec 2026, see "Posting route") · frame_check.py (contact sheet at 10-90 % of each clip, face found in the facecam panel, no text on the face or game, no camera change inside the clip: look at it before calling a clip done) · subtitles.py (speech subtitles, the default for every talking clip: re-transcribes the clip's own stretch with the voice filtered, lists the lines to mark game dialogue, song lyrics or unclear lines in plan\subtitles.json, then writes the creator's words into edit.json; low-confidence words left out) · shots.py (camera cuts and dissolves in footage and the longest single shots, with a 1-per-second grid to check them: every clip sits inside one shot) · finish.py (last step per clip: sound normalised to -14 LUFS with the picture untouched, file checked against each platform, text checked against the zones the apps cover; a FAIL blocks the clip) · predict.py (pre-publish score out of 100 with weak seconds and fixes, incl. the story arc: open high, spike in 10 s, keep peaking; the pass-mark gate) · make_covers.py · check_plan.py (rules check incl. the ~125-character feed cut on Instagram captions, writes schedule.csv/.ics) · retention.py (retention curve of one clip from YouTube Studio or a reel's Instagram insights: opening loss, drops named by beat, bleed) · hook_shapes.md (standing list of hook shapes that fit clips) ·
screen_frame.py (a clip on a green-screen room frame, @loudclipps' frame D: `"layout": "screen"`) ·
action_trailer.py (gameplay first, then the trailer, for campaigns with a publisher's gameplay recordings and cinematics: about 5 s of one unbroken action shot, one zoom, about 10 s of a cinematic, the ending line, the campaign's soundtrack; spec in the campaign's plan\action_trailer.json; `--check` tests a spec against the recipe) ·
fx_edit.py (the effects edit, TJR Reels only: jump cuts, glitch, flash, whip, snap-zoom and shake hits, glow; `"layout": "fx"`, and `"frame": "full"` for the full-screen story cut with B-roll under his voice and one-word subtitles) ·
voice.py (+ voice_worker.py in .venv-voice for Chatterbox, voice_vs.py for VoiceStudio) · templates\plan_pdf_template.py

## Rules that always apply
- Pass mark: no clip ships below the channel's `min_score` (`channels.json`, default 80) on `reels\predict.py`.
  The agent fixes the edit and re-renders (3 rounds), then replaces or drops the clip. The user never reviews
  scores by hand; the summary reports them. Real edit changes only, never filler effects to move the number.
- Clip quality comes first: never shrink, shorten or recompress a clip to fit an upload limit. Clips over 10 MB
  (Claude in Chrome's upload limit) are scheduled by the user by hand and listed in the summary.
- Never read or print `.env` (API keys). The scripts read it themselves; the user puts keys there, never the agent,
  and a key is never pasted into chat. `post_api.py approve` is run only after the user's yes for that exact list.
- Footage only from the campaign's official folder. Never use other creators' videos in a campaign post.
- The brief beats every default: tags, disclosure position, hashtag count, music, length, banned words.
- Captions and hooks state only facts from the brief or the brand's official pages (`brief\facts.md`).
- Minimum payout is per clip: views needed per clip = min payout / rate × 1,000.
- Account safety: posts 120+ min apart; no bots, auto-posters that need a password,
  boosting, ads, Trial Reels, hidden likes, caption edits after posting, or deleting before the keep-live date.
- Instagram allows 5 hashtags per post. Reels over 3 minutes aren't recommended.
- No violent scenes or wording, whatever the brief allows: Reels with violence get restricted and get 0 views.
  Violent windows are dropped by find_moments.py by default; every clip is also checked by eye.
- The user's voice (cloned or recorded) goes on organic posts only, never campaign posts. Cloned-voice posts
  must carry the AI label on Instagram and YouTube. Never upload or share `likeness\`.
- Text stays clear of the apps' own buttons and caption block: captions are at most 712 px wide and end above
  y=1497 (`edit_viral.py` does this; `finish.py` checks every card). Don't override it with wider or lower text.
- **Captions never cover the creator's face or the gameplay** (the user's call, 1 Dec 2026): by default they sit in
  their own solid strip, small (about 46 px), one line of 2-4 words with an outline. On stack clips the strip is
  between the facecam and the game (the facecam panel shrinks to make room) and holds ONLY the creator's own spoken
  words; the hook, and short reaction lines (edit.json "reactions": 2-3 words, facts from the clip, no swear words)
  where he only screams or reacts with no words, sit in their own dark band above the facecam, just under the apps'
  top bar (the default since L1 was approved, 1 Dec 2026; "hook_place": "strip" puts the hook back); on full and wide layouts a bar along
  the bottom above the apps' caption block, with the picture ending right above it. The hook sits in the strip for
  its first seconds (at most four words, unless the brief sets the text) and the page host sits in the strip too:
  small, at its left end, its line right after the hook. `finish.py` fails any text on the facecam panel, the game
  frame or the picture; no violent, explicit or sexual word is ever shown on screen (`edit_viral.py` drops that
  caption phrase). **Speech subtitles are the default on talking clips on all three pages** (the user's call, 1 Dec
  2026): what the creator says, 2-3 words at a time, timed to the voice, in the strip after the hook
  (`reels\subtitles.py <campaign>`, then `--deep`: three models, with and without the voice filter, short windows
  around loud moments, plus a pass prompted to write down noises). **Every sound the creator makes is subtitled**
  (the user's call, 1 Dec 2026), from the first second: words, short shouts like "WHAT?!", and noises like "uh",
  "uh oh", "huh", "hmm", "ahh". Only three things stay off: swear words, the game's dialogue, and song lyrics
  (music playing or sung along to). When it's unclear whose voice a line is, check it again (by ear, or ask)
  before leaving it out. If there is no clear space, use fewer captions rather than covering the
  picture. Desk-frame clips keep their captions below the monitor; `"caption_style": "big"` brings back the old
  big cards only when a campaign asks.
- **@frameloots stream clips use the fill look** (the user's call, 2 Dec 2026, after his 27 Nov Reel: "make frame like
  this ... the captions are different also", then "Go ahead" on the preview). It replaces the strip look above for
  that page only (`channels.json` `"stream_layout": "fill"`; a clip keeps the strip with `"stream_layout": "stack"`):
  facecam full width on top, the game filling everything below (cropped to fill), the hook in one or two lines of
  white capitals along the bottom of the facecam under the face, the creator's words on the game in big capitals
  (up to three at a time, at most 712 px wide, the spoken word yellow; placed off the game's centre, see the next
  rule), a yellow progress bar,
  and the host in a small circle in the game's top-left corner for the first 3-4 seconds: the user's own AI-generated
  reaction video (`hosts\frameloots\reactions\shock_male_trim.mp4`, named in host.json as `circle_video`; his call,
  2 Dec 2026, after the drawn Loot was tried: "go with human ai clip that i gave"). Everything else still holds: one
  unbroken take, no swear, violent or explicit word on screen, no game dialogue or lyrics as captions, one line of
  text in one place at a time, the face never covered. Because that video is AI-generated: every post with it
  carries the AI label (`clips\host_used.json` marks the clip `"ai": true`); on a campaign whose rules.json says
  `ai_visuals_banned` (the Reach pools ban AI content) `fill_style.py` leaves the circle out unless the clip says
  `"host_circle": "ai"`, which is set only when the user asks for it on that clip, and he is told again before such
  a clip is entered in the pool (`"host_circle": "drawn"` uses the drawn Loot, `false` no circle). @loudclipps and
  @clipscartell keep the strip look.
- **Captions on the game, never in its centre** (the user's standing rule for every @frameloots Reel, 2 Dec 2026:
  "don't make the captions just in the center of the GTA clip. Make it somewhere that it doesn't block the view of
  the GTA, but it has to be in the clip also"). In the fill look the creator's words sit on the game footage along
  its top edge, right under the facecam (centre line y=786, at most 712 px wide): in third-person GTA footage that
  is sky, ceiling or a menu header, while the character or the car sits lower (checked on L2, L3, A1, A3, R1).
  `"caption_at": "low"` moves them to the lower edge of what the apps leave visible (y=1430, ending above y=1497)
  for a clip whose action sits high. Look at the frames for every clip and pick the side that covers less of the
  action; never the middle of the game. Pick the game crop (`"game_x"`) the same way: the thing the hook is about
  must be in the picture (A3's stats sit on the right of the screen), and a streamer's chat column stays out.
  L4 (Lacy got wasted) was approved with its captions higher (`"caption_at": "middle"`) and stays as it is.
- **The reference Reel was only for the idea** (the user's standing rule for @frameloots, 2 Dec 2026): the clip's
  shape, the caption style and the hook style. Never copy its tags, credits or logos. Whether a streamer tag, a
  credit line ("Full stream on Twitch") or any logo goes on a clip depends on that campaign's own rules: the fill
  look draws a handle pill or an end card only when the campaign's rules.json (or the clip) sets `"handle"` /
  `"end_card"` because its brief asks for or allows it, and a logo only with `"logo": true` on the same grounds.
  With nothing set, none of them is drawn; the creator is named in the hook and the post caption.
- **Rules for every @frameloots clip** (the user's standing rules, 3 Dec 2026, sent with the Nogla campaign):
  - The stream's single biggest moment, and only one that is not already on Instagram. Never two clips from the
    same footage on the page in one day.
  - The first frame has a full headline in a high-contrast box at the top: the creator, what happened, and a number
    or a stake, off faces. `fill_style.py` draws it by default (black capitals on a white box in its own dark band
    under the apps' top bar, the facecam starting right below it; `"hook_lines"` picks the breaks). Clips made
    before this keep `"hook_place": "cam_bottom"`.
  - Open on the reaction or the action: no dead first second.
  - The post caption is one line retelling the moment with a number or a question, then the campaign's hashtags
    and at most 3 others. No creator promo lines and no outside links.
  - Keep the L4 look, captions on the game but never in its middle, reference Reels for ideas only.
  - **No AI content on @frameloots clips**: no AI reaction video in the host circle (`"host_circle": "ai"` is no
    longer set on any clip; this replaces the AI circle as the fill look's default above), no AI visuals, no AI
    voice. New-campaign clips go out first, to beat duplicates.
- **TJR Reels use the effects edit** (the user's words, 3 Dec 2026: "We don't need to just add captions and hook.
  We just need transitions, editings, glitches, and more effects on the reel."): fast cuts, transitions, glitch
  hits, flashes, glow and punch-ins, on his real voice (`reels\fx_edit.py`, `"layout": "fx"`, `"cuts": true`).
  This replaces the one-take rule **for the TJR campaign only**; every other page keeps one unbroken take.
  **His first three TJR Reels were rejected** (3 Dec 2026, relayed from his TJR chat: no flow or story, clips start
  and stop at random points, no hook, nothing taken from his reference Reel Df0LNRqMuZ3, the picture under half the
  screen with an empty dark band; "he wants real editing: cutting and adding frames from other footage"). So a TJR
  Reel is now a story cut (`"frame": "full"`): the strongest line in the first second with the headline box; setup,
  turn, payoff, starting where the moment starts and ending on the punchline, never mid-sentence (put every sound
  cut in a pause: check the loudness around it); the picture fills the 9:16 screen (9:16 crop, his face below the
  headline box); cutaways to B-roll from his own footage that matches the words (trading screens, his watch, his
  chain, cars with him) while his voice carries on; ONE bold teal word at a time as
  the subtitle, on the picture but off his face, at most 712 px wide and above y=1497. A B-roll shot of him talking
  shows his mouth saying other words: crop it out. Make one Reel first so he can steer.
  **Smooth, varied transitions** (his feedback on the first remake, 3 Dec 2026, relayed: "you keep adding
  transitions again and again for no reason, so it looks bad and awkward"; a hard-cut version was then made and he
  said plain straight cuts are even worse): what he dislikes is the same transition repeated. So every cut gets a
  smooth transition that carries the old shot into the new one (`"in"`: `zoom`, `slide`, `slide_up`, `whip`,
  `blur`, `flash_soft`), each on a word change for a reason (zoom into the screen, pan to the watch), never the same one on
  two cuts in a row; the heavy `glitch` only where the hook hands over and on the punchline; no punch-ins or hits
  inside a shot. Before sharing, look at the frames around every cut and check that nothing is jarring.
  **Never chop his speech** (his feedback on that version, 3 Dec 2026, relayed, "the most important one": "TJR was saying something and you cut the reel in the
  middle and jumped to another cut; you're cutting from anywhere"). His voice is ONE unbroken run of sound from the
  first word of the hook to the last word of the punchline: no word, filler or pause taken out of the middle. At
  most one join, in a silence, between two whole sentences of the same story (hook question to answer). Every
  picture change sits in a pause or at a sentence end; B-roll is a picture over his running voice. End in a real
  pause after the last word: if he runs straight into the next sentence (R1's "book a PJ somewhere"), end on an
  earlier line. Measure the loudness at the start, the join, every change and the end, then transcribe the finished
  file and check that every sentence is whole. If a moment only works with a cut in the sound, pick another moment.
  The full recipe is the user's `tjr-reel-editing` skill (4-7 picture changes at least 2 s apart, heavy glitch
  twice at most, B-roll never over the hook or the punchline, the subtitle word growing in 80 ms early
  (`"sub_pop": [0.82, 0.92]`, `"sub_lead": 0.08`) with two or three key words white and bigger (`"emph"`), headline
  under 7 words); follow it, except its transition sounds: the no-whoosh rule below stands. The version made this
  way (`R1_worst_part_of_being_rich`, 19.5 s, 7 picture changes, ends on "another tennis chain", the swear word
  audible but not on screen) is waiting for his verdict; don't make the other Reels until
  he says so. The old dark letterboxed frame (headline, one
  landscape panel, a small subtitle under it) is still there without `"frame"`. Avoid shots with big brand logos
  (the Salomon and Harley-Davidson shirts in the Pokemon and kitchen clips). Full Kick VODs can't be downloaded from
  a cloud session, only his Kick clips. Footage only from TJR's own sources (kick.com/tjr, YouTube @TJRTrades and
  @TRichesTrades), never another page's edit; TJR clearly on screen; `#TJR` in the caption; no logos or
  watermark: his Kick stream carries a sponsor badge bottom-right and sometimes an overlay strip along the bottom,
  so every `"crop"` leaves them out. No AI footage, voice or host. What works there: TJR on camera with one strong
  money, discipline or mindset line; funny live moments; car brags with him in shot. Avoid: car footage without
  TJR, "POV" hooks, big-loss stories, his parents, the $700K trade, TJR Island, "market open 24 hours", the $240K
  Stake win. The trading page is new and not open yet: files and a private download page only.
- Before calling a clip done, run `reels\frame_check.py <campaign>` and look at its contact sheets: the face and
  the action must be fully visible at every sampled point.
- **Watch the whole clip before sharing it** (the user, 3 Dec 2026, on E1: "The face is stuck on the second reel,
  why dont you see it yourslef and then share"). A streamer's webcam can hang on one frame for hours while the game
  goes on (Emerome's did for her whole stream), and five still frames can't show it. `frame_check.py` now watches the
  facecam panel through the full length, two frames a second, and reports a camera that barely changes for 5 s or
  for half the clip. When the footage has no live face (camera frozen or off, or a cartoon avatar such as
  MoomooClover's), never show the frozen one: pick a stretch where the camera is live, or set `"cam": false` so the
  fill look shows the game from the headline down. Check the camera in the source before picking the moment.
- Page host (`reels\host.py`): rules.json `"host": true / false` decides per campaign; missing or null = the page's
  default in `hosts\<channel>\host.json`: **on for every clip of all three pages, campaign and organic** (Loot,
  Echo, Cammy; Instagram had cut @clipscartell's reach for unoriginal content). Read `host_note` and the brief first
  (some ban added edits, overlays, music or AI voices): such a campaign gets `"host": false`. Every rules.json,
  organic ones included, names its channel. The host is our own character, never a
  streamer's face or voice. On campaign posts it is captions-only; a host voice only on organic posts with
  `"host_voice": true` and no `ai_voice_banned`, and then with the AI label. Its setup lines state only what
  happens in the clip.
- **Gameplay + trailer clips follow H4, the robot arena edit** (the user's call, 5 Dec 2026, relayed from his
  Marathon chat: "H4, the robot arena edit, is the reference for future edits"; it followed "add some fully action
  scene in the start that grabs the viewer and after that 5-6 seconds start the trailer" and "Do all four like
  this"). For a campaign whose footage is the publisher's gameplay recordings plus its trailers (no streamer),
  every clip is built with `reels\action_trailer.py` (the full recipe is at the top of that file) and has:
  - a clear, well-lit firefight with the hits visible from the first frame, in the middle of the 9:16 picture: no
    dead first second, no walking up to the fight. Exploring, looting, menus, weapon inspection, gun-sight views
    and dark rooms are not openings; a recording without such a stretch gives no clip (say so instead of padding);
  - the headline in its box from the first frame: what the gameplay shows, two short lines, a number only when
    the footage shows it;
  - about 5 s (4.5 to 9) of that gameplay as one unbroken shot at normal speed, nothing slowed or repeated; it
    may run longer when the trailer shot is short;
  - ONE zoom of under half a second into **ONE unbroken shot of a cinematic** (his rule, 5 Dec 2026, relayed from
    his Marathon chat, translated from Hindi: "after the transition, don't keep any cut in the cinematic shots; it
    looks very bad and it will take viewers out of that tension"). No cut inside it, the trailer's own fast cuts
    included; bright and moving, 4.5 s or more. The 9:16 crop holds still or pans smoothly with the subject and
    never jumps: a jump inside a shot reads as a cut (`action_trailer.py` refuses one in the trailer part; the old
    clips' crop jumps were part of what he saw). A trailer's shots are mostly 1 to 3 s, so pick its long camera
    moves; `shots.py` is fooled both ways by flashes and whips, so look at every frame around each doubtful point
    before trusting a shot (the Bishop shots that hold: Short 1 13.45-25.9, Short 2 5.1-10.85, 15.9-22.15,
    23.95-30.95, 39.4-46.2, 46.6-53.0). Dark, even trailer stretches scored 79 and 74: pick a brighter one. No
    other added cut, no transition sound;
  - the campaign's ending line on screen for about the last 3 s, off faces, worded from the brief only;
  - the campaign's own soundtrack from first frame to last, the gameplay's sound low under it (-11 dB) and out by
    the zoom, the cinematic's own score off;
  - 11 to 16 s in all: 14 to 16 when the unbroken shot is long enough, about 11 or 12 when it is 5 to 7 s (more
    gameplay and less trailer rather than a second shot); never 10 s or under, never over 20;
  - its own gameplay recording, its own stretch of trailer and its own soundtrack: no footage shared between
    clips, and a clip that is already posted is never re-cut or reused (`"posted": true` in the spec).
  Gameplay cut out of a developer interview (Marathon's "Dev Insight" videos: a developer on camera, gameplay cut
  in for a few seconds with the voice running over it) is used only as a gameplay-only stretch, never a developer's
  face or voice, with `"game_sound": false` (soundtrack only). `"set_aside": true` keeps a clip the user took out
  on disk and out of every run (H1, after "don't use they break the shield ... scene"); `"track_db"` turns down a
  soundtrack section mastered so loud that the first note peaked over full scale (`finish.py` now fails that).
  `predict.py` scores these clips on whether the picture keeps moving, not on cuts (`"unbroken": true` in the
  edit.json entry, which `action_trailer.py` writes): his rule leaves no cut to count, and on the old count H4
  itself scored 75 and H7 77. A shot that stands still still loses points; the soundtrack is not counted as
  movement. He was told on the review page (Version 15) and can ask for the old count back.
  **What Marathon taught, for every campaign** (the user, 6 Dec 2026; the full list is the trailer-clips skill):
  - Campaign rules first: footage only from the campaign's own library (confirm the folder is this campaign's),
    its required ending line and hashtags, gameplay in the first 3 s when the brief asks.
  - Search ALL the footage folders, every video, before saying there is no good gameplay (relayed: "out of so
    much videos in the drive you cant find engaging gameplay"; the fights for H6 and H7 were in the Dev Insight
    videos, not the B-roll folder).
  - The first-3-seconds test on every clip before he sees it: would I keep watching while scrolling? When the
    subject is not clear at a glance (a blurry creature behind sparks), open on the clearest action instead.
  - Check what is already posted before offering clips: no fight and no trailer shot from a posted clip is used
    again; a scene he rejects is set aside and not offered again.
  - Say the limits up front: Reels must be over 10 seconds, and a landscape source filled to 9:16 is enlarged
    and looks softer than the original.
  No host, no logo, no AI; a frame only when that campaign's rules ask for one. `"cuts": true` is set because the
  campaign asks for the one join; every other page rule stands. Before showing a clip: its first 3 s frame by
  frame, every frame of the zoom, the trailer shot from its first frame to its last for anything that reads as a
  cut, the ending line on its brightest frames, and the usual checks. The Marathon clips' spec (H1 to H8) is in that campaign's `plan\action_trailer.json`.
- **Clips from finished creator videos: short, hook first, then the scene** (the user's words, 6 Dec 2026, on the
  first Marvel Contest of Champions batch, which ran 26 to 51 s as unbroken stretches: "who watches 50 seconds
  clips? ... remake the clips and in the first 3 seconds use the hook like whoa or if the streamer got in an
  accident in the game and if he killed someone and after that 3 seconds transit the clip to the whole" scene).
  For a campaign whose footage is finished creator edits or stream reactions (MCOC's approved folder): the
  scene's biggest moment first, 2 to 3 s (a shout, a K.O., a reveal card; never a still picture with silence),
  with the text hook on screen from frame 1; ONE smooth push-in dissolve of 0.4 s (not ffmpeg's `xfade=zoomin`,
  which dips to one flat colour and reads as a flash to black on dark pictures); then the scene that moment came
  from as ONE unbroken stretch, ending on its payoff. 15 to 20 s in all, never a 30 to 50 s stretch. The
  original sound is never overlapped or chopped: the hook's sound ends in a pause, the scene's sound starts with
  its picture. A source's own caption box stays covered through the zoom. Scored with `"cuts": true` and
  `"unbroken": true`. This replaces the no-cold-open default **for such campaigns**; streamer clips on the fill
  look keep one unbroken take until he says otherwise. The MCOC remake (M1 to M7,
  `campaigns\mcoc_bloxclips\analysis\build_mcoc2.py`) is waiting for his verdict; if a campaign's Shorts minimum is 30 s, these go to
  Reels and TikTok only. His variant, 6 Dec 2026 ("what if we show trailer at first and then show the gameplay with
  the creator?", then "yes do it for all of them but all of them should be different not even one take has to
  repeat"): ONE whole shot of the campaign's own trailer with the text hook, the same zoom, then the creator's scene
  unbroken; no trailer second and no creator second in two clips (`build_mcoc3.py` checks it). The trailer shot
  must match what the scene pays off (the guide rejects a hook the video never pays off): where the trailer has
  nothing about a clip's subject, say so and keep that clip hook-first. Then (his words, 6 Dec 2026: "the trailer
  doesnt have to be under 3 seconds, i was talking aboutthe hook earlier for 3 seconds"): the 3 seconds are for the
  text hook, not the trailer. The trailer opener may run about 6-8 s, several of its own shots in a row, split where
  nobody speaks so its lines stay whole, with the hook on screen from frame 1; about 22-25 s in all
  (`build_mcoc4.py`: M4, M2, M5; M1, M3, M6 stay hook-first). Also waiting for his verdict.
- No whoosh or other transition sound on cuts, in any clip, reel or short.
- Lip sync must be exact. YouTube windows are cut with `reels\hls_window.py` (fetch_windows.py does it), never
  yt-dlp `--download-sections`: with YouTube's separate video/audio streams that left the picture up to 6 s behind
  the voice. Check a doubtful window with `reels\av_offset.py` / `audio_offset.py`.
- Streamer clips (layout `stack`; @frameloots uses the fill look instead, see above): facecam full-width on top, the WHOLE game frame below (never cropped), the
  streamer's own small facecam inside the game left as it is, not blurred: a blurred box looks broken.
- **Continuous cuts by default** (the user's call, 1 Dec 2026: "why are you cutting in between"): every clip is ONE
  unbroken stretch of the source, starting a few seconds before the action so it makes sense and ending right after
  the reaction (20-45 s for streams): no cold open, no pauses, ums or sentences removed from the middle, no jump
  cuts, no zoom punch-ins between beats. Since the second round of feedback ("cuts and joins in the middle") it is
  also ONE CAMERA SHOT: edited footage (a TV broadcast, a fan compilation) has camera cuts and dissolves of its own,
  so pick the stretch inside one shot (`reels\shots.py <campaign>` lists them; if a moment needs two shots, pick
  another moment), and `edit_viral.py` cuts it out and renders it in one go (no beat-by-beat joins; it refuses a
  clip whose beats aren't one contiguous stretch unless the clip has `"cuts": true`, only when a campaign asks).
  `frame_check.py` flags any camera change inside a finished clip (the facecam panel on stack clips; a game's own
  cutscene cuts don't count). `speech_edit.py` and `hype_moments.py` do this unless a campaign asks otherwise
  (`--tighten`, `--cold-open`). The edit is still real: hook in frame 1, word captions (where the brief
  allows), the right layout, the stretch chosen by eye. Pick moments by looking at timestamped sheets, not scores
  alone; when a stretch scores low, pick a livelier stretch rather than cutting into it.
- **Posting route: by hand in the platforms' own tools, never the API** (the user's rules, 2 Dec 2026). Instagram
  Reels go up through Meta Business Suite ("API posts got almost no reach": A2, E2 and E2b sat at 0-1 views while
  Business Suite posts got normal reach). YouTube Shorts go up through YouTube Studio in his Chrome ("And don't use
  API. I don't think it's working, we have uploaded three reels through API and each one has zero or one views").
  So: no `post_api.py` uploads, publishes or timed posts on either platform, and no YouTube scheduling through the
  API. For each post prepare the exact full-quality file plus its text (Instagram: caption; YouTube: title and
  description) on a download page, or drive Business Suite / YouTube Studio through Claude in Chrome when the
  session has it, after his yes; then watch read-only for the post and report its link and go-live time.
  `post_api.py` refuses to post for a channel unless `channels.json` gives it `"post_via": {"instagram": "api"}` /
  `{"youtube": "api"}`, set only when he says so. Reading results through the APIs is still fine.
- **Instagram's AI content label: off** (the user's rule, 2 Dec 2026: "And also don't use AI content. Don't select
  AI content on Instagram reel."). Posting pages and steps don't tell him to switch the label on, and it is not
  set on his Reels. He was told once what that risks: Instagram asks for the label on realistic AI-made pictures
  and video (the @loudclipps room frame D is one), and can add the label itself or limit a post that leaves it
  off. Say it again, once, before a post that shows an AI-made person (the @frameloots reaction video): that case
  is the clearest one under Instagram's rule. This replaces "carries the AI label" wherever it appears above for
  Instagram Reels; YouTube's altered-content setting is a separate question and has not been decided.
- Don't post, schedule, submit or join anything without the user's yes for that action.
- Channels are listed in `channels.json` (start from `channels.example.json`); every campaign folder names its
  channel in `rules.json`. Never post a campaign on a channel outside its niche, and never schedule on another
  channel's account.

## Frames (channels with a desk `frame` in channels.json)
- The desk frame is for **gameplay, trailers and cinematics** only. Screen recordings and website/app/product
  promos render without it: set `"layout": "wide"` (or `"full"`) on each clip in `edit.json`.
- Every gameplay/trailer clip for a desk-frame channel, campaign and organic, plays on the desk frame with the OLED
  look: `frames\setup_main` (blue desk, the main frame) and `frames\setup_red` (red desk, a variant). `edit_viral.py`
  picks them from `channels.json` (`frame`, `frame_variants`): the variant lands on every 5th clip, never two in a
  row. Don't set a `frame` or a non-setup `layout` in `edit.json` unless the brief needs full-screen footage.
- OLED look: `"oled"` in edit.json, 0-1.5, default and approved value **1.0**. It also dims the room ~18% and adds a
  soft glow in the footage's colours on the wall and desk only; the black bezel and monitor body stay black (a lit
  band along the screen's edge looks fake). Keep the room's LED strip as it is in the photo.
- The rooms are real Unsplash photos (free licence), not the user's own room: never say "my setup" in captions.
  Don't redraw or regenerate them. To rebuild: `reels\make_photo_frame.py 8_blue_desk setup_main` and
  `reels\make_photo_frame.py 7_red_desk setup_red`. `make_setup_frame.py` would overwrite nothing (it writes
  `setup_drawn` by default).
- A channel with no `frame` in `channels.json` renders without one.
- **@loudclipps green-screen frame: D** (the user's pick, 2 Dec 2026: "Use frame D ... Keep D as the one to use").
  `reels\frames\real\loud_green_d.png`: a vertical near-black room (1152x2048) with a landscape green screen at
  x 45-1107, y 657-1239 (measurements and the three spares A-C in `loud_green.json`). `reels\screen_frame.py`
  puts a clip on it (`"layout": "screen"` in edit.json; `edit_viral.py` calls it): the green keyed out with a
  tolerance (it is about 4, 250, 8, not exact #00FF00), the clip fitted to the slightly wider-than-16:9 screen
  without stretching (`"crop_y"` picks the band of a vertical clip: the screen is landscape, so a phone shot shows
  only about a third of its height), the green floor glow replaced by light in the clip's own colours, the hook
  above the screen and the host with its line below it, no text on the screen. First made for the Strangers clip
  ("Put Strangers on D", 2 Dec 2026). His picks on that preview, the pattern for the next clip on the frame: no
  host (`"host": false`; "remove host") and a big eye-catching hook (`"hook_style": "big"`: the same words in big
  capitals on two or three lines above the screen, key words yellow; "make hooks that catch people eyes"), with
  the wording still taken only from the campaign's own text list when it has one. The kept version is
  `E2d_b_biggest_flex` ("HEARING THIS LIVE IS MY BIGGEST FLEX"); it is not posted. No clip goes out on the frame
  until he has seen it and that campaign's rules have been checked for AI-made backgrounds.
  The picture is AI-generated (his own, made in ElevenLabs): never on a campaign whose rules ban AI visuals.
