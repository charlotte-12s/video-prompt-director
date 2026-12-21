"""Timed revision checks, with synthetic fixtures only."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "compare_revisions.py"
OLD = "0–1秒｜纸边翻卷\n1–3.5秒｜贴肩追拍\n3.5–5秒｜油彩入云"
NEW = "0–2.5秒｜纸缘卷起，贴肩追拍\n2.5–4秒｜云起\n4–5秒｜油彩入云"
EVENTS = [
    {"event": "追逐", "before": [1, 2], "after": [1],
     "watch": {"材料": ["纸边翻卷", "纸缘卷起"], "速度": ["贴肩追拍"]}},
    {"event": "变形", "before": [3], "after": [2, 3], "watch": {"融合": ["油彩入云"]}},
]


class CompareRevisions(unittest.TestCase):
    def run_cli(self, events=EVENTS, new=NEW, valid=True, as_json=True):
        with tempfile.TemporaryDirectory() as folder:
            files = []
            for name, content in zip(["old.txt", "new.txt", "events.json"],
                                     [OLD, new, json.dumps(events)]):
                path = Path(folder) / name
                path.write_text(content, encoding="utf-8")
                files.append(str(path))
            args = [sys.executable, "-B", str(SCRIPT), *files]
            if as_json:
                args.append("--json")
            run = subprocess.run(args, text=True, capture_output=True)
            self.assertEqual(run.returncode, 0 if valid else 2, run.stderr or run.stdout)
            if not valid:
                self.assertNotIn("Traceback", run.stderr)
                return
            return json.loads(run.stdout) if as_json else run.stdout

    def test_merge_split_and_alternative_phrasing(self):
        report = self.run_cli()
        self.assertEqual(report["total"], {"before": 5, "after": 5})
        self.assertEqual(report["unmapped"], {"before": [], "after": []})
        a, b = report["events"]
        self.assertEqual((a["delta"], b["delta"]), (-1, 1))
        self.assertEqual(a["watch"][0]["after"], [1])
        self.assertEqual(b["watch"][0]["after"], [3])
        self.assertIn("3.5 秒", self.run_cli(as_json=False))

    def test_independent_deletions(self):
        for phrase, label in [("纸缘卷起", "材料"), ("贴肩追拍", "速度"), ("油彩入云", "融合")]:
            with self.subTest(label=label):
                result = self.run_cli(new=NEW.replace(phrase, "略"))
                lost = [c["label"] for e in result["events"] for c in e["watch"]
                        if c["before"] and not c["after"]]
                self.assertEqual(lost, [label])

    def test_relocated_and_unmapped(self):
        r = self.run_cli(EVENTS[:1], NEW.replace("贴肩追拍", "").replace("云起", "贴肩追拍"))
        self.assertEqual(r["unmapped"], {"before": [3], "after": [2, 3]})
        self.assertIn("仅在其他段 [2]", str(r["events"][0]["notes"]))

    def test_added_removed_and_shift(self):
        events = [{"event": "移位", "before": [3], "after": [2]},
                  {"event": "新增", "before": [], "after": [1]},
                  {"event": "删去", "before": [1], "after": []}]
        text = self.run_cli(events, as_json=False)
        for message in ("等长移位", "新增段", "新版无对应段", "3.5–5 → 2.5–4"):
            self.assertIn(message, text)

    def test_exclude_audio_footer_and_joined_lines(self):
        content = NEW.replace("油彩入云", "油彩\n入云")
        for footer in ["【全局约束】\n油彩入云", "【配乐时间轴】\n0–5秒｜油彩入云"]:
            report = self.run_cli(new=content + "\n" + footer)
            self.assertFalse(report["events"][1]["watch"][0]["after"])

    def test_invalid_events(self):
        e = EVENTS[0]
        for invalid in ([], [e, e], [dict(e, before=[], after=[])], [dict(e, after=[4])],
                        [dict(e, before=[True])], [dict(e, after=[1, 1])],
                        [dict(e, before=[2, 1])], [dict(e, watch={"材料": []})],
                        [dict(e, unknown={})], [dict(e, watch={"材料": "词"})]):
            with self.subTest(events=invalid):
                self.run_cli(invalid, valid=False)

    def test_invalid_timeline(self):
        self.run_cli(new=NEW.replace("2.5–4", "3–4"), valid=False)
        self.run_cli(new="没有时码", valid=False)


if __name__ == "__main__":
    unittest.main()
