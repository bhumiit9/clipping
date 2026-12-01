"""One unbroken stretch per clip (the user's call, 1 Dec 2026): edit_viral.py renders a clip's beats as one take and
refuses joins; shots.py finds camera cuts and dissolves inside footage. No rendering; under a second.

    .venv/bin/python tests/test_one_take.py
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "reels"))
import edit_viral as ev  # noqa: E402
import shots  # noqa: E402


class OneTake(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "rules.json").write_text(json.dumps({"channel": "loudclipps"}))

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def beats(self, *spans, src="a"):
        return [{"src": src, "start": a, "end": b, "zoom": [1.0, 1.0], "words": [[a, a + 0.2, "hi"]]} for a, b in spans]

    def test_contiguous_beats_become_one_take(self):
        take = ev.one_take({"id": "c"}, self.beats((10.0, 13.0), (13.0, 18.5), (18.5, 30.0)), self.root)
        self.assertEqual((take["start"], take["end"], take["src"]), (10.0, 30.0, "a"))
        self.assertNotIn("words", take)

    def test_a_join_is_refused(self):
        with self.assertRaises(SystemExit):
            ev.one_take({"id": "c"}, self.beats((10.0, 13.0), (15.0, 20.0)), self.root)
        b = self.beats((10.0, 13.0), (13.0, 20.0))
        b[1]["zoom"] = [1.0, 1.1]                                     # a punch-in reads as a cut
        with self.assertRaises(SystemExit):
            ev.one_take({"id": "c"}, b, self.root)

    def test_cuts_only_when_asked(self):
        self.assertIsNone(ev.one_take({"id": "c", "cuts": True}, self.beats((10.0, 13.0), (15.0, 20.0)), self.root))


class Shots(unittest.TestCase):
    @staticmethod
    def scene(fx, fy, phase):
        """A smooth picture (real footage is smooth at 64x36, unlike pixel noise)."""
        y, x = np.mgrid[0:shots.SH, 0:shots.SW].astype(np.float32)
        return 128 + 90 * np.sin(x / fx + phase) * np.cos(y / fy - phase)

    def test_hard_cut_and_dissolve(self):
        rng = np.random.default_rng(1)
        a, b, c = self.scene(5, 4, 0.0), self.scene(3, 7, 1.7), self.scene(8, 3, 3.1)
        noise = lambda im: im + rng.normal(0, 0.5, im.shape)  # noqa: E731
        seq = [noise(a) for _ in range(40)]                                   # shot 1
        seq += [noise(b) for _ in range(40)]                                  # hard cut at 4.0 s
        seq += [b * (1 - k / 10) + c * k / 10 for k in range(1, 11)]          # dissolve over 1 s (8.0-9.0 s)
        seq += [noise(c) for _ in range(40)]
        found = shots.detect(np.array(seq, dtype=np.float32))
        self.assertEqual([k for _, k in found], ["cut", "dissolve"], found)
        self.assertAlmostEqual(found[0][0], 4.0, delta=0.15)
        self.assertAlmostEqual(found[1][0], 8.5, delta=0.7)

    def test_one_shot_with_movement_has_no_cut(self):
        rng = np.random.default_rng(2)
        seq = [self.scene(5, 4, k * 0.02) + rng.normal(0, 1.0, (shots.SH, shots.SW)) for k in range(120)]  # a pan
        self.assertEqual(shots.detect(np.array(seq, dtype=np.float32)), [])


if __name__ == "__main__":
    unittest.main()
