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

    def test_picture_cut_keeps_one_run_of_sound(self):
        # a cut to B-roll in the middle of a sentence: the stretches touch in the source, so the sound is one run
        tl = fx.timeline([{"start": 7.5, "end": 9.4}, {"start": 9.4, "end": 10.5, "pic": "b"}, {"start": 13.0, "end": 15.0}])
        runs = fx.sound_runs(tl)
        self.assertEqual(len(runs), 2)
        self.assertAlmostEqual(runs[0][0], 7.5)
        self.assertAlmostEqual(runs[0][1], 3.0, places=2)
        self.assertAlmostEqual(runs[1][0], 13.0)

    def test_full_frame_subtitle_is_one_word_at_a_time(self):
        words = [[0.0, 0.3, "worst"], [0.3, 0.6, "part"], [0.6, 0.8, "fuck"], [0.8, 1.0, "rich."], [3.0, 3.3, "yo,"]]
        cards = fx.word_cards(words, 4.0)
        self.assertEqual([c["words"] for c in cards], [["WORST"], ["PART"], ["RICH"], ["YO"]])
        self.assertEqual(cards[0]["t"], [0.0, 0.3])               # until the next word starts
        self.assertEqual(cards[1]["t"][1], 0.6)                   # the swear word leaves the screen empty
        self.assertAlmostEqual(cards[2]["t"][1], 1.32)            # a pause follows: a short hold, not until the next word

    def test_word_never_stays_up_across_a_sound_cut(self):
        cards = fx.word_cards([[1.0, 1.4, "jeweler"], [1.9, 2.2, "just"]], 3.0, stops=(1.5, 3.0))
        self.assertEqual(cards[0]["t"], [1.0, 1.5])

    def test_word_shows_just_before_it_is_said(self):
        words = [[1.0, 1.3, "worst"], [1.3, 1.6, "part"], [3.0, 3.3, "probably"]]
        cards = fx.word_cards(words, 4.0, stops=(2.9, 4.0), lead=0.08)
        self.assertEqual(cards[0]["t"][0], 0.92)
        self.assertEqual(cards[0]["t"][1], cards[1]["t"][0])      # the word before leaves as the next one comes
        self.assertEqual(cards[2]["t"][0], 2.92)
        early = fx.word_cards([[2.95, 3.2, "probably"]], 4.0, stops=(2.9, 4.0), lead=0.08)
        self.assertEqual(early[0]["t"][0], 2.9)                   # never before the sound join it follows
        self.assertEqual(fx.word_cards([[0.02, 0.3, "worst"]], 4.0, lead=0.08)[0]["t"][0], 0.0)

    def test_slide_up_comes_from_below(self):
        import numpy as np
        old = np.zeros((200, 40, 3), np.uint8)
        new = np.full((200, 40, 3), 255, np.uint8)
        first = fx.tr_slide(old, new, 0, fx.IN_LEN["slide_up"], up=True)
        self.assertEqual(first.shape, old.shape)
        self.assertGreater(first[-1].mean(), first[0].mean())
        self.assertIn("slide_up", fx.SMOOTH)

    def test_long_word_shrinks_to_the_caption_width(self):
        size = fx.word_size("CONCIERGE", 112, 10, fx.POP[0])
        self.assertLess(size, 112)
        self.assertLessEqual(fx.fs.line_w([("CONCIERGE", fx.fs.WHITE, size)]) * fx.POP[0] + 20 * fx.POP[0] + 8, fx.SUB_MAX_W)
        self.assertEqual(fx.word_size("YO", 112, 10, fx.POP[0]), 112)

    def test_full_frame_is_opt_in(self):
        self.assertTrue(fx.full({"layout": "fx", "frame": "full"}))
        self.assertFalse(fx.full({"layout": "fx"}))

    def test_slide_carries_the_old_shot_into_the_new(self):
        import numpy as np
        old = np.zeros((40, 200, 3), np.uint8)
        new = np.full((40, 200, 3), 255, np.uint8)
        n = fx.IN_LEN["slide"]
        means = [float(fx.tr_slide(old, new, a, n).mean()) for a in range(n)]
        self.assertTrue(all(b >= a for a, b in zip(means, means[1:])))     # more of the new shot in every frame
        self.assertGreater(means[0], 0)                                    # the first frame already moves
        self.assertLess(means[-1], 255)                                    # the last one is not yet the bare new shot
        first = fx.tr_slide(old, new, 0, n, way=1)
        self.assertGreater(first[:, -1].mean(), first[:, 0].mean())        # from the right by default
        left = fx.tr_slide(old, new, 0, n, way=-1)
        self.assertGreater(left[:, 0].mean(), left[:, -1].mean())

    def test_blur_in_and_zoom_start_from_the_old_shot(self):
        import numpy as np
        old = np.zeros((64, 64, 3), np.uint8)
        new = np.full((64, 64, 3), 200, np.uint8)
        self.assertLess(fx.tr_blur(old, new, 0, fx.IN_LEN["blur"]).mean(), 200)
        self.assertEqual(float(fx.tr_blur(old, new, 5, fx.IN_LEN["blur"]).mean()), 200.0)
        self.assertLess(fx.tr_zoom(old, new, 0).mean(), fx.tr_zoom(old, new, 2).mean())
        self.assertIs(fx.tr_zoom(old, new, 3), new)

    def test_ease_is_slow_fast_slow(self):
        self.assertEqual(fx.ease(0), 0)
        self.assertEqual(fx.ease(1), 1)
        self.assertAlmostEqual(fx.ease(0.5), 0.5)
        self.assertLess(fx.ease(0.1), 0.1)

    def test_only_fx_clips(self):
        self.assertTrue(fx.wants({"layout": "fx"}))
        self.assertFalse(fx.wants({"layout": "fill"}))


if __name__ == "__main__":
    unittest.main()
