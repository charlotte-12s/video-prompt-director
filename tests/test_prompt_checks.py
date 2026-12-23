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

    def test_heading_separators(self):
        for separator in ("｜", "|"):
            with self.subTest(separator=separator):
                body = f"00–02秒{separator}入画\n雨停\n00:02–00:04{separator}收伞"
                rows = self.check(body, "--segment-stats", "--duration", "4")["timeline"]["segments"]
                self.assertEqual([(r["start"], r["end"]) for r in rows], [(0, 2), (2, 4)])
                self.assertEqual([r["stats"]["non_whitespace_chars"] for r in rows], [4, 2])
        self.check("00–02秒｜入画\n03–04秒｜收伞", "--duration", "4", "--require-timeline", ok=False)

    def test_visual_timeline_with_audio_cues(self):
        shots = ("【镜头01｜00:00—00:01.2｜推窗】\n手伸进来。\n"
                 "【镜头02｜00:01.2—00:03｜窗外】\n雨停\n【音效】\n水声\n=====\n")
        cues = "【五、音乐与声音统一设计】\n00:00—00:03\n尾声"
        args = ["--segment-stats", "--duration", "3"]
        rows = self.check(shots + cues, *args)["timeline"]["segments"]
        self.assertEqual([(r["line"], r["start"], r["end"]) for r in rows],
                         [(1, 0, 1.2), (3, 1.2, 3)])
        self.assertEqual(rows[1]["stats"]["non_whitespace_chars"], len("窗外雨停【音效】水声"))
        # 合法的声音时间表不能掩盖画面缺口或替代画面。
        self.check(shots.replace("01.2—", "01.5—") + cues, *args, ok=False)
        self.check(cues, *args, ok=False)

    def test_postproduction_cues_are_not_pictures(self):
        tracks = ("【配音与逐句台本 · 后配】\n0.2–1秒 画外音\n"
                  "## 原创配乐｜后配\n0–4秒 弦乐\n【拟音与落字 · 后配】\n1–2秒 落款\n")
        args = ["--segment-stats", "--duration", "4", "--clip-range", "2", "5"]
        text = "0–2秒 来信\n" + tracks + "【画面时间轴】\n2–4秒 回信"
        tl = self.check(text, *args)["timeline"]
        self.assertEqual(tl["segment_count"], 2)
        self.assertEqual(tl["segments"][0]["stats"]["non_whitespace_chars"], 2)
        self.assertEqual(tl["clip_range"]["min_footage_seconds"], 4)
        self.check(tracks, *args, ok=False)
        self.check(text.replace("2–4秒", "3–4秒"), *args, ok=False)
        for heading in ("【原创配乐 · 后配】", "## 字幕时间轴", "【拟音与落字 · 后配】"):
            self.check(f"0–2秒 画面\n{heading}\n2–4秒 文字", *args, ok=False)

    def test_numbered_shot_scope(self):
        cues = "## 配乐时间轴\n0–1秒 2–3秒\n"
        shot = "【分镜1|0–3秒|进门】"
        args = ["--duration", "3", "--require-timeline"]
        self.check(cues + shot, *args)
        self.check(cues + "【画面时间轴】\n0–3秒 入场", *args)
        self.check(shot + " 2–3秒 转身", *args, ok=False)
        self.check(shot + "\n【音效】\n【镜头02｜2–3秒｜退场】", *args, ok=False)

    def test_segment_stats(self):
        text = ("全片说明\n【0—1.5秒】：压弯\n\n镜面 朝上\n音效：轻响\n"
                "00:01.5–00:03\n反射。\n【全片音频要求】\n余音保持")
        self.assertNotIn("stats", self.check(text)["timeline"]["segments"][0])
        rows = self.check(text, "--segment-stats", "--duration", "3")["timeline"]["segments"]
        self.assertEqual(rows[0]["stats"], {"seconds": 1.5, "text_lines": 3,
                                            "non_whitespace_chars": len("压弯镜面朝上音效：轻响"),
                                            "chars_per_second": 7.3})
        self.assertEqual(rows[1]["stats"], {"seconds": 1.5, "text_lines": 1,
                                            "non_whitespace_chars": 3,
                                            "chars_per_second": 2.0})

    def test_segment_scope(self):
        text = "0–3秒\n【全片主角】她回头。\n【音效】\n铃声。\n【最终质量】\n不入分镜"
        seg = self.check(text, "--segment-stats")["timeline"]["segments"][0]
        self.assertEqual(seg["stats"]["text_lines"], 3)
        for flag in ("--source-ranges", "--check-skill"):
            r = subprocess.run([sys.executable, str(CHECKER), str(ROOT), "--segment-stats", flag],
                               text=True, capture_output=True)
            self.assertEqual(r.returncode, 2)
            self.assertIn("--segment-stats", r.stderr)

    def test_segment_stats_respects_timeline(self):
        self.check("只有说明", "--segment-stats", ok=False)
        self.check("0–2秒 拔剑 2–3秒 还鞘", "--segment-stats", ok=False)
        self.check("0–2秒 挥手\n3–4秒 回头", "--segment-stats", ok=False)
        text = "0–1秒 " + "纹" * 1000 + "\n## 负面约束\n无字幕"
        row = self.check(text, "--segment-stats")["timeline"]["segments"][0]
        self.assertEqual(row["stats"]["non_whitespace_chars"], 1000)

    def test_source_edits(self):
        args = ["--duration", "12", "--source-ranges", "--clean"]
        edit = "只把原片第3–5秒和第8–9秒的表镜高光改成暖金，其余不变。"
        result = self.check(edit, *args)
        self.assertEqual([(x["start"], x["end"]) for x in result["timeline"]["segments"]],
                         [(3, 5), (8, 9)])
        self.check("原片 00:03–00:05 调光\n00:08–00:12 留暗", *args)
        self.check("3–5秒 调光\n8–9秒 留暗", "--require-timeline", "--duration", "12", ok=False)

    def test_invalid_source_edits(self):
        for text in ["缺时码", "12–13秒", "2–1秒", "3–3秒", "3–6秒和4–8秒",
                     "8–9秒和3–5秒", "第2–3秒和第11–13秒", "00:00–00:64"]:
            self.check(text, "--duration", "12", "--source-ranges", ok=False)
        self.check("00:00–00:64", "--source-ranges", ok=False)

    def test_review_notes_stay_out_of_prompt(self):
        for note in ["## 多版本评审", "- **选片依据**：乙版完整", "首次偏离: 1.2秒", "验收条件：保留机位"]:
            self.check("柜门缓缓开启。\n" + note, "--clean", ok=False)
        self.check("她把写着“选片依据：色彩”的卡片递给同事。", "--clean")
        self.check("选片结论：甲版保留")

    def test_clip_range_preserves_fast_cuts_and_ignores_music(self):
        text = ("0–0.5秒 瞬切\n0.5–1秒 反应\n1–4秒 回身\n4–10秒 起跑"
                "\n【配乐时间轴】\n0–10秒 弦乐")
        result = self.check(text, "--clip-range", "3", "6", "--segment-stats", "--duration", "10")
        info = result["timeline"]["clip_range"]
        self.assertEqual(info["short_lines"], [1, 2])
        self.assertEqual(info["long_lines"], [])
        self.assertEqual(info["min_footage_seconds"], 15)
        self.assertEqual(result["timeline"]["last_end"], 10)
        self.assertEqual(result["timeline"]["segments"][0]["stats"]["seconds"], 0.5)
        self.assertTrue(result["warnings"])
        self.assertNotIn("clip_range", self.check(text)["timeline"])

    def test_clip_range_does_not_invent_splits(self):
        text = "0–0.2秒 起势\n0.2–0.3秒 抬眼\n0.3–8秒 长镜"
        info = self.check(text, "--clip-range", "0.1", "6")["timeline"]["clip_range"]
        self.assertEqual(info["short_lines"], [])
        self.assertEqual(info["long_lines"], [3])
        self.assertIsNone(info["min_footage_seconds"])

    def test_clip_range_needs_valid_timeline(self):
        for lo, hi in [("0", "3"), ("2", "1"), ("nan", "5"), ("1", "inf")]:
            self.check("0–2秒 奔跑", "--clip-range", lo, hi, ok=False)
        for text in ("没有时码", "0–1秒 近景\n2–4秒 远景"):
            result = self.check(text, "--clip-range", "3", "3", ok=False)
            self.assertNotIn("clip_range", result["timeline"])
        for flag in ("--check-skill", "--source-ranges"):
            run = subprocess.run([sys.executable, str(CHECKER), str(ROOT), "--clip-range", "3", "6", flag],
                                 capture_output=True, text=True)
            self.assertEqual(run.returncode, 2)
            self.assertIn("--clip-range", run.stderr)

    def test_clean(self):
        self.check("   ", ok=False)
        self.check("原稿证据：一句话", "--clean", ok=False)
        self.check("雨后初晴", "--max-chars", "3", ok=False)

    def test_execution_risk_warnings(self):
        # 1. 高频否定词告警
        r_neg = self.check("瓷面无五官，暗窗不发光，袖内无红针，手指不回握。", "--check-risks")
        self.assertTrue(any("高频否定词" in w for w in r_neg["risk_warnings"]))
        # 2. 两位小数秒伪精确卡点告警（但起止区间 0.00–1.50秒 不误报）
        r_sub = self.check("2.95秒笔尖停稳，3.15秒触纸，0.31秒一格。", "--check-risks")
        self.assertTrue(any("两位小数秒" in w for w in r_sub["risk_warnings"]))
        r_range = self.check("0.00–1.50秒 起步\n1.50–3.00秒 停稳", "--check-risks", "--duration", "3")
        self.assertFalse(any("两位小数秒" in w for w in r_range["risk_warnings"]))
        # 3. 画外肢体动作告警
        r_off = self.check("她画外的左食指悄然松劲，脸仍低垂。", "--check-risks")
        self.assertTrue(any("画外肢体" in w for w in r_off["risk_warnings"]))
        # 4. 单镜及分段字数过载告警（>110 字/秒）
        r_dense = self.check("写实电影画面。" * 40, "--check-risks", "--duration", "2")
        self.assertTrue(any("单镜信息密度过高" in w for w in r_dense["risk_warnings"]))
        r_seg_dense = self.check(
            "0–1秒｜" + ("高速动作细节。" * 20) + "\n1–3秒｜镜头缓推收束。",
            "--check-risks", "--segment-stats", "--duration", "3",
        )
        self.assertTrue(any("部分分段信息密度偏高" in w for w in r_seg_dense["risk_warnings"]))
        self.assertGreater(r_seg_dense["timeline"]["segments"][0]["stats"]["chars_per_second"], 110.0)
        # 5. 纯静止长镜/UI空屏反静止漂移告警（3秒以上或UI空屏触发；2秒非UI不误报）
        r_static_ui = self.check("终端面板正面特写，素灰空白状态窗全程静止，机位纹丝不动。", "--check-risks", "--duration", "5")
        self.assertTrue(any("纯静止长镜" in w for w in r_static_ui["risk_warnings"]))
        r_static_short = self.check("木桌上的茶杯完全静止，午后微风吹过帘角。", "--check-risks", "--duration", "2")
        self.assertFalse(any("纯静止长镜" in w for w in r_static_short["risk_warnings"]))
        # 6. 正向干净稿件零风险告警
        r_ok = self.check("雨后临港栈道，两人并肩向画右稳步前行，白瓷头壳平视前方。", "--clean", "--duration", "3")
        self.assertEqual(r_ok["risk_warnings"], [])


if __name__ == "__main__":
    unittest.main()
