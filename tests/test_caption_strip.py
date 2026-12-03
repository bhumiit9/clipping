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

    def test_bar_under_the_picture(self):
        # full / wide layouts: the picture ends at the bar, the bar ends above the apps' caption block
        self.assertLessEqual(ev.BAR_Y + ev.STRIP_H, ev.SAFE_BOTTOM)
        self.assertGreaterEqual(ev.BAR_Y - ev.W, 200)                  # the wide layout's square still fits
        pic = {"card": "picture", "protected": "action", "box": [0, 0, 1080, ev.BAR_Y]}
        hook_on_pic = {"card": "hook", "box": [200, 300, 880, 400]}
        hook_in_bar = {"card": "hook", "box": [200, ev.BAR_Y + 30, 880, ev.BAR_Y + 90]}
        fail, _ = finish.check_layout([pic, hook_on_pic], ["instagram"])
        self.assertTrue(any("hook covers" in f for f in fail), fail)
        fail, _ = finish.check_layout([pic, hook_in_bar], ["instagram"])
        self.assertEqual(fail, [])

    def test_no_violent_words_on_screen(self):
        import shutil
        import tempfile
        tmp = Path(tempfile.mkdtemp())
        try:
            words = [[0.0, 0.3, "Okay."], [1.0, 1.3, "Mine's"], [1.3, 1.6, "violent"], [1.6, 1.9, "Nabs,"],
                     [3.0, 3.3, "let's"], [3.3, 3.6, "go."]]
            out = ev.timed_caption_pngs(tmp, "t", words, 0.0, 1.0, 5.0)
            self.assertTrue(out)
            self.assertTrue(all(z <= 1.0 or a >= 2.9 for _p, a, z in out), out)   # nothing shown 1.0-2.9 s
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_no_explicit_words_on_screen(self):
        import shutil
        import tempfile
        self.assertTrue(ev.explicit("S**T") and ev.explicit("Hell,") and ev.explicit("fucking"))
        self.assertFalse(ev.explicit("class") or ev.explicit("shell") or ev.explicit("hello"))
        tmp = Path(tempfile.mkdtemp())
        try:
            words = [[0.0, 0.3, "damn"], [0.3, 0.6, "he"], [0.6, 0.9, "big"], [1.0, 1.3, "that's"],
                     [1.3, 1.6, "a"], [1.6, 1.9, "big"], [2.0, 2.3, "boy."]]
            out = ev.timed_caption_pngs(tmp, "e", words, 0.0, 1.0, 5.0)
            self.assertTrue(out)
            self.assertTrue(all(a >= 0.9 for _p, a, _z in out), out)       # "damn he big" never shown
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_finish_fails_text_on_the_host(self):
        char = {"card": "host_idle", "box": [64, 1364, 180, 1480]}
        line = {"card": "host_intro", "box": [220, 1401, 891, 1450]}
        beside = {"card": "hook", "box": [220, 1383, 860, 1464]}
        on_it = {"card": "hook", "box": [150, 1383, 860, 1464]}
        fail, _ = finish.check_layout([char, line, beside], ["instagram"])
        self.assertEqual(fail, [])
        fail, _ = finish.check_layout([char, on_it], ["instagram"])
        self.assertTrue(any("overlaps the page host" in f for f in fail), fail)

    def test_finish_fails_two_texts_at_once(self):
        hook = {"card": "hook", "box": [242, 1383, 848, 1464], "t": [0.0, 3.2]}
        nxt = {"card": "host_intro", "box": [220, 1401, 891, 1450], "t": [3.2, 5.4]}
        late = {"card": "host_intro", "box": [220, 1401, 891, 1450], "t": [3.1, 5.4]}
        fail, _ = finish.check_layout([hook, nxt], ["instagram"])
        self.assertEqual(fail, [])                                  # back to back: one line at a time
        fail, _ = finish.check_layout([hook, late], ["instagram"])
        self.assertTrue(any("over each other" in f for f in fail), fail)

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
