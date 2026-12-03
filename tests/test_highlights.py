"""highlights.py: the shortlist covers the whole runtime, and the ranked table has no overlaps or repeats."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "reels"))
import highlights as hl  # noqa: E402


def row(i, s, e, score, **more):
    return {"id": i, "start": s, "end": e, "what": "", "why": "", "hook_line": "",
            "scores": {k: score for k in hl.CRITERIA}, **more}


class Highlights(unittest.TestCase):
    def test_peaks_keep_their_distance_and_stay_in_range(self):
        c = np.zeros(600)
        c[[100, 110, 300, 590]] = 1.0
        got = hl.top_peaks(c, 40, 0.05, 50, 500)
        self.assertEqual(len(got), 2)                              # 100/110 are one moment, 590 is out of range
        self.assertTrue(all(50 <= p < 500 for p in got))

    def test_window_is_cut_on_sentences_and_within_the_length(self):
        segs = [{"start": float(t), "end": t + 3.5, "text": "x"} for t in range(0, 200, 4)]
        hype = np.zeros(200)
        hype[100:104] = 1.0
        s, e = hl.window(segs, hype, 100, 15, 45, 0, 200)
        self.assertLess(s, 100 - 8)                                # the setup is in
        self.assertGreater(e, 103)                                 # the reaction is over
        self.assertTrue(15 <= e - s <= 45)
        s2, e2 = hl.window(segs, hype, 100, 15, 45, 95, 200)       # the campaign's allowed range starts at 95
        self.assertGreaterEqual(s2, 95)

    def test_table_drops_overlaps_repeats_and_unscored(self):
        rows = [row("a_01", 100, 130, 9), row("a_02", 120, 150, 8),            # overlaps a_01
                row("b_01", 100, 130, 7),                                      # another video: no overlap
                row("b_02", 500, 530, 8.5, same_as="a_01"),                    # the same play from the other camera
                row("a_03", 900, 930, 6, drop="needs backstory"),
                {"id": "a_04", "start": 1000, "end": 1030, "scores": {}}]
        got = [r["id"] for r in hl.ranked(rows, 10)]
        self.assertEqual(got, ["a_01", "b_01"])
        self.assertEqual(hl.ranked(rows, 1)[0]["score"], 9.0)

    def test_over_usual_marks_a_burst_not_the_level(self):
        x = np.full(600, 5.0) + np.random.default_rng(1).normal(0, 0.2, 600)
        x[300] = 30.0
        o = hl.over_usual(x)
        self.assertEqual(o[300], 1.0)
        self.assertLess(np.median(o), 0.2)


if __name__ == "__main__":
    unittest.main()
