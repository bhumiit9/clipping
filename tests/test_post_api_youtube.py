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


class RemoteSignIn(unittest.TestCase):
    """yt-auth --link / --finish: the sign-in for a cloud session, with the browser on another machine."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._root, self._http, self._secret = pa.ROOT, pa.http, pa.secret
        pa.ROOT = self.tmp
        pa.secret = lambda name, ch=None: {"YT_CLIENT_ID": "cid.apps.example", "YT_CLIENT_SECRET": "shh"}.get(name) or \
            __import__("os").environ.get(f"{name}__{pa.ch_key(ch)}" if ch else name)

    def tearDown(self):
        pa.ROOT, pa.http, pa.secret = self._root, self._http, self._secret
        __import__("os").environ.pop("YT_REFRESH_TOKEN__FRAMELOOTS", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_link_then_finish(self):
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            pa.yt_auth_link("frameloots")
        out = buf.getvalue()
        self.assertIn("redirect_uri=http%3A%2F%2F127.0.0.1%3A8085", out)
        self.assertIn("client_id=cid.apps.example", out)
        self.assertNotIn("shh", out)                                    # the client secret is never printed
        state = json.loads((self.tmp / ".env.yt_auth_state").read_text())["state"]
        calls = []

        def fake(method, url, **kw):
            calls.append((method, url, kw))
            if url == pa.G_TOKEN and (kw.get("form") or {}).get("grant_type") == "authorization_code":
                return {"refresh_token": "REFRESH-123", "access_token": "a"}, {}
            if url == pa.G_TOKEN:
                return {"access_token": "a"}, {}
            return {"items": [{"snippet": {"customUrl": "@frameloots"}}]}, {}
        pa.http = fake
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            pa.yt_auth_finish("frameloots", f"http://127.0.0.1:8085/?state={state}&code=4/abc&scope=x")
        out = buf.getvalue()
        self.assertEqual(calls[0][2]["form"]["code"], "4/abc")
        self.assertEqual(calls[0][2]["form"]["redirect_uri"], "http://127.0.0.1:8085")
        self.assertIn("YT_REFRESH_TOKEN__FRAMELOOTS=REFRESH-123", (self.tmp / ".env").read_text())
        self.assertNotIn("REFRESH-123", out)                            # the token is saved, never shown
        self.assertIn("@frameloots", out)

    def test_wrong_attempt_is_refused(self):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            pa.yt_auth_link("frameloots")
        with self.assertRaises(SystemExit):
            pa.yt_auth_finish("frameloots", "http://127.0.0.1:8085/?state=someone-elses&code=4/abc")


class PostingRoute(unittest.TestCase):
    """Posts go up by hand (Business Suite, YouTube Studio), never through the API: the user's rule, 2 Dec 2026."""

    def setUp(self):
        self.channels = pa.channels

    def tearDown(self):
        pa.channels = self.channels

    def test_off_by_default_and_on_only_per_channel_and_platform(self):
        pa.channels = lambda: {"a": {"id": "a"}, "b": {"id": "b", "post_via": {"youtube": "api"}}}
        self.assertIn("YouTube Studio", pa.api_posting_off("a", "youtube"))
        self.assertIn("Meta Business Suite", pa.api_posting_off("a", "instagram"))
        self.assertIsNone(pa.api_posting_off("b", "youtube"))
        self.assertIsNotNone(pa.api_posting_off("b", "instagram"))
        self.assertIsNotNone(pa.api_posting_off(None, "instagram"))

    def test_do_post_sends_nothing_when_off(self):
        pa.channels = lambda: {"a": {"id": "a"}}
        sent = []
        old_ig, old_yt = pa.ig_post, pa.yt_post
        pa.ig_post = pa.yt_post = lambda it: sent.append(it)
        try:
            it = {"post": {"id": "X", "date": "2026-12-02", "time": "10:00", "file": "clips/x.mp4"}, "platform": "youtube",
                  "channel": "a", "folder": Path("campaigns/none"), "when": datetime.now(pa.IST), "state": "waiting", "block": None}
            self.assertFalse(pa.do_post(it))
        finally:
            pa.ig_post, pa.yt_post = old_ig, old_yt
        self.assertEqual(sent, [])


if __name__ == "__main__":
    unittest.main()
