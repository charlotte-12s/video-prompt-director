import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_ROOT / "scripts" / "check_cuts.py"


class CheckCutsTests(unittest.TestCase):
    def run_cli(self, payload, *, via_file=False):
        raw = json.dumps(payload, ensure_ascii=False)
        if via_file:
            with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as fp:
                fp.write(raw)
                path = Path(fp.name)
            try:
                return subprocess.run(
                    [sys.executable, str(SCRIPT), str(path)],
                    capture_output=True,
                    text=True,
                )
            finally:
                path.unlink(missing_ok=True)
        return subprocess.run(
            [sys.executable, str(SCRIPT)],
            input=raw,
            capture_output=True,
            text=True,
        )

    def test_valid_chain_passes_and_reports_end_state(self):
        payload = {
            "first": 1,
            "count": 3,
            "seconds": 9.5,
            "initial": {"乌铁重棍": "巨汉双手完好", "张飞位置": "画左"},
            "shots": [
                {"n": 1, "dur": 3.5, "need": {"乌铁重棍": "巨汉双手完好"}, "change": {"乌铁重棍": "两掌横架胸前"}},
                {"n": 2, "dur": 3.0, "need": {"乌铁重棍": "两掌横架胸前"}, "once": ["正中震断铁棍"], "change": {"乌铁重棍": "一截落水、一截在巨汉右手"}},
                {"n": 3, "dur": 3.0, "need": {"乌铁重棍": "一截落水、一截在巨汉右手"}},
            ],
            "target": {"乌铁重棍": "一截落水、一截在巨汉右手", "张飞位置": "画左"},
        }
        proc = self.run_cli(payload, via_file=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["issues"], [])
        self.assertEqual(data["seconds"], "9.5")
        self.assertEqual(data["end"]["乌铁重棍"], "一截落水、一截在巨汉右手")

    def test_detects_weapon_restore_and_duplicate_once(self):
        payload = {
            "first": 1,
            "count": 2,
            "initial": {"铁棍": "完好"},
            "shots": [
                {"n": 1, "need": {"铁棍": "完好"}, "once": ["震断"], "change": {"铁棍": "已断两截"}},
                {"n": 2, "need": {"铁棍": "完好"}, "once": ["震断"]},
            ],
        }
        proc = self.run_cli(payload)
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        joined = "\n".join(data["issues"])
        self.assertIn("应接 已断两截", joined)
        self.assertIn("重复镜头 1 的「震断」", joined)

    def test_detects_duration_mismatch_and_bad_schema(self):
        bad_dur = {
            "seconds": 10,
            "shots": [{"n": 1, "dur": 4}, {"n": 2, "dur": 4}],
        }
        proc = self.run_cli(bad_dur)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("要求 10 秒，实计 8 秒", proc.stdout)

        bad_schema = {"unknown": 1, "shots": [{"n": 1}]}
        proc2 = self.run_cli(bad_schema)
        self.assertEqual(proc2.returncode, 2)


if __name__ == "__main__":
    unittest.main()
