"""The series report should separate identity drift, repetition and deliberate callbacks."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Series(unittest.TestCase):
    def setUp(self):
        self.old = {"work": "原集", "subject": "风鸟",
                    "signature": {"形": "羽", "动": "平飞"},
                    "choices": {"手段":"折返","机位":"俯","结果":"入巢","环境":"林"}}
        self.new = {"work": "续集", "subject": "风鸟",
                    "signature": {"形": "羽", "动": "平飞"}}

    def check(self, history, current, valid=True):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "records.json"
            src = json.dumps({"history": history, "current": current}, ensure_ascii=False)
            path.write_text(src, encoding="utf-8-sig")
            raw = path.read_bytes()
            ret = subprocess.run([sys.executable,"-B",str(ROOT/"scripts/check_series.py"),str(path)],
                                 capture_output=True, text=True)
            self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(ret.returncode, 0 if valid else 2, ret.stderr)
            if valid:
                return json.loads(ret.stdout)["findings"]

    def test_fixed_features_alone_are_continuity(self):
        self.assertEqual(self.check([self.old],[self.new]), [])

    def test_missing_is_unknown(self):
        self.assertEqual(self.check([], [self.new]), [])
        self.assertEqual(self.check([self.old], [dict(self.new,signature={"新项":"雨"})]), [])

    def test_surviving_identity_from_partial_update(self):
        changed = dict(self.new, work="后传", signature={"形":"弧","动":"俯冲"})
        latest = dict(self.old, work="续集", signature={"动":"俯冲"})
        result = self.check([self.old,latest], [changed])
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["previous"],"原集")
        self.assertEqual(result[0]["after"],"弧")

    def test_different_character_same_sequence(self):
        new = dict(self.new, subject="纸鸢", signature={"形":"线"},
                   choices=dict(self.old["choices"], 环境="湖"),intent="故意呼应")
        found, = self.check([self.old], [new])
        self.assertEqual(set(found["same"]),{"机位","手段","结果"})
        self.assertEqual(found["intent"], "故意呼应")
        new["choices"]["结果"] = "越岭"
        self.assertEqual(self.check([self.old], [new]), [])

    def test_readable_document_example(self):
        example = (ROOT/"references/series-effects.md").read_text(encoding="utf8").split("```json")[1].split("```")[0]
        self.assertEqual(len(self.check(**json.loads(example))), 2)

    def test_bad_inputs(self):
        for bad in [[],[self.new,self.new],[dict(self.new, signature={"形":2})],
                    [dict(self.new, unknown=True)], [dict(self.new,subject=None)]]:
            self.check([],bad,valid=False)


if __name__ == "__main__":
    unittest.main()
