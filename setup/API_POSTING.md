# Posting through the official APIs (one-time setup)

> **Not the posting route since 2 Dec 2026.** Reels are posted by hand in Meta Business Suite and Shorts by hand in
> YouTube Studio: posts sent through the APIs got almost no views. `post_api.py` refuses to post unless
> `channels.json` gives a channel `"post_via": {"instagram": "api"}` or `{"youtube": "api"}`. The keys below are
> still used for reading results.

`reels\post_api.py` posts approved clips to Instagram and YouTube without a browser and without the 10 MB limit.
You create the keys yourself and put them in `C:\Clipper\.env`; nobody else sees them, and the agent never reads
or prints that file. Meta's and Google's screens change often: if a step doesn't match what you see, look for the
same names (permissions, "Desktop app", "Publish app").

When both parts are done, run `reels\post_api.py check`. It says for each channel whether it is ready.

## Instagram (per Instagram account)

You need: the account set to **professional** (Creator or Business), and **linked to a Facebook Page** you manage.

1. Go to https://developers.facebook.com/, sign in, and create an app (My Apps > Create app). Pick the use case
   for managing content on Instagram. The app stays in development mode: it only ever posts to your own account.
2. In the app, choose the Instagram API setup **with Facebook login** and add these permissions:
   `instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`
   and `instagram_manage_insights`, which `reels\ig_results.py` needs to read each reel's results (views, reach,
   watch time, shares, saves). A token made without it can post but not read results: make a new one.
3. Open Tools > Graph API Explorer, select your app, add the same permissions, press **Generate Access Token**,
   and pick your Page and your Instagram account when asked.
4. Open Tools > Access Token Debugger, paste the token, press **Extend Access Token**. The extended token lasts
   about 60 days.
5. In `C:\Clipper\.env` add one line (channel id in capitals, other characters as `_`):
   `IG_TOKEN__MY_CHANNEL=<the extended token>`
6. `reels\post_api.py check my.channel` should print OK, the posts used in the last 24 hours, and how many
   days the token has left. It warns when fewer than 7 days are left: repeat steps 3-5 then.

If `check` says the token doesn't reach your account, the token was made without picking the Page and the
Instagram account, or the account isn't linked to the Page. A token from "Instagram login" (no Page) is a
different kind and is not supported by this script, because uploading a video file straight from the PC needs
the Facebook-login kind.

## YouTube (one Google project for all channels)

1. https://console.cloud.google.com/ > create a project > APIs & Services > Library > enable
   **YouTube Data API v3**.
2. OAuth consent screen (Google Auth Platform): user type **External**, app name and your email, and add your own
   Google account under Audience > Test users.
3. Press **Publish app** so the status is "In production". Otherwise Google ends the sign-in every 7 days. For an
   app only you use, Google's verification isn't needed; you just see an "unverified app" screen when signing in
   (Advanced > continue).
4. Clients (Credentials) > create a client > type **Desktop app**. Copy its client ID and client secret into
   `C:\Clipper\.env`:
   `YT_CLIENT_ID=...`
   `YT_CLIENT_SECRET=...`
5. `reels\post_api.py yt-auth my.channel` opens Google in your browser. Sign in, pick the channel, allow. The
   script saves the sign-in in `.env` by itself (`YT_REFRESH_TOKEN__MY_CHANNEL`) without showing it.
6. `reels\post_api.py check my.channel` should print OK.

   **No copy of the project on your own computer (cloud session only):** put `YT_CLIENT_ID` and `YT_CLIENT_SECRET`
   in the cloud environment's settings first (step 7), then in a session on that environment Claude runs
   `post_api.py yt-auth my.channel --link` and gives you a Google link. Open it in your browser, sign in, pick the
   channel, allow. The browser then lands on a page that won't load, at an address starting with
   `http://127.0.0.1:8085/?...`; copy that whole address and give it back, and Claude runs
   `post_api.py yt-auth my.channel --finish "<address>"`. That address holds only a one-time code (it works once,
   for a few minutes, and only together with the client secret), not a key. The sign-in is saved in the session's
   `.env` without being shown; open that file yourself, copy the `YT_REFRESH_TOKEN__MY_CHANNEL` value into the
   environment's settings, and it survives new sessions.
7. Posting from a Claude cloud session too: add the same three values (`YT_CLIENT_ID`, `YT_CLIENT_SECRET`,
   `YT_REFRESH_TOKEN__MY_CHANNEL`) as environment variables in that environment's settings, the way the
   `IG_TOKEN__...` keys are set. Never paste them into chat and never commit them.

Each upload sends the finished clip byte for byte, with the title from the plan's `yt_title` (else the hook, else the
caption's first line), the caption as the description and its hashtags as tags, and returns the Short's link
(`https://www.youtube.com/shorts/<id>`) for the Content Rewards submission.

YouTube keeps every upload from a Google project that hasn't passed its **API audit** private, whatever was asked
(projects made after July 2020). `post_api.py` reports such an upload as PRIVATE with a note instead of POSTED. Until
the audit is passed (YouTube API Services, "audit and quota extension" form in the Google Cloud console), make each
Short public in YouTube Studio after upload, or post it there.

## The timer (Instagram only)

YouTube holds a scheduled upload itself. Instagram's API publishes at the moment it is called, so something must
run `post_api.py run` around the post times. On this PC: run `setup\register_poster.ps1` once. It adds a Windows
task that runs every 10 minutes while the PC is on. On macOS/Linux, `setup/register_poster.sh` adds the same
as a cron line. A post whose time passed more than 45 minutes ago is
reported as missed and never posted late.

## Reading results (the learning brain)

`reels\ig_results.py pull all --commit --push` reads every reel's insights with the same `IG_TOKEN__<CH>` tokens
(read-only), updates `learn\<channel>\` and rebuilds the playbooks, then commits `learn\` so the results survive a
wiped machine. In a cloud environment, add the tokens as environment secrets instead of `.env`. Metrics the API
doesn't give for a reel stay empty; nothing is estimated.

## What the API route can't do

- Set a custom cover image on a reel from a file (the cover must be a public web link), add Instagram's own
  music, or pin a comment. Do those in the app if the plan asks for them.
- Post without your yes: `post_api.py approve <campaign>` is run only after you approve the listed posts, and
  any later change to a caption, file or time cancels that approval.
