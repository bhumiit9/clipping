"""brain.py / claude_api.py: the thinking steps use the model's answer, keep what people wrote, and never send
anything without a key or in a dry run. The API itself is replaced by a stand-in: no test spends money."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "reels"))
import brain  # noqa: E402
import claude_api as api  # noqa: E402


def camp(tmp: Path) -> Path:
    root = tmp / "c"
    (root / "plan").mkdir(parents=True)
    (root / "analysis" / "subtitles").mkdir(parents=True)
    (root / "rules.json").write_text(json.dumps({"channel": "frameloots"}), encoding="utf-8")
    return root


class Brain(unittest.TestCase):
    def test_no_key_stops_before_any_call(self):
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.object(api, "ROOT", Path(tempfile.mkdtemp())):
            self.assertFalse(api.has_key())
            with self.assertRaises(api.NoKey):
                api.client()

    def test_dry_run_writes_the_request_and_sends_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            root = camp(Path(t))
            with mock.patch.dict(os.environ, {"CLIPPER_API_DRY": "1"}), mock.patch.object(api, "client") as c:
                got = api.ask_json("x", "step", [api.text("hi")], brain.SAME_SCHEMA, root=root)
            self.assertIsNone(got)
            c.assert_not_called()
            req = json.loads((root / "analysis" / "api_requests" / "x.json").read_text(encoding="utf-8"))
            self.assertEqual(req["output_config"]["format"]["type"], "json_schema")

    def test_highlights_scores_are_written_and_drops_kept(self):
        with tempfile.TemporaryDirectory() as t:
            root = camp(Path(t))
            rows = [{"id": "vod_01", "start": 10, "end": 40, "text": "a", "scores": {}, "what": "", "why": "", "hook_line": ""},
                    {"id": "vod_02", "start": 100, "end": 130, "text": "b", "scores": {}, "what": "", "why": "", "hook_line": ""}]
            (root / "plan" / "highlights_vod.json").write_text(json.dumps(rows), encoding="utf-8")
            answer = {"candidates": [
                {"id": "vod_01", "start": 8.5, "end": 38.0, "what": "w", "why": "y", "hook_line": "H",
                 "scores": {"hook": 9, "alone": 8, "peak": 9, "payoff": 8, "share": 12}, "drop": ""},
                {"id": "vod_02", "start": 100, "end": 130, "what": "w2", "why": "y2", "hook_line": "H2",
                 "scores": {"hook": 3, "alone": 3, "peak": 3, "payoff": 3, "share": 3}, "drop": "needs backstory"}]}
            answers = iter([answer, {"repeats": []}])
            with mock.patch.object(api, "ask_json", lambda *a, **k: next(answers)), \
                    mock.patch("highlights.table"), mock.patch.object(brain, "verify_edges"):
                brain.cmd_highlights(root, ["--name", "vod"])
            got = {r["id"]: r for r in json.loads((root / "plan" / "highlights_vod.json").read_text(encoding="utf-8"))}
            self.assertEqual(got["vod_01"]["start"], 8.5)
            self.assertEqual(got["vod_01"]["scores"]["share"], 10)          # clamped to 1-10
            self.assertEqual(got["vod_02"]["drop"], "needs backstory")
            self.assertTrue((root / "plan" / "highlights_vod.before_api.json").exists())

    def test_subtitle_marks_never_overwrite_what_is_there(self):
        with tempfile.TemporaryDirectory() as t:
            root = camp(Path(t))
            (root / "analysis" / "subtitles" / "A1.json").write_text(json.dumps(
                [{"n": 1, "start": 0, "end": 1, "text": "hey", "words": [[0, 1, "hey", 0.9]]}]), encoding="utf-8")
            (root / "plan" / "subtitles.json").write_text(json.dumps({"A1": {"drop": {"1": "by hand"}}}), encoding="utf-8")
            ans = {"clips": [{"id": "A1", "drop": [{"n": 1, "reason": "model"}, {"n": 2, "reason": "lyrics"}],
                              "fixes": [{"wrong": "nogla", "right": "Nogla"}]}]}
            with mock.patch.object(api, "ask_json", lambda *a, **k: ans):
                brain.cmd_subtitles(root, ["A1"])
            e = json.loads((root / "plan" / "subtitles.json").read_text(encoding="utf-8"))["A1"]
            self.assertEqual(e["drop"], {"1": "by hand", "2": "lyrics"})
            self.assertEqual(e["fixes"], {"nogla": "Nogla"})

    def test_plan_needs_the_users_approval(self):
        with tempfile.TemporaryDirectory() as t:
            root = camp(Path(t))
            with self.assertRaises(SystemExit):
                brain.cmd_plan(root, [])

    def test_clip_ids_skip_flag_values(self):
        with tempfile.TemporaryDirectory() as t:
            root = camp(Path(t))
            self.assertEqual(brain.clip_ids(root, ["--min", "60", "A1", "--apply", "B2"]), ["A1", "B2"])


if __name__ == "__main__":
    unittest.main()
