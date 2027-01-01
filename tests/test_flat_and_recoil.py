import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts" / "check_prompt.py"


class TimingAndMedium(unittest.TestCase):
    def check(self, text, expected, flat=True):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "draft.txt"
            path.write_text(text, encoding="utf8")
            cmd = [sys.executable, "-B", str(CLI), str(path), "--json", "--motion", "--fail-on-review"]
            if flat:
                cmd.append("--flat-2d")
            result = subprocess.run(cmd, text=True, capture_output=True)
            self.assertEqual(result.returncode, 3 if expected else 0, result.stderr or result.stdout)
            if expected:
                self.assertIn(expected, " ".join(json.loads(result.stdout)["risk_warnings"]))

    def test_opt_in(self):
        for s in ("三维空间撑起体积，人物表面二维墨线。", "全篇三渲二。", "皮肤用连续渐变。"):
            self.check(s, "纯二维")
            self.check(s, None, flat=False)

    def test_compatible(self):
        for s in ("近大远小，远树压成色块。","避免三维空间。", "他说“三维空间”。",
                  "二维平涂。海报里画着3D角色。", "三维坐标表，纸上透视。"):
            self.check(s, None)

    def test_delayed(self):
        self.check("0–2秒｜枪尖挑中肩甲，白弧扩张又散开。守者转肩。", "转肩")
        self.check("0–2秒｜枪尖挑中肩甲，守者转肩，白弧在身后散开。", None)
        self.check("0–2秒｜双刀撞实，锁刀角力，火花散尽才甩开。", None)
        self.check("0–2秒｜甲命中，火花散开。乙反击打中，甲转肩。", None)
