"""Regression tests for handoff checks. No model calls or external dependencies."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts" / "check_prompt.py"


class PromptChecks(unittest.TestCase):
    def check(self, text, *args, ok=True):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "prompt.txt"
            path.write_text(text, encoding="utf-8")
            run = subprocess.run([sys.executable, str(CHECKER), str(path), "--json", *args],
                                 text=True, capture_output=True)
            self.assertEqual(run.returncode, 0 if ok else 1, run.stderr or run.stdout)
            result = json.loads(run.stdout)
            self.assertIs(result["passed"], ok)
            return result

    def test_existing_prompts(self):
        for filename, duration in [("luban_mozi_41s_clean_prompt.txt", "41"),
                                   ("sample_c1_scifi_duel_20s_9x16.txt", "20"),
                                   ("sample_c2_noncombat_morning_15s_9x16.txt", "15")]:
            with self.subTest(filename=filename):
                self.check((ROOT / "tests" / filename).read_text(encoding="utf-8"),
                           "--duration", duration, "--require-timeline", "--clean")

    def test_multiref(self):
        text = (ROOT / "tests" / "sample_multiref_8s.txt").read_text(encoding="utf-8")
        args = ["--clean", "--require-timeline", "--duration", "8",
                "--assets", "2", "1", "0", "--verbatim", "船还没走。"]
        result = self.check(text, *args)
        self.assertEqual(result["timeline"]["segment_count"], 3)
        self.check(text.replace("@图片2", "@图片3"), *args, ok=False)
        self.check(text.replace("船还没走。", "船走了。"), *args, ok=False)

    def test_reference_numbers(self):
        args = ["--assets", "2", "1", "0"]
        self.check("@image2造型 ＠图1 @Video1轨迹", *args)
        for ref in ["@视频2", "@image0", "＠音频1", "@audio1", "@图片12"]:
            self.check(ref, *args, ok=False)
        self.check("@图片3")
        self.check("正文", "--assets", "-1", "0", "0", ok=False)

    def test_verbatim(self):
        self.check("他喊“走！”", "--verbatim", "走！", "--verbatim", "走！", ok=False)
        self.check("他喊“走！” 她答“走！”", "--verbatim", "走！", "--verbatim", "走！")

    def test_timeline(self):
        args = ["--duration", "8", "--require-timeline"]
        self.check("0–3 seconds: 雨落\n3–8 SECONDS: 天晴", *args)
        self.check("00:00–00:04 起步\n00:04–00:08 落地", *args)
        for text in ["一镜到底", "0-2秒 起步\n3-8秒 收尾", "0-5秒 起步\n4-8秒 收尾",
                     "0–7秒 起步", "0–8秒 起步 3–4秒 抬头", "0-0秒 起步\n0-8秒 落地"]:
            self.check(text, *args, ok=False)
        self.assertTrue(self.check("一镜到底", "--duration", "8")["warnings"])

    def test_clean(self):
        self.check("   ", ok=False)
        self.check("原稿证据：一句话", "--clean", ok=False)
        self.check("雨后初晴", "--max-chars", "3", ok=False)


if __name__ == "__main__":
    unittest.main()
