"""frame_check: a facecam that hangs on one frame is reported; a live one is not."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "reels"))
import frame_check as fc  # noqa: E402


class FrozenCam(unittest.TestCase):
    def test_a_live_face_passes(self):
        self.assertIsNone(fc.frozen(np.array([2.1, 3.4, 1.7, 9.0, 4.2] * 14)))

    def test_a_hung_webcam_is_reported(self):
        d = np.array([0.9, 0.2, 0.8, 0.1, 1.4, 0.3] * 13)            # E1: only the encoder's pulse is left
        self.assertIn("frozen", fc.frozen(d))

    def test_five_still_seconds_in_a_row_are_enough(self):
        d = np.array([4.0] * 20 + [0.3] * 10 + [4.0] * 30)
        note = fc.frozen(d)
        self.assertIn("5 s from 10 s", note)

    def test_a_short_pause_is_not_a_freeze(self):
        self.assertIsNone(fc.frozen(np.array([4.0] * 20 + [0.3] * 6 + [4.0] * 30)))

    def test_no_frames_no_note(self):
        self.assertIsNone(fc.frozen(np.zeros(0)))


if __name__ == "__main__":
    unittest.main()
