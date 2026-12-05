"""Gameplay first, then the trailer (reels/action_trailer.py; the H4 "robot arena" recipe, the user's reference for
these edits since 5 Dec 2026): the crop stays inside the frame, the trailer part is one unbroken shot whose crop
holds or pans and never jumps, the recipe check stops a clip that is too short or too long and points at one that
drifts from the recipe, a posted clip is left alone.
No rendering; under a second.

    .venv/bin/python tests/test_action_trailer.py
"""
from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "reels"))
import action_trailer as at  # noqa: E402

H4 = {"hook": ["ENERGY SHOTS LIGHT UP", "THE WHOLE ROBOT ARENA"],
      "game": ["broll_01_Energy_Weapon_Mayhem", 0.0333, 5.40, 0.5],
      "cine": ["cine_Bishop_Short_2", 23.95, 30.90, [[0, 0.34], [26.1, 0.34, 26.9, 0.42], [27.6, 0.42, 28.6, 0.26]]],
      "trans": ["zoomin", 0.45], "end_s": 3.0,
      "track": ["ost_LP1_19_We_Stole_a_Moon.wav", 2.5, "We Stole a Moon"]}


def spec(**clips):
    return {"end_line": ["Try Marathon for free", "December 8-15"], "game_db": -11, "clips": clips or {"H4": H4}}


class Crop(unittest.TestCase):
    def test_width_is_the_phone_picture(self):
        self.assertEqual(at.crop_w(), 792)

    def test_stays_inside_the_frame(self):
        self.assertEqual(at.crop_x(0.0), 0)
        self.assertEqual(at.crop_x(1.0), 1920 - 792)
        self.assertEqual(at.crop_x(0.5), 564)
        self.assertEqual(at.crop_x(0.36) % 2, 0)

    def test_one_number_is_a_fixed_crop(self):
        self.assertEqual(at.crop_expr(0.5), "564")

    def test_keyframes_step_at_their_source_second(self):
        e = at.crop_expr([[0, 0.5], [22.70, 0.42]], t0=18.50)
        self.assertEqual(e, "'if(lt(t,4.1960),564,410)'")

    def test_a_pan_runs_between_its_two_times(self):
        e = at.crop_expr([[0, 0.5], [12.70, 0.50, 14.40, 0.30]], t0=5.20)
        self.assertIn("clip((t-7.5000)/1.7000,0,1)", e)
        self.assertIn("(564+(180-564)*", e)
        self.assertIn("*(3-2*clip((t-7.5000)/1.7000,0,1))", e)       # eased at both ends

    def test_a_jump_is_found_and_a_pan_that_carries_on_is_not(self):
        self.assertEqual(at.crop_jumps(0.5), [])
        self.assertEqual(at.crop_jumps([[0, 0.34], [26.1, 0.34, 26.9, 0.42], [27.6, 0.42, 28.6, 0.26]]), [])
        self.assertEqual(at.crop_jumps([[0, 0.5], [22.70, 0.42], [23.20, 0.42, 24.0, 0.6]]), [22.70])
        self.assertEqual(at.crop_jumps([[0, 0.5], [12.70, 0.30, 14.40, 0.50]]), [12.70])


class Recipe(unittest.TestCase):
    def test_h4_passes_clean(self):
        self.assertEqual(at.check(spec()), ([], []))
        d1, d2, td, total = at.lengths(H4)
        self.assertAlmostEqual(total, 11.867, places=2)

    def test_too_long_or_too_short_stops(self):
        long = copy.deepcopy(H4); long["cine"][2] = 40.0
        short = copy.deepcopy(H4); short["cine"][2] = 27.0
        self.assertTrue(any("at most 20" in s for s in at.check(spec(A=long))[0]))
        self.assertTrue(any("over 10" in s for s in at.check(spec(A=short))[0]))

    def test_a_missing_ending_line_or_soundtrack_stops(self):
        s = spec(); s["end_line"] = []
        self.assertTrue(at.check(s)[0])
        c = copy.deepcopy(H4); c["track"] = None
        self.assertTrue(any("track" in x for x in at.check(spec(A=c))[0]))

    def test_a_jumping_trailer_crop_stops(self):
        c = copy.deepcopy(H4); c["cine"][3] = [[0, 0.5], [26.0, 0.42], [27.0, 0.58]]
        stop = at.check(spec(A=c))[0]
        self.assertTrue(any("jumps at 26, 27 s" in x and "one unbroken shot" in x for x in stop))

    def test_short_gameplay_is_pointed_at_not_stopped(self):
        c = copy.deepcopy(H4); c["game"] = ["broll_05_Armored_Alien", 29.32, 33.00, 0.5]
        stop, look = at.check(spec(A=c))
        self.assertEqual(stop, [])
        self.assertTrue(any("3.7 s of gameplay" in x for x in look))

    def test_reused_footage_and_soundtrack_are_pointed_at(self):
        b = copy.deepcopy(H4); b["cine"] = ["cine_Bishop_Short_2", 25.0, 31.5, 0.5]
        look = at.check(spec(A=H4, B=b))[1]
        self.assertTrue(any("same recording" in x for x in look))
        self.assertTrue(any("same soundtrack" in x for x in look))
        self.assertTrue(any("overlaps A" in x for x in look))

    def test_a_posted_clip_is_out_of_the_check(self):
        b = dict(copy.deepcopy(H4), posted=True)
        self.assertEqual(at.check(spec(A=H4, B=b)), ([], []))

    def test_a_clip_set_aside_is_out_of_the_check_too(self):
        b = dict(copy.deepcopy(H4), set_aside=True)
        self.assertEqual(at.check(spec(A=H4, B=b)), ([], []))


class Entry(unittest.TestCase):
    def test_edit_entry_is_the_fill_look_without_camera_host_or_logo(self):
        e = at.entry("H4_robot_arena", H4, spec())
        self.assertEqual((e["layout"], e["cam"], e["host"], e["host_circle"], e["handle"]),
                         ("fill", False, False, False, False))
        self.assertEqual(e["hook_lines"], H4["hook"])
        self.assertIs(e["unbroken"], True)
        self.assertEqual(e["end_card"], ["Try Marathon for free", "December 8-15"])
        self.assertEqual(e["end_card_s"], 3.0)
        self.assertEqual(e["beats"], [{"src": "asm_H4_robot_arena", "start": 0.0, "end": 11.867}])
        self.assertEqual(e["parts"]["transition"], ["zoomin", 0.45, 4.917])
        self.assertEqual(e["track"]["game_db"], -11.0)

    def test_gameplay_sound_off_is_written_down(self):
        c = dict(copy.deepcopy(H4), game_sound=False)
        self.assertIsNone(at.entry("X", c, spec())["track"]["game_db"])


if __name__ == "__main__":
    unittest.main()
