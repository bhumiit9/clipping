"""finish.py turns a clip to -14 LUFS with a plain gain whenever the peak then stays under the ceiling, so the
sound's shape is never touched; only a clip whose peak would go over is handed to loudnorm.

    .venv/bin/python tests/test_finish_gain.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "reels"))
import finish  # noqa: E402


class Gain(unittest.TestCase):
    def test_a_loud_clip_is_turned_down_by_a_plain_gain(self):
        self.assertAlmostEqual(finish.gain_fits({"input_i": -7.3, "input_tp": 3.0}), -6.7, places=2)

    def test_a_quiet_clip_with_room_is_turned_up(self):
        self.assertAlmostEqual(finish.gain_fits({"input_i": -19.0, "input_tp": -9.0}), 5.0, places=2)

    def test_a_quiet_clip_with_no_room_goes_to_loudnorm(self):
        self.assertIsNone(finish.gain_fits({"input_i": -20.0, "input_tp": -3.0}))


if __name__ == "__main__":
    unittest.main()
