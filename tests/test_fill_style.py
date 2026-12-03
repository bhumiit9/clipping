"""The fill look (facecam on top, game filling below, captions on the game): the @frameloots Instagram default since
2 Dec 2026. Caption cards, the hook's lines, which clips get the look, and finish.py's checks on its layout.
No rendering; under a second.

    .venv/bin/python tests/test_fill_style.py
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
import fill_style as fs  # noqa: E402
import finish  # noqa: E402

WORDS = [[10.0, 10.3, "This"], [10.3, 10.5, "game"], [10.5, 10.9, "is"], [10.9, 11.0, "just"],
         [11.0, 11.2, "fucking"], [11.2, 11.4, "rage"], [11.4, 11.7, "mate."],
         [13.0, 13.4, "No!"], [13.5, 13.9, "actual"], [13.9, 14.2, "rage"], [14.2, 14.5, "mate!"]]


class Cards(unittest.TestCase):
    def setUp(self):
        self.cards = fs.cards(WORDS, 10.0, 6.0)

    def test_swear_word_is_never_shown_and_ends_the_card(self):
        shown = {w for c in self.cards for w in c["words"]}
        self.assertNotIn("FUCKING", shown)
        self.assertIn(["JUST"], [c["words"] for c in self.cards])        # not "JUST RAGE" across the gap

    def test_one_card_at_a_time(self):
        spans = sorted(c["t"] for c in self.cards)
        for a, b in zip(spans, spans[1:]):
            self.assertLessEqual(a[1], b[0] + 1e-6, (a, b))

    def test_at_most_three_words_and_inside_the_caption_width(self):
        for c in self.cards:
            self.assertLessEqual(len(c["words"]), 3)
            self.assertTrue(fs.fits(c["words"]), c["words"])
        self.assertFalse(fs.fits(["ACTUAL", "RAGE", "MATE!"]))            # the card that used to reach the buttons

    def test_a_full_stop_starts_a_new_card(self):
        self.assertIn(["NO!"], [c["words"] for c in self.cards])

    def test_a_lone_article_before_a_hidden_word_goes_with_it(self):
        words = [[0.0, 0.2, "hey"], [0.2, 0.4, "yo,"], [0.4, 0.6, "how"], [0.6, 0.8, "the"], [0.8, 1.0, "hell"],
                 [1.0, 1.2, "my"], [1.2, 1.4, "car"], [1.4, 1.6, "get"]]
        shown = [c["words"] for c in fs.cards(words, 0.0, 5.0)]
        self.assertNotIn(["THE"], shown)
        self.assertIn(["MY", "CAR", "GET"], shown)

    def test_violent_words_are_dropped(self):
        cards = fs.cards([[0.0, 0.3, "he"], [0.3, 0.6, "shot"], [0.6, 0.9, "me"]], 0.0, 5.0)
        self.assertNotIn("SHOT", {w for c in cards for w in c["words"]})


class CaptionPlace(unittest.TestCase):
    """Captions sit on the game, never in its centre (the user's standing rule, 2 Dec 2026)."""

    def test_low_is_the_lower_edge_of_the_visible_game_above_the_apps_caption(self):
        y = fs.CAP_AT["low"]
        self.assertGreater(y - 55, fs.GAME_Y)                              # on the game
        self.assertLessEqual(y + 46 + 9, finish.SAFE_BOTTOM)               # the biggest word and its outline fit
        visible_mid = (fs.GAME_Y + finish.SAFE_BOTTOM) / 2
        self.assertGreater(y - 55, visible_mid + 150)                      # well clear of the centre

    def test_top_is_along_the_games_top_edge(self):
        y = fs.CAP_AT["top"]
        self.assertGreaterEqual(y - 46 - 9, fs.GAME_Y)
        self.assertLess(y + 55, (fs.GAME_Y + finish.SAFE_BOTTOM) / 2 - 150)


class GameCrop(unittest.TestCase):
    CAM = [0.757, 0.72, 0.243, 0.28]

    def test_full_height_by_default(self):
        gx, gy, gw, gh = fs.game_crop({"game_x": 600}, 1920, 1080, 950, self.CAM)
        self.assertEqual((gy, round(gh)), (0, 1080))
        self.assertAlmostEqual(gw / gh, fs.W / 950, places=3)

    def test_zoom_lets_the_top_strip_and_the_side_cam_stay_out(self):
        gx, gy, gw, gh = fs.game_crop({"game_zoom": 1.16, "game_y": 140, "game_x": 300}, 1920, 1080, 950, self.CAM)
        self.assertEqual(gy, 140)                               # the chat strip along the top is out
        self.assertLessEqual(gy + gh, 1080 + 1e-6)
        self.assertLess(gx + gw, self.CAM[0] * 1920)            # so is the streamer's own cam
        self.assertAlmostEqual(gw / gh, fs.W / 950, places=3)   # the panel's shape: nothing is stretched

    def test_the_crop_never_leaves_the_source(self):
        gx, gy, gw, gh = fs.game_crop({"game_zoom": 1.3, "game_y": 900, "game_x": 5000}, 1920, 1080, 950, self.CAM)
        self.assertLessEqual(gx + gw, 1920 + 1e-6)
        self.assertLessEqual(gy + gh, 1080 + 1e-6)


class Hook(unittest.TestCase):
    def test_marks_and_emoji_are_removed_and_long_hooks_break_in_two(self):
        self.assertEqual(fs.hook_lines({"hook": "Lacy: back to *61%* 😭"}), ["LACY: BACK", "TO 61%"])
        self.assertEqual(fs.hook_lines({"hook": "Lacy *lost it*"}), ["LACY LOST IT"])

    def test_given_lines_win(self):
        self.assertEqual(fs.hook_lines({"hook": "x", "hook_lines": ["Lacy got wasted", "and he lost it"]}),
                         ["LACY GOT WASTED", "AND HE LOST IT"])


class Wants(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_a_fill_clip_and_a_plain_stack_clip(self):
        (self.root / "rules.json").write_text(json.dumps({"channel": "no-such-channel"}))
        self.assertTrue(fs.wants(self.root, {"layout": "fill"}))
        self.assertFalse(fs.wants(self.root, {"layout": "stack"}))       # the channel doesn't ask for the fill look
        self.assertFalse(fs.wants(self.root, {"layout": "full"}))

    def test_beats_that_jump_are_refused(self):
        clip = {"id": "x", "beats": [{"src": "a", "start": 0, "end": 5}, {"src": "a", "start": 9, "end": 12}]}
        with self.assertRaises(SystemExit):
            fs.take(self.root, clip)


class HostCircle(unittest.TestCase):
    """What sits in the corner circle: the page's reaction video (AI-generated) or the drawn host."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.hosts, fs.hostmod.HOSTS = fs.hostmod.HOSTS, self.tmp
        d = self.tmp / "page"
        (d / "reactions").mkdir(parents=True)
        (d / "reactions" / "shock.mp4").write_bytes(b"x")
        (d / "host.json").write_text(json.dumps({"name": "Loot", "default_on": True, "circle_video": "reactions/shock.mp4",
                                                 "circle_crop": [1, 2, 3]}))

    def tearDown(self):
        fs.hostmod.HOSTS = self.hosts
        shutil.rmtree(self.tmp, ignore_errors=True)

    def pick(self, clip, **rules):
        return fs.host_circle(self.tmp, {"id": "c", **clip}, {"channel": "page", **rules}, True)

    def test_the_ai_reaction_video_is_never_the_default(self):
        self.assertIsNone(self.pick({}))                                 # no AI content on the page's clips
        self.assertIsNone(self.pick({"host_circle": True}))
        hc = self.pick({"host_circle": "ai"})                            # only when the clip asks for it
        self.assertTrue(hc["ai"])
        self.assertEqual(hc["crop"], [1, 2, 3])

    def test_a_campaign_that_bans_ai_gets_it_only_when_the_clip_asks(self):
        self.assertIsNone(self.pick({}, ai_visuals_banned=True))
        self.assertIsNone(self.pick({"host_circle": True}, ai_visuals_banned=True))
        self.assertTrue(self.pick({"host_circle": "ai"}, ai_visuals_banned=True)["ai"])

    def test_drawn_host_and_off(self):
        hc = self.pick({"host_circle": "drawn"}, ai_visuals_banned=True)
        self.assertNotIn("video", hc)
        self.assertTrue(str(hc["talk"]).endswith("talk.png"))
        self.assertIsNone(self.pick({"host_circle": False}))
        self.assertIsNone(self.pick({}, host=False))                     # the campaign's host is off
        self.assertIsNone(self.pick({"host_circle": True}, host=False))  # the AI video is opt-in per clip


class FinishChecks(unittest.TestCase):
    FACE = {"card": "face", "protected": "face", "box": [0, 0, 1080, fs.HOOK_TOP]}

    def test_the_look_passes(self):
        cards = [{"card": "hook", "box": [240, 535, 840, 673]},
                 {"card": "cap_0_0", "box": [300, 1010, 780, 1118], "t": [1.0, 2.0]},
                 {"card": "handle", "box": [450, 1393, 630, 1489]},
                 {"card": "host_talk", "box": [48, 738, 284, 974], "t": [0.35, 3.7]},
                 {"card": "endcard", "box": [182, 763, 898, 890], "t": [19.3, 20.5]}, self.FACE]
        fail, _ = finish.check_layout(cards, ["instagram"])
        self.assertEqual(fail, [])

    def test_text_under_the_host_circle_at_the_same_time_fails(self):
        cards = [{"card": "host_talk", "box": [48, 738, 284, 974], "t": [0.35, 3.7]},
                 {"card": "endcard", "box": [182, 763, 898, 890], "t": [2.0, 3.0]}, self.FACE]
        fail, _ = finish.check_layout(cards, ["instagram"])
        self.assertTrue(any("page host" in f for f in fail), fail)

    def test_a_hook_on_the_face_or_a_caption_in_the_button_column_fails(self):
        fail, _ = finish.check_layout([{"card": "hook", "box": [240, 300, 840, 420]}, self.FACE], ["instagram"])
        self.assertTrue(any("facecam" in f for f in fail), fail)
        fail, _ = finish.check_layout([{"card": "cap_0_0", "box": [60, 1010, 1020, 1118], "t": [1, 2]}], ["instagram"])
        self.assertTrue(any("button column" in f for f in fail), fail)


if __name__ == "__main__":
    unittest.main()
