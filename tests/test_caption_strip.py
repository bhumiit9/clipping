"""The caption strip (default since 1 Dec 2026): captions and the hook get their own bar between the facecam and the
game, and finish.py fails any text that sits on the face or the gameplay. No rendering; under a second.

    .venv/bin/python -m unittest tests/test_caption_strip.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "reels"))
import edit_viral as ev  # noqa: E402
import finish  # noqa: E402


class Strip(unittest.TestCase):
    def test_strip_sits_between_facecam_and_game(self):
        cam = [0.01, 0.0, 0.25, 0.26]                           # a 1920x1080 stream's facecam, top left
        old = ev.stack_geometry(1920, 1080, cam)
        g = ev.stack_geometry(1920, 1080, cam, ev.STRIP_H)
        self.assertEqual(g["game_y"] - g["seam"], ev.STRIP_H)  # a gap exactly the strip's height
        self.assertEqual(g["game_h"], old["game_h"])            # the whole game frame, never cropped
        self.assertLess(g["cam_h"], old["cam_h"])               # the facecam panel gives up the room
        self.assertGreaterEqual(g["top"], 200)
        self.assertLessEqual(g["game_y"] + g["game_h"], 1500)    # still above the apps' caption block

    def test_finish_fails_text_on_face_or_game(self):
        face = {"card": "face", "protected": "face", "box": [61, 200, 1019, 760]}
        game = {"card": "game", "protected": "action", "box": [0, 892, 1080, 1500]}
        strip = {"card": "strip", "box": [0, 760, 1080, 892]}
        ok = {"card": "cap_0_3", "box": [473, 807, 605, 850]}
        on_face = {"card": "hook", "box": [200, 600, 880, 700]}
        on_game = {"card": "cap_1_2", "box": [300, 1300, 780, 1380]}
        fail, _ = finish.check_layout([face, game, strip, ok], ["instagram"])
        self.assertEqual(fail, [])
        fail, _ = finish.check_layout([face, game, strip, on_face, on_game], ["instagram"])
        self.assertTrue(any("hook covers the facecam" in f for f in fail), fail)
        self.assertTrue(any("cap covers the gameplay" in f for f in fail), fail)


if __name__ == "__main__":
    unittest.main()
