import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
CHECK_PROMPT = SKILL_ROOT / "scripts" / "check_prompt.py"


class VpdUpgradeChecks(unittest.TestCase):
    def run_check(self, text: str, *extra_args: str):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False) as fp:
            fp.write(text)
            path = Path(fp.name)
        try:
            proc = subprocess.run(
                [sys.executable, str(CHECK_PROMPT), str(path), *extra_args, "--json"],
                capture_output=True,
                text=True,
            )
            return proc.returncode, json.loads(proc.stdout)
        finally:
            path.unlink(missing_ok=True)

    def test_flags_negative_section_in_clean_prompt(self):
        prompt = (
            "00–03秒｜暴雨古街，武松迈步挥拳击退对手。\n"
            "03–06秒｜对手踉跄后退，雨水溅起。\n\n"
            "【负面词】刀刃复制、残影长脸、字幕、水印。\n"
        )
        code, res = self.run_check(prompt, "--clean", "--duration", "6")
        self.assertEqual(code, 0)
        self.assertTrue(any("【负面词/负向提示词】" in w for w in res["risk_warnings"]))

    def test_flags_multi_shot_anchored_flexible_chain_in_motion(self):
        prompt = (
            "00–03秒｜黑袍巨汉跨步绷紧扣牢青石门桩的粗黑铁索横截街道，武松双臂硬架铁索。\n"
            "03–06秒｜巨汉甩动铁索下压，武松紧拽铁索蹬裂湿砖。\n"
            "06–09秒｜武松贴地低滑钻过呼啸铁索，暴起铁拳砸实石桩铁环崩断铁索。\n"
        )
        code, res = self.run_check(prompt, "--motion", "--fail-on-review", "--duration", "9")
        self.assertEqual(code, 3)
        self.assertTrue(any("拴桩柔性链索" in w for w in res["risk_warnings"]))

    def test_rigid_single_weapon_passes_cleanly(self):
        prompt = (
            "00–03秒｜黑袍巨汉横挥方棱乌铁重棍拦路，武松双臂硬架重棍犁水。\n"
            "03–06秒｜巨汉平端重棍直刺，武松蹬碎湿砖矮身侧闪钻怀铁肘轰飞巨汉。\n"
            "06–09秒｜巨汉双掌宽握横架乌铁重棍，武松右铁拳轰实两掌正中棍腹震断重棍。\n"
        )
        code, res = self.run_check(prompt, "--clean", "--motion", "--fail-on-review", "--duration", "9")
        self.assertEqual(code, 0, res["risk_warnings"])
        self.assertFalse(res["review_required"])

    def test_skill_dir_links_valid(self):
        proc = subprocess.run(
            [sys.executable, str(CHECK_PROMPT), "--check-skill", str(SKILL_ROOT), "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["passed"])
        self.assertEqual(data["errors"], [])


if __name__ == "__main__":
    unittest.main()
