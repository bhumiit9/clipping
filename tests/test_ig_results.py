"""End-to-end test of reels/ig_results.py against a mock Graph API on 127.0.0.1 (no token, no network).

Runs the real script in a throwaway copy of the project: pages through /media, drops a metric the mock refuses,
matches reels to clips (by media id, and by date + caption), survives the campaign folder being deleted, records
a Content Rewards payout, builds the playbook, commits learn/ to a scratch git repo, and checks that the token
is written nowhere.

    .venv/bin/python -m unittest tests/test_ig_results.py      (Windows: .venv\\Scripts\\python.exe -m unittest ...)
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

REPO = Path(__file__).resolve().parents[1]
TOKEN = "TEST-TOKEN-must-never-be-written-1234567890"
IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime.now(timezone.utc)
T_OLD = NOW - timedelta(days=5)        # judged posts
T_YOUNG = NOW - timedelta(hours=2)     # still growing
T_OUT = NOW - timedelta(days=200)      # outside --days 90


def ts(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%S+0000")


MEDIA = [
    {"id": "m1", "caption": "POV: the keeper saw it coming", "media_type": "VIDEO", "media_product_type": "REELS",
     "permalink": "https://www.instagram.com/reel/AAA111/", "timestamp": ts(T_OLD), "like_count": 50, "comments_count": 4},
    {"id": "m2", "caption": "This free kick broke the stadium\n\n#football", "media_type": "VIDEO",
     "media_product_type": "REELS", "permalink": "https://www.instagram.com/reel/BBB222/", "timestamp": ts(T_OLD),
     "like_count": 9, "comments_count": 1},
    {"id": "m9", "caption": "a photo", "media_type": "IMAGE", "media_product_type": "FEED",
     "permalink": "https://www.instagram.com/p/PPP999/", "timestamp": ts(T_OLD)},
    {"id": "m3", "caption": "Posted by hand, no plan", "media_type": "VIDEO", "media_product_type": "REELS",
     "permalink": "https://www.instagram.com/reel/CCC333/", "timestamp": ts(T_YOUNG), "like_count": 1, "comments_count": 0},
    {"id": "m0", "caption": "too old", "media_type": "VIDEO", "media_product_type": "REELS",
     "permalink": "https://www.instagram.com/reel/OLD000/", "timestamp": ts(T_OUT)},
]
INSIGHTS = {"m1": {"views": 12000, "reach": 9000, "likes": 50, "comments": 4, "shares": 80, "saved": 30,
                   "total_interactions": 164, "ig_reels_avg_watch_time": 7400, "ig_reels_video_view_total_time": 88800000},
            "m2": {"views": 900, "reach": 800, "likes": 9, "comments": 1, "shares": 2, "saved": 0,
                   "total_interactions": 12, "ig_reels_avg_watch_time": 3100, "ig_reels_video_view_total_time": 2790000},
            "m3": {"views": 150, "reach": 140, "likes": 1, "comments": 0, "shares": 0, "saved": 0,
                   "total_interactions": 1, "ig_reels_avg_watch_time": 2500, "ig_reels_video_view_total_time": 375000}}
REFUSED = "follows"   # the mock refuses this one, like the API does for some media
SEEN: list[str] = []


class Graph(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code: int, body: dict) -> None:
        raw = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        SEEN.append(u.path)
        if q.get("access_token") != TOKEN:
            return self.send(400, {"error": {"message": "Invalid OAuth access token.", "code": 190}})
        parts = u.path.strip("/").split("/")[1:]          # drop the version
        if parts == ["me", "accounts"]:
            return self.send(200, {"data": [{"name": "Page", "instagram_business_account": {"id": "1784", "username": "testchan"}}]})
        if parts == ["1784", "media"]:
            page = MEDIA[2:] if q.get("after") == "c1" else MEDIA[:2]
            paging = {"cursors": {"after": "c1"}, "next": "https://graph.facebook.com/next"} if not q.get("after") else {}
            return self.send(200, {"data": page, "paging": paging})
        if len(parts) == 2 and parts[1] == "insights" and parts[0] in INSIGHTS:
            want = q["metric"].split(",")
            if REFUSED in want:
                return self.send(400, {"error": {"code": 100, "message": f"(#100) metric[{want.index(REFUSED)}] must be one of "
                                                 "the following values: views, reach, likes, comments, shares, saved"}})
            vals = INSIGHTS[parts[0]]
            return self.send(200, {"data": [{"name": m, "period": "lifetime", "values": [{"value": vals[m]}]}
                                            for m in want if m in vals]})
        return self.send(404, {"error": {"message": "unknown path " + u.path}})


class IgResultsTest(unittest.TestCase):
    def setUp(self):
        self.srv = HTTPServer(("127.0.0.1", 0), Graph)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.tmp = Path(tempfile.mkdtemp(prefix="clipper-test-"))
        shutil.copytree(REPO / "reels", self.tmp / "reels", ignore=shutil.ignore_patterns("__pycache__", "frames"))
        shutil.copy(REPO / ".gitignore", self.tmp / ".gitignore")
        (self.tmp / "channels.json").write_text(json.dumps([{"id": "testchan", "instagram": "testchan"}]))
        c = self.tmp / "campaigns" / "goals"
        (c / "plan").mkdir(parents=True)
        (c / "rules.json").write_text(json.dumps({"channel": "testchan",
                                                  "platforms": {"instagram": {"per_1k": 1.5, "min_payout": 3}}}))
        (c / "edit.json").write_text(json.dumps([
            {"id": "01_keeper", "hook": "POV: the keeper saw it *coming*", "layout": "full",
             "beats": [{"src": "s", "start": 0, "end": 2, "text": "x"}, {"src": "s", "start": 5, "end": 7.5}]},
            {"id": "02_free_kick", "hook": "This free kick broke the stadium", "layout": "speaker", "frame": None,
             "beats": [{"src": "s", "start": 10, "end": 12}]}]))
        day = T_OLD.astimezone(IST).strftime("%Y-%m-%d")
        (c / "plan" / "posts.json").write_text(json.dumps([
            {"id": "p1", "file": "clips/01_keeper.mp4", "date": day, "time": "20:30", "platforms": ["instagram"],
             "caption": "something else entirely"},          # matched by media id from scheduled.json
            {"id": "p2", "file": "clips/02_free_kick.mp4", "date": day, "time": "23:00", "platforms": ["instagram"],
             "caption": "This free kick broke the stadium\n\n#football"}]))   # matched by date + caption
        (c / "scheduled.json").write_text(json.dumps([{"id": "p1", "platform": "instagram", "media_id": "m1",
                                                       "url": "https://www.instagram.com/reel/AAA111/"}]))
        for cmd in (["init", "-q"], ["config", "user.email", "t@example.invalid"], ["config", "user.name", "t"]):
            subprocess.run(["git", "-C", str(self.tmp), *cmd], check=True)
        self.env = {**os.environ, "CLIPPER_API_TEST_BASE": f"http://127.0.0.1:{self.srv.server_port}",
                    "IG_TOKEN__TESTCHAN": TOKEN}

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_tool(self, *args: str, env=None) -> subprocess.CompletedProcess:
        r = subprocess.run([sys.executable, "-P", str(self.tmp / "reels" / "ig_results.py"), *args],
                           cwd=self.tmp, env=env or self.env, capture_output=True, text=True)
        return r

    def test_pull_match_pay_commit(self):
        r = self.run_tool("pull", "all", "--commit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("3 reels pulled", r.stdout)
        self.assertIn("refused (left null): follows", r.stdout)
        brain = self.tmp / "learn" / "testchan"
        posts = {p["media_id"]: p for p in json.loads((brain / "posts.json").read_text())}
        self.assertEqual(set(posts), {"m1", "m2", "m3"})                     # image and too-old reel skipped
        self.assertEqual(posts["m1"]["views"], 12000)
        self.assertEqual(posts["m1"]["avg_watch_s"], 7.4)
        self.assertEqual(posts["m1"]["saves"], 30)
        self.assertNotIn("follows", posts["m1"])                             # refused: left null, never guessed
        self.assertTrue(posts["m3"]["young"])
        self.assertEqual(posts["m1"]["clip"]["clip"], "01_keeper")           # by media id
        self.assertEqual(posts["m2"]["clip"]["clip"], "02_free_kick")        # by date + caption
        self.assertNotIn("clip", posts["m3"])                                # nothing to match
        for k in ("cr_status", "cr_views", "cr_earned", "cr_reason", "cr_checked_at"):
            self.assertIn(k, posts["m1"])                                    # room for the payout
            self.assertIsNone(posts["m1"][k])
        self.assertEqual(len((brain / "history.jsonl").read_text().splitlines()), 3)
        pb = (brain / "playbook.md").read_text()
        self.assertIn("from 3 posts (2 matched", pb)
        self.assertIn("## What paid (Content Rewards)", pb)
        log = subprocess.run(["git", "-C", str(self.tmp), "log", "--name-only", "--format=%s"],
                             capture_output=True, text=True).stdout
        self.assertIn("brain: results for testchan", log)
        self.assertIn("learn/testchan/posts.json", log)

        # campaign folder wiped: the recipe saved on the post keeps it matched
        shutil.rmtree(self.tmp / "campaigns")
        (self.tmp / "campaigns").mkdir()
        r = self.run_tool("cr", "testchan", "https://www.instagram.com/reel/AAA111?igsh=abc", "--status", "paid",
                          "--earned", "18.00", "--views", "12000")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = self.run_tool("cr", "testchan", "https://www.instagram.com/reel/BBB222/", "--status", "rejected",
                          "--reason", "missing #ad")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        pb = (brain / "playbook.md").read_text()
        self.assertIn("from 3 posts (2 matched", pb)
        self.assertIn("1 paid, 1 rejected", pb)
        self.assertIn("earned 18.00", pb)
        self.assertIn("rejected 1x: missing #ad", pb)
        paid = json.loads((brain / "playbook.json").read_text())["paid"]
        self.assertEqual((paid["paid"], paid["rejected"], paid["earned"]), (1, 1, 18.0))

        # a second pull keeps the payout and adds to the history
        r = self.run_tool("pull", "testchan", "--no-build")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        posts = {p["media_id"]: p for p in json.loads((brain / "posts.json").read_text())}
        self.assertEqual(posts["m1"]["cr_status"], "paid")
        self.assertEqual(len((brain / "history.jsonl").read_text().splitlines()), 6)

        # the token is nowhere on disk
        for f in self.tmp.rglob("*"):
            if f.is_file() and ".git" not in f.parts:
                self.assertNotIn(TOKEN, f.read_text(errors="ignore"), f)

    def test_missing_token(self):
        env = {k: v for k, v in self.env.items() if k != "IG_TOKEN__TESTCHAN"}
        r = self.run_tool("pull", "testchan", env=env)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no IG_TOKEN__TESTCHAN set", r.stdout)
        self.assertFalse((self.tmp / "learn" / "testchan" / "posts.json").exists())


if __name__ == "__main__":
    unittest.main()
