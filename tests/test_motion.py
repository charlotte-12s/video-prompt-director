"""Exercise contrast, camera and local timing checks through the normal CLI."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / "scripts" / "check_prompt.py"
TEXT = """0–6秒｜贴身
第0秒，低机位守住桥缝。腰带先过桥缝，脚尖再踢起木板。
第2秒，第一轮抬高护腕。
第3秒半，第二轮。镜头横移，后手抢进。
退过门槛。
第5至6秒，门扇弹回。"""
SPEC = {"events": [
    {"segment": 1, "name": "前冲", "window": [0,2],
     "require": ["低机位守住桥缝"], "order": ["腰带先过桥缝", "脚尖再踢起木板"]},
    {"segment": 1, "name": "跟住失守", "window": [3.5,5],
     "require": ["镜头横移"], "order": ["后手抢进", "退过门槛"]}]}


class Motion(unittest.TestCase):
    def check(self, body=TEXT, spec=None, flags=("--motion",), rc=0):
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder)/"p.txt"
            src.write_text(body, encoding="utf-8")
            cmd = [sys.executable, "-B", str(CLI), str(src), "--json", *flags]
            if spec:
                f = Path(folder)/"s.json"
                f.write_text(json.dumps(spec), encoding="utf-8")
                cmd.extend(["--story-check", str(f)])
            run = subprocess.run(cmd, text=True, capture_output=True)
            self.assertEqual(run.returncode, rc, run.stderr or run.stdout)
            return json.loads(run.stdout)

    def test_beat_edges(self):
        r = self.check(spec=SPEC)
        self.assertEqual(r["risk_warnings"], [])
        beats = r["timeline"]["segments"][0]["beats"]
        self.assertEqual([(b["start"],b["end"]) for b in beats],[(0,2),(2,3.5),(3.5,5),(5,6)])
        self.check(TEXT.replace("3秒半","3.5秒"), SPEC, flags=())

    def test_inline_marks_ignore_quoted_times(self):
        one_line = TEXT.replace("贴身\n", "贴身。").replace("\n", "")
        self.check(one_line, SPEC)
        r = self.check(one_line.replace("门扇弹回。","她说「现在。第5秒，走！」门扇弹回。"))
        self.assertEqual(len(r["timeline"]["segments"][0]["beats"]), 4)

    def test_negative_controls(self):
        for before, after in [("腰带先过桥缝","两人等速滑动"), ("退过门槛",""),
                              ("镜头横移","同步匀速跟拍"), ("后手抢进","")]:
            self.check(TEXT.replace(before,after), SPEC, rc=1)

    def test_wrong_window_is_not_rescued_by_earlier_mention(self):
        bad = TEXT.replace("镜头横移，","").replace("第一轮","镜头横移，第一轮")
        self.check(bad, SPEC, rc=1)
        self.check(TEXT.replace("退过门槛。","她说“退过门槛。”"), SPEC, rc=1)

    def test_overlaps_and_truncation(self):
        for t in ["第4至7秒","第1秒","第3秒半","约第5秒"]:
            self.check(TEXT.replace("第5至6秒",t), SPEC, rc=1)

    def test_invalid_window(self):
        for w in [[False,2], [-1,2], None, "x", [1,1], [1,3,5]]:
            self.check(TEXT, {"events":[dict(SPEC["events"][0], window=w)]}, rc=1)

    def test_local_density_with_clear_average(self):
        draft = TEXT.replace("退过门槛。","门槛"*90)
        for flag in ("--motion","--check-risks","--clean"):
            result = self.check(draft, flags=(flag,))
            self.assertEqual(len(result["risk_warnings"]),1)
            self.assertIn("3.5–5秒",result["risk_warnings"][0])

    def test_camera_hazards(self):
        draft = TEXT.replace("镜头横移","镜头下压拍脚跟，急推，甩镜，切到嘴部")
        warnings = self.check(draft)["risk_warnings"]
        self.assertTrue(any("短时连续调机位" in w for w in warnings))
        self.assertTrue(any("争夺视线" in w for w in warnings))
        self.assertFalse(self.check(draft, flags=("--clean",))["risk_warnings"])

    def test_sync_is_advisory_and_opt_in(self):
        draft = "镜头全程同步匀速跟拍。"
        self.assertTrue(self.check(draft)["risk_warnings"])
        self.assertFalse(self.check(draft,flags=("--clean",))["risk_warnings"])
        self.assertFalse(self.check("他喊「匀速！」固定机位，避免匀速平移。")["risk_warnings"])
        self.assertFalse(self.check("镜头不要匀速跟随。")["risk_warnings"])

    def test_actors_in_sync_not_camera(self):
        self.assertFalse(self.check("镜头守住接点，双方同步抬臂。")["risk_warnings"])

    def test_adjacent_camera_routes(self):
        draft = "0–4秒｜急推，甩镜，拉远。\n4–8秒｜急推，甩镜，拉远。"
        self.assertTrue(any("同一组运镜" in s for s in self.check(draft)["risk_warnings"]))
        self.assertFalse(self.check(draft.replace("甩镜","俯拍",1))["risk_warnings"])
        self.assertFalse(self.check(draft.replace("急推，甩镜，拉远","固定机位"))["risk_warnings"])

    def test_unrelated_timestamps(self):
        clean = "0–4秒｜独舞\n约第1秒她起身。\n【配乐时间轴】\n第1秒，匀速。\n第2秒，" + "音"*200
        self.assertFalse(self.check(clean)["risk_warnings"])
        self.assertNotIn("beats",self.check(clean)["timeline"]["segments"][0])
