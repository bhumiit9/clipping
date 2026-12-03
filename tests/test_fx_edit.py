"""The effects edit (TJR Reels): the cut timeline, words on the finished clip's clock, subtitle lines."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "reels"))
import fx_edit as fx  # noqa: E402

BEATS = [{"start": 20.0, "end": 22.0, "words": [[20.1, 20.5, "I"], [20.5, 21.0, "bent"], [21.0, 21.9, "it."]]},
         {"start": 4.0, "end": 5.0, "in": "glitch", "words": [[4.1, 4.4, "Was"], [4.4, 4.7, "that"], [4.7, 4.95, "bad?"]]}]


class Timeline(unittest.TestCase):
    def test_stretches_sit_end_to_end(self):
        tl = fx.timeline(BEATS)
        self.assertEqual([(s["f0"], s["n"]) for s in tl], [(0, 60), (60, 30)])

    def test_source_time_to_clip_time(self):
        tl = fx.timeline(BEATS)
        self.assertAlmostEqual(fx.to_out(tl, 21.0), 1.0)
        self.assertAlmostEqual(fx.to_out(tl, 4.5), 2.5)
        self.assertIsNone(fx.to_out(tl, 10.0))                 # a moment that was cut

    def test_words_move_with_their_stretch(self):
        w = fx.words_out(fx.timeline(BEATS))
        self.assertAlmostEqual(w[0][0], 0.1)
        self.assertAlmostEqual(w[3][0], 2.1)
        self.assertEqual([x[3] for x in w], [0, 0, 0, 1, 1, 1])


class Subtitles(unittest.TestCase):
    def test_a_line_never_runs_across_a_cut(self):
        tl = fx.timeline([{"start": 0.0, "end": 1.0, "words": [[0.1, 0.4, "being"], [0.4, 0.95, "rich"]]},
                          {"start": 5.0, "end": 6.0, "words": [[5.0, 5.4, "probably"], [5.4, 5.9, "just"]]}])
        lines = {tuple(c["words"]) for c in fx.sub_cards(fx.words_out(tl), 2.0)}
        self.assertEqual(lines, {("BEING", "RICH"), ("PROBABLY", "JUST")})

    def test_at_most_three_words_and_swear_words_stay_off(self):
        tl = fx.timeline([{"start": 0.0, "end": 3.0, "words": [[0.0, 0.3, "what"], [0.3, 0.6, "the"], [0.6, 0.9, "fuck"],
                                                               [1.0, 1.2, "a"], [1.2, 1.4, "b"], [1.4, 1.6, "c"], [1.6, 1.8, "d"]]}])
        cards = fx.sub_cards(fx.words_out(tl), 3.0)
        self.assertTrue(all(len(c["words"]) <= 3 for c in cards))
        self.assertFalse(any("FUCK" in c["words"] for c in cards))

    def test_only_fx_clips(self):
        self.assertTrue(fx.wants({"layout": "fx"}))
        self.assertFalse(fx.wants({"layout": "fill"}))


if __name__ == "__main__":
    unittest.main()
