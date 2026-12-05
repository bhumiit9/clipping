"""predict.py's pacing for a clip made of unbroken shots (reels/action_trailer.py: gameplay, one join, one shot of
a trailer; the user's rule of 5 Dec 2026 is no cut in the cinematic part). Without cuts to count, pacing asks whether
the picture is alive: steady heavy movement is fine, a shot that stands still is not, and the soundtrack never
counts as life. No video is read; under a second.

    .venv/bin/python tests/test_predict_unbroken.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "reels"))
import predict  # noqa: E402

FPS = predict.FPS


def feats(moved: np.ndarray, join_s: float) -> dict:
    n = len(moved)
    cut = np.full(n, 0.1); cut[int(join_s * FPS)] = 0.8
    g = np.full((predict.SH, predict.SW), 120.0, np.float32)
    return {"n": n, "dur": n / FPS, "motion": moved * 20, "moved": moved, "cut": cut,
            "luma": np.full(n, 110.0), "contrast": np.full(n, 45.0), "db": np.full(n, -16.0),
            "first": g, "last": g, "active": np.ones((predict.SH, predict.SW), bool)}


def score(moved, **clip):
    real = predict.features
    predict.features = lambda path: feats(np.asarray(moved, float), 5.0)
    try:
        base = {"layout": "fill", "hook": "ENERGY SHOTS LIGHT UP THE WHOLE ROBOT ARENA", "end_card": ["a", "b"],
                "beats": [{"src": "asm", "start": 0.0, "end": len(moved) / FPS}]}
        return predict.score_clip(Path("x.mp4"), dict(base, **clip), {}, {})
    finally:
        predict.features = real


class Unbroken(unittest.TestCase):
    def test_steady_heavy_movement_is_alive(self):
        moving = np.full(12 * FPS, 0.5)                       # a firefight: half the picture changes every frame
        plain, marked = score(moving), score(moving, unbroken=True)
        self.assertLess(plain["parts"]["pacing"], 60)         # counted as "no cut and no clear movement"
        self.assertGreaterEqual(marked["parts"]["pacing"], 95)
        self.assertFalse([w for w in marked["weak"] if "stands still" in w["why"]])

    def test_a_shot_that_stands_still_counts_against_it_even_with_music(self):
        m = np.full(12 * FPS, 0.5); m[6 * FPS:] = 0.01        # the trailer shot is a still picture, the track plays on
        r = score(m, unbroken=True)
        self.assertLess(r["parts"]["pacing"], 80)
        self.assertTrue(any("stands still" in w["why"] for w in r["weak"]))

    def test_a_continuous_take_is_judged_as_before(self):
        m = np.full(12 * FPS, 0.5); m[6 * FPS:] = 0.01
        self.assertEqual(score(m, continuous=True)["parts"]["pacing"],
                         score(m, continuous=True, unbroken=True)["parts"]["pacing"])


if __name__ == "__main__":
    unittest.main()
