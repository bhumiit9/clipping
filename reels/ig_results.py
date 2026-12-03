r"""Pull every posted Reel's results through the Instagram Graph API, feed them to the learning loop, and keep the
brain (learn\) in git so it survives this machine being wiped. Read-only on Instagram: it never posts or edits.

usage: ig_results.py pull <channel|all> [--days 90] [--no-build] [--commit] [--push]
       ig_results.py cr <channel> <reel url> --status paid|pending|rejected [--earned 4.20] [--views 1800]
                        [--reason "why it was rejected"]
       ig_results.py commit [--push]                commit (and push) learn\ as it is now

pull, per channel (all = every channel in channels.json with an "instagram" handle):
  1. token from IG_TOKEN__<CH> (the same secret post_api.py posts with: an environment variable, or a line in the
     project's .env, which is read here and never printed or written anywhere else). <CH> = channel id in capitals,
     other characters as _ (loudclipps -> LOUDCLIPPS).
  2. every Reel posted in the last --days days (default 90), with its insights: views, reach, likes, comments,
     shares, saves, follows, total interactions and average watch time where the API gives them. A metric the API
     refuses for a reel is left null, never estimated.
  3. learn\<channel>\pulled_<date>_api.json in learn.py's format, then `learn.py add` (latest numbers per reel)
     and a line per reel in learn\<channel>\history.jsonl (every pull kept, so growth over time can be read).
  4. `learn.py build`: matches each reel to the clip that made it (scheduled.json media id or link, else date and
     caption), saves that recipe on the post, and rewrites playbook.md / playbook.json / priors.json.
  5. --commit commits learn\ (results history, playbooks, lessons); --push also pushes the current branch.
     Tokens are never in learn\: nothing from the API's request URLs or headers is written.

cr: records a Content Rewards result for one reel (status, earned, counted views, reason), so the playbook learns
what paid, not only what got views. The browser side (channel-review skill) reads them off the submissions page.

Hosts contacted: graph.facebook.com only (and github through git when --push is given).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # scripts here run with python -P
import learn  # noqa: E402
import post_api as api  # noqa: E402

ROOT = HERE.parent
BRAIN = ROOT / "learn"
IST = api.IST
# Media insights metrics for Reels (Graph API v22+; "plays" was replaced by "views"). Any the API refuses for a
# given reel are dropped for the rest of the run and left null.
METRICS = ["views", "reach", "likes", "comments", "shares", "saved", "total_interactions", "follows",
           "ig_reels_avg_watch_time", "ig_reels_video_view_total_time"]
FIELDS = "id,caption,media_type,media_product_type,permalink,timestamp,like_count,comments_count"


def _values(j: dict) -> dict:
    """{metric: number} from an insights response (lifetime values, or total_value in newer responses)."""
    out = {}
    for d in j.get("data", []):
        v = (d.get("values") or [{}])[0].get("value")
        out[d["name"]] = v if v is not None else (d.get("total_value") or {}).get("value")
    return out


def insights(media_id: str, tok: str, refused: set[str]) -> dict:
    """{metric: value} for one reel. A metric the API refuses is dropped (for the rest of the run) and the call
    retried. Graph names the bad one as metric[<index>]; when it doesn't, each metric is asked for alone, so one
    bad metric can't hide the rest. (The error text often lists every valid metric, so a name in it proves nothing.)"""
    url = f"{api.GRAPH}/{api.VER}/{media_id}/insights"
    want = [m for m in METRICS if m not in refused]
    while want:
        try:
            j, _ = api.http("GET", url, params={"metric": ",".join(want), "access_token": tok})
            return _values(j)
        except api.ApiError as e:
            if not str(e).startswith("400"):
                raise
            idx = re.search(r"metric\[(\d+)\]", str(e))
            if idx and int(idx.group(1)) < len(want):
                refused.add(want[int(idx.group(1))])
                want = [m for m in want if m not in refused]
                continue
            out = {}
            for m in want:
                try:
                    j, _ = api.http("GET", url, params={"metric": m, "access_token": tok})
                    out.update(_values(j))
                except api.ApiError as e2:
                    if not str(e2).startswith("400"):
                        raise
                    refused.add(m)
            return out
    return {}


def reels(uid: str, tok: str, since: datetime):
    """Every Reel on the account posted after `since`, newest first (paged with the `after` cursor)."""
    after = None
    while True:
        params = {"fields": FIELDS, "limit": 50, "access_token": tok}
        if after:
            params["after"] = after
        j, _ = api.http("GET", f"{api.GRAPH}/{api.VER}/{uid}/media", params=params)
        page = j.get("data", [])
        for m in page:
            ts = parse_ts(m.get("timestamp"))
            if ts and ts < since:
                return
            if m.get("media_product_type") == "REELS" or (m.get("media_type") == "VIDEO" and "/reel/" in (m.get("permalink") or "")):
                yield m
        after = ((j.get("paging") or {}).get("cursors") or {}).get("after")
        if not page or not after or not (j.get("paging") or {}).get("next"):
            return


def parse_ts(s: str | None) -> datetime | None:
    try:
        return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z")
    except Exception:  # noqa: BLE001
        return None


