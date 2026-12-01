"""reels/hype_moments.py on a synthetic stream (tests/make_hype_fixture.py): no real footage, no network.

Checks that the loud, self-contained moment (the lava jump, with chat bursting after it and "No way!" in the words)
is found by all three signals and kept as a 20-45 s clip that opens on its payoff and ends right after it; that the moment which only makes sense with earlier context is dropped for
needing backstory; that a footage file cut from the stream finds the same moment through its chat sidecar and
offset; and that speech_edit.py turns the spec into a stack-layout clip with word captions.
Needs espeak-ng and ffmpeg (skipped without espeak-ng). About a minute.

    .venv/bin/python -m unittest tests/test_hype_moments.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_hype_fixture as fx  # noqa: E402

TOOL = REPO / "reels"


@unittest.skipUnless(shutil.which("espeak-ng") and shutil.which("ffmpeg"), "needs espeak-ng and ffmpeg")
class HypeMomentsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="hype-test-"))
        cls.camp = cls.tmp / "hype"
        fx.build(cls.camp)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_tool(self, script, *args):
        r = subprocess.run([sys.executable, "-P", str(TOOL / script), str(self.camp), *args],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_stream_and_footage_file(self):
        cam = ",".join(map(str, fx.CAM))
        out = self.run_tool("hype_moments.py", "--sources", "stream", "--cam", cam, "--cold-open",
                            "--spec", str(self.camp / "plan" / "spec_stream.json"))
        self.assertIn("chat: stream.chat.jsonl.gz", out)
        res = json.loads((self.camp / "analysis" / "hype_moments.json").read_text())
        kept, dropped = res["moments"], res["dropped_needs_context"]
        self.assertEqual(len(kept), 1, out)
        m = kept[0]
        self.assertLessEqual(m["start"], 90)                          # holds the shout at 1:30 ...
        self.assertGreaterEqual(m["end"], 95)                         # ... and the laugh after it
        self.assertLessEqual(m["end"], 100)                           # ... and ends right after the reaction
        self.assertTrue(20 <= m["length"] <= 45, m)                   # the uncut stretch plus the cold open
        self.assertTrue(m["payoff_late"])
        self.assertEqual(m["teaser"]["text"], "No way! I made it!")   # cold open: the payoff in the first 2 s
        self.assertTrue(89.5 <= m["teaser"]["start"] and m["teaser"]["end"] <= 92.5, m["teaser"])
        self.assertEqual(m["payoff_at"], 0.0)
        self.assertEqual(set(m["signals"]), {"audio", "chat", "words"})
        self.assertGreater(m["chat"], 0.5)
        self.assertGreater(m["audio"], 0.5)
        self.assertGreaterEqual(m["backstory"], 0.6)
        self.assertEqual(len(dropped), 1, out)
        d = dropped[0]
        self.assertTrue(d["start"] <= 165 <= d["end"])                # "Pay up!" needs the bet from 0:09
        self.assertTrue(d["needs_context"])
        self.assertTrue(any("points back at earlier talk" in n for n in d["context_notes"]), d["context_notes"])
        # the ordinary talk between the moments isn't hype: nothing else above the floor
        curve = json.loads((self.camp / "analysis" / "stream" / "hype_curve.json").read_text())
        loud = [s for s, v in enumerate(curve["audio"]) if v > 0.4 and s > 10]
        self.assertTrue(all(88 <= s <= 98 or 163 <= s <= 170 for s in loud), loud)
        hooks = [s for s, v in enumerate(curve["words"]) if v > 0.4]  # "No way!", "Ha ha ha!", "Pay up!" only
        self.assertTrue(hooks and all(88 <= s <= 98 or 163 <= s <= 170 for s in hooks), hooks)

        spec = json.loads((self.camp / "plan" / "spec_stream.json").read_text())
        self.assertEqual(spec["layout"], "stack")
        self.assertEqual(len(spec["clips"][0]["segments"]), 2)        # the cold open, then the clip
        self.assertEqual(spec["cam"], fx.CAM)
        spec["clips"][0]["hook"] = "One health point left. *Lava below.*"
        (self.camp / "plan" / "spec_stream.json").write_text(json.dumps(spec))
        out = self.run_tool("speech_edit.py", "--spec", str(self.camp / "plan" / "spec_stream.json"))
        clip = json.loads((self.camp / "edit.json").read_text())[0]
        self.assertEqual(clip["layout"], "stack")
        self.assertTrue(clip["continuous"])
        self.assertEqual(clip["cam"], fx.CAM)
        played = sum(b["end"] - b["start"] for b in clip["beats"])
        self.assertTrue(20 <= played <= 45, played)
        self.assertTrue(89.4 <= clip["beats"][0]["start"] <= 91, clip["beats"][0])   # frame 1 is the reaction
        self.assertIn("No way", clip["beats"][0]["text"])
        self.assertTrue(all(b.get("words") for b in clip["beats"]))   # word-by-word captions

        # a footage file that is a window of the stream from 60 s on, chat as a sidecar with its offset
        out = self.run_tool("hype_moments.py", "--sources", "part", "--cam", "none", "--cold-open",
                            "--spec", str(self.camp / "plan" / "spec_part.json"))
        self.assertIn("part.chat.jsonl.gz (offset 60 s)", out)
        res = json.loads((self.camp / "analysis" / "hype_moments.json").read_text())
        self.assertEqual(len(res["moments"]), 1, out)
        p = res["moments"][0]
        self.assertTrue(p["start"] <= 30 and p["end"] >= 35, p)        # the shout at 1:30 = 0:30 in the file
        self.assertGreater(p["chat"], 0.5)
        self.assertEqual(p["teaser"]["text"], "No way! I made it!")
        self.assertEqual(len(res["dropped_needs_context"]), 1)
        self.assertEqual(json.loads((self.camp / "plan" / "spec_part.json").read_text())["layout"], "speaker")

        # the default: ONE continuous take per clip, no cold open, nothing cut out of the middle
        out = self.run_tool("hype_moments.py", "--sources", "stream", "--cam", cam,
                            "--spec", str(self.camp / "plan" / "spec_plain.json"))
        res = json.loads((self.camp / "analysis" / "hype_moments.json").read_text())
        m = res["moments"][0]
        self.assertIsNone(m["teaser"])
        self.assertTrue(m["start"] <= 88 and 95 <= m["end"] <= 100, m)   # a few seconds before, right after the reaction
        self.assertTrue(20 <= m["end"] - m["start"] <= 45.5, m)        # 20-45 s of uncut source
        spec = json.loads((self.camp / "plan" / "spec_plain.json").read_text())
        self.assertEqual(len(spec["clips"][0]["segments"]), 1)
        spec["clips"][0]["hook"] = "One health point left."
        (self.camp / "plan" / "spec_plain.json").write_text(json.dumps(spec))
        self.run_tool("speech_edit.py", "--spec", str(self.camp / "plan" / "spec_plain.json"))
        clip = json.loads((self.camp / "edit.json").read_text())[0]
        b = clip["beats"]
        self.assertTrue(clip["continuous"])
        self.assertTrue(all(abs(y["start"] - x["end"]) < 0.01 for x, y in zip(b, b[1:])), b)   # no gap anywhere
        self.assertEqual({tuple(x["zoom"]) for x in b}, {(b[0]["zoom"][0],) * 2})             # one framing
        self.assertTrue(all(x.get("seamless") for x in b))                                     # no audio dips
        self.assertAlmostEqual(b[0]["start"], m["start"], delta=0.05)
        self.assertAlmostEqual(b[-1]["end"], m["end"], delta=0.6)
        self.assertTrue(all(x.get("words") for x in b if x["end"] - x["start"] > 1))         # still captioned

    def test_words_and_teaser(self):
        sys.path.insert(0, str(TOOL))
        import numpy as np
        import hype_moments as hm
        words = [(10.0, 10.3, "Okay"), (10.3, 10.6, "watch"), (10.6, 11.0, "this."),
                 (30.0, 30.3, "Oh"), (30.3, 30.5, "my"), (30.5, 30.9, "God!"), (31.0, 31.3, "LET'S"), (31.3, 31.7, "GO!"),
                 (50.0, 50.3, "ha"), (50.3, 50.6, "ha"), (50.6, 50.9, "ha")]
        c = hm.words_curve(words, 60)
        self.assertLess(c[10], 0.4)                                    # plain talk
        self.assertGreaterEqual(c[30], 0.9)                            # hook phrase + caps + exclamations
        self.assertGreaterEqual(c[50], 0.7)                            # laughter
        tz = hm.teaser(words, 30, 32)
        self.assertEqual(tz["text"], "Oh my God! LET'S GO!")
        self.assertIsNone(hm.teaser(words, 10, 11))                    # nothing said worth opening on
        hype = np.zeros(60)
        hype[30:35] = [1.0, 0.9, 0.8, 0.6, 0.2]
        self.assertEqual(hm.reaction_end(hype, 30), 33)                # back under half the peak after 33 s

    def test_backstory_rules(self):
        sys.path.insert(0, str(TOOL))
        import numpy as np
        import hype_moments as hm

        def s(t, text):
            return {"start": t, "end": t + 3, "text": text}
        calm = np.zeros(30)
        ok, notes = hm.backstory([], [s(0, "Okay chat, watch this jump."), s(4, "If I miss it the run is over.")], calm, 0)
        self.assertEqual(ok, 1.0, notes)
        bad, notes = hm.backstory([], [s(0, "And he said I could not do it."), s(4, "Like I said earlier, again.")], calm, 0)
        self.assertLess(bad, hm.NEEDS_CONTEXT, notes)
        q, notes = hm.backstory([s(0, "Would you ever jump into lava?")], [s(3.5, "Absolutely not, never.")], calm, 3.5)
        self.assertTrue(any("answer" in n for n in notes), notes)
        early = np.zeros(30)
        early[1] = 1.0
        _, notes = hm.backstory([], [s(0, "Wow, look at that.")], early, 0)
        self.assertTrue(any("first 3 s" in n for n in notes), notes)
        late = np.zeros(30)
        late[20] = 1.0
        _, notes = hm.backstory([], [s(0, "Watch this.")], late, 0)
        self.assertFalse(any("first 3 s" in n for n in notes), notes)


if __name__ == "__main__":
    unittest.main()


class HookWords(unittest.TestCase):
    """The gta-stream-clipper ideas taken into words_curve: stretched words, "what?!", "bro"/"chat" call-outs and the
    campaign's names count as hook words; a plain mid-sentence "what" or "bro" does not."""
    def test_new_hook_words(self):
        sys.path.insert(0, str(TOOL))
        import hype_moments as hm
        hm.NAMES[:] = ["lucia"]
        quiet = [(1.0, 1.3, "so"), (1.3, 1.6, "what"), (1.6, 1.9, "do"), (1.9, 2.2, "we"), (2.2, 2.5, "do"),
                 (2.5, 2.8, "with"), (2.8, 3.1, "my"), (3.1, 3.4, "bro"), (3.4, 3.7, "today.")]
        loud = [(10.0, 10.4, "Noooo"), (20.0, 20.4, "What?!"), (30.0, 30.3, "Chat,"), (30.3, 30.6, "look"),
                (40.0, 40.4, "Lucia")]
        c = hm.words_curve(quiet + loud, 50)
        self.assertLess(c[1:5].max(), 0.2)
        for t in (10, 20, 30, 40):
            self.assertGreaterEqual(c[t], 0.25, t)
        hm.NAMES[:] = []
