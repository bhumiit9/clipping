---
name: find-highlights
description: Finds the most engaging highlight moments in a video for short-form clips (Reels, Shorts). Use whenever asked to find highlights, best moments or clip-worthy parts of a video, and before cutting clips from any campaign video.
---

# Find highlights

Goal: pick the moments in a source video most likely to hold viewers as standalone short clips. Return the top 10 unless a different number is asked for.

## Steps

1. Cover the whole video, start to finish. Never sample or stop early; strong moments are often late.
2. Build a timestamped transcript, and also check the audio and picture: volume spikes, laughter, shouting, sudden action, big reactions, on-screen kill feeds or score changes. Some of the best moments have little or no speech.
3. Shortlist at least 25 candidate moments spread across the full runtime.
4. Score each candidate 1-10 on:
   - Hook: do the first 2 seconds stop the scroll?
   - Stands alone: does it make sense with zero context?
   - Peak: a clear funny, shocking, hype, clutch or controversial moment
   - Payoff: ends on the punchline or reaction, doesn't trail off
   - Share value: would someone send it to a friend or comment?
5. Keep the highest scorers. No overlapping clips, and no two clips of the same joke or play.
6. Check every start and end timestamp against the actual footage. Never guess a timestamp.

## How it runs (on the API since 6 Dec 2026)

The judging is done by the Anthropic API, not in the chat (the user: "shift all the thinking ... to api"):
1. `reels\highlights.py scan <campaign> <video> --name <n>` (whole video: transcript, sounds, picture change), then
   `reels\highlights.py pick <campaign> --name <n>` (30 candidates over the full runtime, each with lines and a
   timestamped contact sheet). Steps 1-3 below.
2. `reels\brain.py highlights <campaign> --name <n>[,<n2>]`: the model scores every candidate on the five points,
   corrects start and end, drops what breaks a rule, marks repeats across the list, then checks the top ones'
   start and end against frames and words. Writes `plan\highlights.json` and `analysis\highlights.md`. Steps 4-6.
3. Read the list, then hand it to the user. Nothing is cut until he approves it; `brain.py plan <campaign>
   --approved <ids>` drafts the edit for the ones he picks.
Without an API key, step 2 stops and says so: tell the user; judge in the chat only if he asks.

## What to look for by niche

- Gaming: clutches, multi-kills, fails, glitches, rage, funny voice chat, big wins and losses.
- Streamers, podcasts, IRL: hot takes, arguments, confessions, punchlines, awkward or shocked reactions.
- Movies, TV, celebrities, music: iconic lines, reveals, emotional peaks, unexpected moments.

## Clip rules

- 15-45 seconds each, unless the campaign rules say otherwise. Campaign rules always win.
- Start just before the setup, end right after the payoff.

## Output

A ranked table with: rank, start-end timestamps, length, what happens, why it will hold viewers, score, suggested on-screen hook line.

If there are fewer strong moments than asked for, say so and list only the strong ones. Do not pad. Do not cut anything until the list is approved.
