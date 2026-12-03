"""A clip on a green-screen room frame (reels/screen_frame.py; @loudclipps' frame D, the user's pick on 2 Dec 2026):
the green is keyed out cleanly, the room keeps no green light of its own, and a campaign that bans AI visuals is
refused. No rendering; about a second.

    .venv/bin/python tests/test_screen_frame.py
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "reels"))
import screen_frame as sf  # noqa: E402


class RoomLayers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.lay = sf.room_layers("loud_green_d", cls.tmp)
        cls.room = np.asarray(Image.open(cls.lay["room"])).astype(int)
        cls.glow = np.asarray(Image.open(cls.lay["glow"]).convert("L")).astype(int)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_the_screen_is_a_clean_hole_and_the_room_is_solid(self):
        x0, y0, x1, y1 = self.lay["screen"]
        alpha = self.room[..., 3]
        self.assertEqual(int(alpha[y0 + 8:y1 - 8, x0 + 8:x1 - 8].max()), 0)          # the clip shows through all of it
        self.assertEqual(int(alpha[:y0 - 8].min()), 255)                              # wall above: untouched
        self.assertEqual(int(alpha[y1 + 8:].min()), 255)                              # floor below: untouched
        self.assertEqual((self.room.shape[1], self.room.shape[0]), (sf.W, sf.H))

    def test_no_green_is_left_in_the_room(self):
        r, g, b = self.room[..., 0], self.room[..., 1], self.room[..., 2]
        self.assertLessEqual(int((g - np.maximum(r, b)).max()), 3)

    def test_the_glow_is_on_the_room_only(self):
        x0, y0, x1, y1 = self.lay["screen"]
        self.assertEqual(int(self.glow[y0:y1, x0:x1].max()), 0)
        self.assertGreater(int(self.glow[y1 + 60:y1 + 400].max()), 100)               # the floor below the screen is lit


class Rules(unittest.TestCase):
    def test_a_campaign_that_bans_ai_visuals_is_refused(self):
        root = Path(tempfile.mkdtemp())
        try:
            (root / "rules.json").write_text(json.dumps({"channel": "loudclipps", "ai_visuals_banned": True}))
            with self.assertRaises(SystemExit) as e:
                sf.render(root, {"id": "x", "layout": "screen", "beats": [{"src": "a", "start": 0, "end": 5}]})
            self.assertIn("AI visuals", str(e.exception))
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_only_screen_clips_are_taken(self):
        self.assertTrue(sf.wants({"layout": "screen"}))
        self.assertFalse(sf.wants({"layout": "full"}))


if __name__ == "__main__":
    unittest.main()
