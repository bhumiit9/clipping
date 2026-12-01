"""reels/hype_moments.py on a synthetic stream (tests/make_hype_fixture.py): no real footage, no network.

Checks that the loud, self-contained moment (the lava jump, with chat bursting after it) is found and kept as a
20-45 s clip with its payoff late; that the moment which only makes sense with earlier context is dropped for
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
        out = self.run_tool("hype_moments.py", "--sources", "stream", "--cam", cam,
                            "--spec", str(self.camp / "plan" / "spec_stream.json"))
        self.assertIn("chat: stream.chat.jsonl.gz", out)
        res = json.loads((self.camp / "analysis" / "hype_moments.json").read_text())
        kept, dropped = res["moments"], res["dropped_needs_context"]
        self.assertEqual(len(kept), 1, out)
        m = kept[0]
        self.assertLessEqual(m["start"], 90)                          # holds the shout at 1:30 ...
        self.assertGreaterEqual(m["end"], 95)                         # ... and the laugh after it
        self.assertTrue(20 <= m["length"] <= 45, m)                   # as played, after pauses are cut
        self.assertTrue(m["payoff_late"])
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

        spec = json.loads((self.camp / "plan" / "spec_stream.json").read_text())
        self.assertEqual(spec["layout"], "stack")
        self.assertEqual(spec["cam"], fx.CAM)
        spec["clips"][0]["hook"] = "One health point left. *Lava below.*"
        (self.camp / "plan" / "spec_stream.json").write_text(json.dumps(spec))
        out = self.run_tool("speech_edit.py", "--spec", str(self.camp / "plan" / "spec_stream.json"))
        clip = json.loads((self.camp / "edit.json").read_text())[0]
        self.assertEqual(clip["layout"], "stack")
        self.assertEqual(clip["cam"], fx.CAM)
        played = sum(b["end"] - b["start"] for b in clip["beats"])
        self.assertTrue(20 <= played <= 45, played)
        self.assertTrue(all(b.get("words") for b in clip["beats"]))   # word-by-word captions

        # a footage file that is a window of the stream from 60 s on, chat as a sidecar with its offset
        out = self.run_tool("hype_moments.py", "--sources", "part", "--cam", "none",
                            "--spec", str(self.camp / "plan" / "spec_part.json"))
        self.assertIn("part.chat.jsonl.gz (offset 60 s)", out)
        res = json.loads((self.camp / "analysis" / "hype_moments.json").read_text())
        self.assertEqual(len(res["moments"]), 1, out)
        p = res["moments"][0]
        self.assertTrue(p["start"] <= 30 and p["end"] >= 35, p)        # the shout at 1:30 = 0:30 in the file
        self.assertGreater(p["chat"], 0.5)
        self.assertEqual(len(res["dropped_needs_context"]), 1)
        self.assertEqual(json.loads((self.camp / "plan" / "spec_part.json").read_text())["layout"], "speaker")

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
