"""post_api.py YouTube Shorts: the upload sends the finished file as-is with title, description and hashtags from the
plan, returns the Short's URL, and says so when YouTube keeps an upload private. No network: http is faked.

    .venv/bin/python tests/test_post_api_youtube.py
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "reels"))
import post_api as pa  # noqa: E402


class Shorts(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.clip = self.tmp / "L1.mp4"
        self.clip.write_bytes(b"\x00\x00\x00\x18ftypmp42 finished file bytes")
        self.calls = []
        self._http, self._acc, self._log = pa.http, pa.yt_access, pa.log_set
        pa.yt_access = lambda ch: "tok"
        pa.log_set = lambda *a, **k: None

    def tearDown(self):
        pa.http, pa.yt_access, pa.log_set = self._http, self._acc, self._log
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_post(self, privacy, ahead=False):
        def fake(method, url, **kw):
            self.calls.append((method, url, kw))
            if method == "POST":
                return {}, {"Location": "https://upload.example/session"}
            return {"id": "abc123", "status": {"privacyStatus": privacy}}, {}
        pa.http = fake
        when = datetime.now(pa.IST) + (timedelta(hours=5) if ahead else timedelta(minutes=-1))
        post = {"id": "L1", "date": when.strftime("%Y-%m-%d"), "time": when.strftime("%H:%M"), "file": "clips/L1.mp4",
                "hook": "Lacy: back to *61%* <wow>",
                "caption": "Lacy finished GTA 6... back to 61% 😭\n\n#Lacy #GTA6 #GTAVI"}
        it = {"post": post, "clip": self.clip, "channel": "frameloots", "chan": {"youtube": "@frameloots"},
              "when": when, "folder": self.tmp}
        return pa.yt_post(it)

    def test_upload_as_is_with_title_tags_and_url(self):
        res = self.run_post("public")
        meta = json.loads(self.calls[0][2]["body"])
        self.assertEqual(meta["snippet"]["title"], "Lacy: back to 61% wow")
        self.assertEqual(meta["snippet"]["tags"], ["Lacy", "GTA6", "GTAVI"])
        self.assertIn("#Lacy #GTA6 #GTAVI", meta["snippet"]["description"])
        self.assertEqual(self.calls[1][2]["body"], self.clip.read_bytes())       # the finished file, byte for byte
        self.assertEqual(res["url"], "https://www.youtube.com/shorts/abc123")
        self.assertEqual(res["status"], "posted")

    def test_kept_private_is_reported(self):
        res = self.run_post("private")
        self.assertEqual(res["status"], "private")
        self.assertIn("API audit", res["note"])

    def test_scheduled_upload(self):
        res = self.run_post("private", ahead=True)
        meta = json.loads(self.calls[0][2]["body"])
        self.assertIn("publishAt", meta["status"])
        self.assertEqual(res["status"], "scheduled")


if __name__ == "__main__":
    unittest.main()