def row(m: dict, ins: dict, now: datetime) -> dict:
    ts = parse_ts(m.get("timestamp"))
    avg_ms, total_ms = ins.get("ig_reels_avg_watch_time"), ins.get("ig_reels_video_view_total_time")
    return {"platform": "instagram", "url": m.get("permalink"), "media_id": m.get("id"),
            "posted_at": ts.astimezone(IST).strftime("%Y-%m-%d %H:%M") if ts else None,   # learn.py reads IST hours
            "caption": m.get("caption") or "",
            "views": ins.get("views"), "reach": ins.get("reach"),
            "likes": ins.get("likes", m.get("like_count")), "comments": ins.get("comments", m.get("comments_count")),
            "shares": ins.get("shares"), "saves": ins.get("saved"), "follows": ins.get("follows"),
            "interactions": ins.get("total_interactions"),
            "avg_watch_s": round(avg_ms / 1000, 2) if isinstance(avg_ms, (int, float)) else None,
            "total_watch_s": round(total_ms / 1000) if isinstance(total_ms, (int, float)) else None,
            "young": bool(ts and now - ts < timedelta(hours=48)), "source": "graph_api"}


def pull(channel: str, chan: dict, days: int, build: bool) -> int:
    tok, uid = api.ig_account(channel, chan)
    now = datetime.now(timezone.utc)
    refused: set[str] = set()
    rows = []
    for m in reels(uid, tok, now - timedelta(days=days)):
        rows.append(row(m, insights(m["id"], tok, refused), now))
        time.sleep(0 if api._test else 0.2)   # gentle on the rate limit
    folder = BRAIN / channel
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(IST)
    pulled = folder / f"pulled_{stamp:%Y-%m-%d}_api.json"
    pulled.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    learn.cmd_add(channel, pulled)
    with (folder / "history.jsonl").open("a", encoding="utf-8") as h:   # every pull, for growth curves
        for r in rows:
            h.write(json.dumps({"pulled_at": stamp.strftime("%Y-%m-%d %H:%M"), **{k: r[k] for k in (
                "url", "media_id", "views", "reach", "likes", "comments", "shares", "saves", "follows",
                "avg_watch_s", "total_watch_s")}}, ensure_ascii=False) + "\n")
    print(f"@{chan.get('instagram')}: {len(rows)} reels pulled"
          + (f"; metrics the API refused (left null): {', '.join(sorted(refused))}" if refused else ""), flush=True)
    if build and rows:
        learn.cmd_build(channel)
    return len(rows)


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)


def commit(push: bool, what: str) -> None:
    git("add", "--", "learn")
    staged = git("diff", "--cached", "--name-only", "--", "learn").stdout.split()
    if not staged:
        print("brain: nothing new to commit")
    else:
        r = git("commit", "-m", f"brain: {what} ({datetime.now(IST):%Y-%m-%d %H:%M} IST)", "--", "learn")
        print(("brain: committed " + f"{len(staged)} files") if r.returncode == 0 else "brain: commit failed: " + r.stderr.strip()[-300:])
        if r.returncode != 0:
            sys.exit(1)
    if push:
        branch = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
        for wait in (0, 2, 4, 8, 16):
            time.sleep(wait)
            r = git("push", "-u", "origin", branch)
            if r.returncode == 0:
                print(f"brain: pushed to {branch}")
                return
        sys.exit("brain: push failed: " + r.stderr.strip()[-300:])


def cmd_cr(channel: str, url: str, opts: dict) -> None:
    status = opts.get("--status")
    if status not in ("paid", "pending", "rejected"):
        sys.exit("--status must be paid, pending or rejected")
    store = BRAIN / channel / "posts.json"
    rows = learn.load(store, [])
    key = learn.post_key(url)
    hit = next((r for r in rows if learn.post_key(r.get("url")) == key), None)
    if not hit:
        sys.exit(f"{url} isn't in learn/{channel}/posts.json yet: pull the channel first")
    hit.update({"cr_status": status, "cr_checked_at": datetime.now(IST).strftime("%Y-%m-%d %H:%M")})
    for flag, field, conv in (("--earned", "cr_earned", float), ("--views", "cr_views", int), ("--reason", "cr_reason", str)):
        if flag in opts:
            hit[field] = conv(opts[flag])
    store.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{channel}: {url} -> {status}" + (f", earned {hit.get('cr_earned')}" if hit.get("cr_earned") is not None else ""))


def main() -> None:
    a = sys.argv[1:]
    flags = {"--no-build", "--commit", "--push"}
    opts, pos, i = {}, [], 0
    while i < len(a):
        if a[i] in flags:
            opts[a[i]] = True
        elif a[i].startswith("--"):
            opts[a[i]] = a[i + 1] if i + 1 < len(a) else ""
            i += 1
        else:
            pos.append(a[i])
        i += 1
    if pos[:1] == ["pull"] and len(pos) == 2:
        api.read_env()
        chans = api.channels()
        names = [c for c, v in chans.items() if v.get("instagram")] if pos[1] == "all" else [pos[1]]
        failed = []
        for ch in names:
            if ch not in chans:
                sys.exit(f"no channel {ch} in channels.json")
            try:
                pull(ch, chans[ch], int(opts.get("--days", 90)), not opts.get("--no-build"))
            except api.ApiError as e:
                failed.append(ch)
                print(f"{ch}: {e}", flush=True)
        if opts.get("--commit") or opts.get("--push"):
            commit(bool(opts.get("--push")), f"results for {', '.join(c for c in names if c not in failed) or 'no channel'}")
        if failed:
            sys.exit(f"not pulled: {', '.join(failed)}")
    elif pos[:1] == ["cr"] and len(pos) == 3:
        cmd_cr(pos[1], pos[2], opts)
        learn.cmd_build(pos[1])
    elif pos[:1] == ["commit"]:
        commit(bool(opts.get("--push")), "update")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
