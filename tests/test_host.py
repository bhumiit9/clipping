"""reels/host.py: placement, caption room, draft lines, voice rules, the plan check and the brain's host flag.
No rendering (edit_viral.py with the host was checked by eye on the test clips); about a second.

    .venv/bin/python -m unittest tests/test_host.py
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "reels"))
import check_plan  # noqa: E402
import host  # noqa: E402
import learn  # noqa: E402


def box(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


class Placement(unittest.TestCase):
    def test_free_corner_and_safe_zone(self):
        # desk frame: the monitor in the middle and the hook above it; the top-left wall is free
        prot = {"hard": [], "soft": [(20, 640, 1060, 1260), (140, 460, 940, 600)]}
        s = host.place(prot, 400, 120)
        char = (s["x"], s["y"], s["x"] + host.SIZE, s["y"] + host.SIZE)
        bub = (s["bx"], s["by"], s["bx"] + 400, s["by"] + 120)
        self.assertEqual(s["covers"], 0, s)
        for r in (char, bub):
            self.assertGreaterEqual(r[0], host.SAFE_LEFT)
            self.assertGreaterEqual(r[1], host.SAFE_TOP)
            self.assertLessEqual(r[3], host.SAFE_BOTTOM)
            if r[3] > host.H / 2:
                self.assertLessEqual(r[2], host.SAFE_RIGHT)          # the button column
        self.assertEqual(box(bub, host.CAPTION_ROW), 0)

    def test_never_on_a_facecam(self):
        # stack layout filling the screen: facecam panel on top, the streamer's small cam bottom-left of the game
        panel, small = (97, 200, 983, 892), (0, 1250, 300, 1500)
        prot = {"hard": [panel, small], "soft": [(216, 984, 864, 1408)]}
        s = host.place(prot, 420, 160)
        char = (s["x"], s["y"], s["x"] + host.SIZE, s["y"] + host.SIZE)
        bub = (s["bx"], s["by"], s["bx"] + 420, s["by"] + 160)
        for r in (panel, small):
            self.assertEqual(box(char, r), 0, s)
            self.assertEqual(box(bub, r), 0, s)
        width, cx = host.caption_space(s["x"], s["corner"], 712, prot["hard"])
        lo, hi = cx - width / 2, cx + width / 2
        self.assertTrue(hi <= s["x"] or lo >= s["x"] + host.SIZE)     # captions clear of the character ...
        self.assertTrue(lo >= small[2] or hi <= small[0])             # ... and of the small cam
        self.assertGreater(width, 300)

    def test_host_in_the_caption_strip(self):
        # the default since 1 Dec 2026: character and lines inside the strip, the line right after the hook
        tmp = Path(tempfile.mkdtemp())
        try:
            folder = tmp / "page"
            folder.mkdir()
            host.draw_character(folder / "idle.png", style="mic")
            host.draw_character(folder / "talk.png", style="mic", talking=True)
            h = {"cfg": {"name": "Echo", "accent": "#FF3D7F", "signoff": "Follow for more"}, "folder": folder,
                 "lines": {"c1": {"intro": "how is Kameron Marlowe not bigger??", "signoff": "Follow for more"}},
                 "voice": False, "root": tmp, "signoff": True}
            strip = (0, 1356, 1080, 1488)
            plan = host.overlays(h, "c1", tmp, {}, 20.0, 0.0, strip=strip, after=2.5)
            self.assertEqual(plan["corner"], "strip")
            self.assertGreater(plan["strip_free"], 2.5)
            for png, t0, t1, _en, (x, y) in plan["ovs"]:
                from PIL import Image
                w, hh = Image.open(png).size
                self.assertGreaterEqual(y, strip[1])
                self.assertLessEqual(y + hh, strip[3])
                self.assertLessEqual(x + w, host.SAFE_RIGHT)
                if "intro" in png.name:
                    self.assertGreaterEqual(t0, 2.5)                     # after the hook, not over it
                    self.assertGreater(x, plan["x"] + host.STRIP_SIZE)   # beside the character, not on it
            width, cx = host.strip_space(712)
            self.assertGreaterEqual(cx - width / 2, plan["x"] + host.STRIP_SIZE)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_top_corner_keeps_centred_captions(self):
        self.assertEqual(host.caption_space(70, "top-left", 712, []), [712, host.W / 2])


class PageHosts(unittest.TestCase):
    def test_every_page_has_its_own_host(self):
        want = {"frameloots": ("Loot", "chest"), "loudclipps": ("Echo", "mic"), "clipscartell": ("Cammy", "cam")}
        seen = set()
        for ch, (name, style) in want.items():
            cfg = json.loads((REPO / "hosts" / ch / "host.json").read_text())
            self.assertEqual((cfg["name"], cfg.get("style", "chest")), (name, style))
            self.assertEqual(cfg["signoff"], f"Follow @{ch} for more")
            for pose in ("idle", "talk"):
                from PIL import Image
                im = Image.open(REPO / "hosts" / ch / cfg[pose])
                self.assertEqual((im.size, im.mode), ((600, 600), "RGBA"))
            seen.add((cfg["accent"], cfg["body"]))
        self.assertEqual(len(seen), 3)                                  # each page has its own colours

    def test_styles_draw(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            for style in host.STYLES:
                host.draw_character(tmp / f"{style}.png", style=style)
                host.draw_character(tmp / f"{style}_t.png", style=style, talking=True)
                self.assertTrue((tmp / f"{style}.png").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class Lines(unittest.TestCase):
    def test_drafts(self):
        self.assertEqual(host.draft_line("Okay chat, watch this jump. I have one health left."),
                         "Watch what happens on this jump.")
        self.assertEqual(host.draft_line("Alright, I'm going to rob the bank with my friends."),
                         "Watch what happens when they rob the bank with their friends.")
        self.assertEqual(host.draft_line("Let me try to beat it without healing."),
                         "Watch them try to beat it without healing.")
        self.assertEqual(host.draft_line("Nothing quotable here."), "Wait for the end of this one.")


class Rules(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_voice_only_on_organic_posts_that_allow_it(self):
        camp, own = self.tmp / "goals", self.tmp / "own_gaming"
        self.assertFalse(host.voice_allowed(camp, {"host": True, "host_voice": True, "ai_voice_banned": False}))
        self.assertTrue(host.voice_allowed(own, {"host": True, "host_voice": True}))
        self.assertFalse(host.voice_allowed(own, {"host": True, "host_voice": True, "ai_voice_banned": True}))
        self.assertFalse(host.voice_allowed(own, {"host": True}))

    def test_page_defaults(self):
        # every page's host is on for its clips unless a campaign says otherwise (a brief that bans overlays)
        self.assertEqual(host.host_on({"channel": "clipscartell"})[0], True)
        self.assertEqual(host.host_on({"channel": "clipscartell", "host": None})[0], True)
        self.assertEqual(host.host_on({"channel": "clipscartell", "host": False})[0], False)   # a brief forbids it
        self.assertEqual(host.host_on({"channel": "frameloots"})[0], True)
        self.assertEqual(host.host_on({"channel": "loudclipps", "host": None})[0], True)
        self.assertEqual(host.host_on({"channel": "frameloots", "host": False})[0], False)
        self.assertEqual(host.host_on({"channel": "loudclipps", "host": False})[0], False)
        self.assertEqual(host.host_on({"channel": "unknown_page"})[0], False)        # no host for that page
        self.assertEqual(host.host_on({})[0], False)
        (self.tmp / "rules.json").write_text(json.dumps({"channel": "frameloots", "host": False}))
        self.assertIsNone(host.setup(self.tmp))
        template = json.loads((REPO / "campaigns" / "_template" / "rules.json").read_text())
        self.assertIsNone(template["host"])                    # new campaigns follow their page
        self.assertIn("host_note", template)

    def test_clipscartell_campaign_is_captions_only(self):
        camp = self.tmp / "speed_stream"
        self.assertFalse(host.voice_allowed(camp, {"channel": "clipscartell"}))

    def test_plan_check_on_host_voice(self):
        (self.tmp / "clips").mkdir()
        (self.tmp / "clips" / "01_a.mp4").write_bytes(b"")
        (self.tmp / "clips" / "host_used.json").write_text(json.dumps({"01_a": {"host": True, "voice": True}}))
        post = {"file": "clips/01_a.mp4", "caption": "A fine opening line for the feed", "platforms": ["instagram"],
                "date": "2026-12-05", "time": "20:30"}
        res = check_plan.check_post(dict(post), {}, self.tmp)
        self.assertTrue(any(lvl == "FAIL" and "host's voice" in msg for lvl, msg in res), res)
        res = check_plan.check_post(dict(post, organic=True), {}, self.tmp)
        self.assertTrue(any(lvl == "WARN" and "AI label" in msg for lvl, msg in res), res)
        self.assertFalse(any(lvl == "FAIL" and "host" in msg for lvl, msg in res), res)


class Brain(unittest.TestCase):
    def test_host_flag_reaches_the_playbook(self):
        tmp = Path(tempfile.mkdtemp())
        old = learn.ROOT
        try:
            learn.ROOT = tmp
            c = tmp / "campaigns" / "goals"
            (c / "plan").mkdir(parents=True)
            (c / "clips").mkdir()
            (c / "rules.json").write_text(json.dumps({"channel": "frameloots"}))
            posts, rows, used = [], [], {}
            for k in range(8):
                cid = f"{k:02d}_clip"
                url = f"https://www.instagram.com/reel/C{k}/"
                posts.append({"id": f"p{k}", "file": f"clips/{cid}.mp4", "date": "2026-11-20", "time": "20:30",
                              "caption": f"caption {k}", "platforms": ["instagram"]})
                used[cid] = {"host": k % 2 == 0, "voice": False}
                rows.append({"platform": "instagram", "url": url, "posted_at": "2026-11-20 20:30",
                             "caption": f"caption {k}", "views": 1000 * (3 if k % 2 == 0 else 1),
                             "pulled_at": "2026-11-28 10:00"})
            (c / "plan" / "posts.json").write_text(json.dumps(posts))
            (c / "edit.json").write_text(json.dumps([{"id": p["file"][6:-4], "hook": "h", "beats": []} for p in posts]))
            (c / "scheduled.json").write_text(json.dumps([{"id": f"p{k}", "platform": "instagram",
                                                           "url": rows[k]["url"]} for k in range(8)]))
            (c / "clips" / "host_used.json").write_text(json.dumps(used))
            (tmp / "learn" / "frameloots").mkdir(parents=True)
            (tmp / "learn" / "frameloots" / "posts.json").write_text(json.dumps(rows))
            learn.cmd_build("frameloots")
            pb = json.loads((tmp / "learn" / "frameloots" / "playbook.json").read_text())
            hosts = {g["value"]: g for g in pb["groups"] if g["feature"] == "host"}
            self.assertEqual(hosts["on"]["n"], 4)
            self.assertEqual(hosts["off"]["n"], 4)
            self.assertGreater(hosts["on"]["x_usual"], hosts["off"]["x_usual"])
            stored = json.loads((tmp / "learn" / "frameloots" / "posts.json").read_text())
            self.assertTrue(all("host" in r["clip"] for r in stored))           # kept with the results
        finally:
            learn.ROOT = old
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
