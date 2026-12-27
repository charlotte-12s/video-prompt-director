"""Contrasts through the normal command, including previously missed prompt edits."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(text, *flags):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "prompt.txt"
        path.write_text(text, encoding="utf-8")
        proc = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/check_prompt.py"),
                               str(path), "--json", *flags], text=True, capture_output=True)
        return proc.returncode, json.loads(proc.stdout)


class Effects(unittest.TestCase):
    def check(self, prompt, expected=None):
        rc, report = run(prompt, "--motion", "--fail-on-review")
        self.assertEqual(report["errors"], [])
        self.assertEqual(rc, 3 if expected else 0, report["warnings"])
        if expected:
            self.assertTrue(any(expected in w for w in report["risk_warnings"]), report)
        else:
            self.assertFalse(report["risk_warnings"], report)

    def test_two_original_failures(self):
        for issue, expected in [
            ("每一拳都要全屏白闪三帧、剧烈震动、粒子拉丝和环形冲击波。", "连续特效过载"),
            ("全段切换成半写实国漫 CG，环境整体压暗，主光来自粒子自发光。", "画风冲突")
        ]:
            self.check("黑白拳击漫画，顶灯切开墨影。\n0–8秒｜近身\n第2.5至4秒，" +
                       issue + "手腕受压，后脚滑退，拳套离开。", expected)

    def test_flash_frequency_and_extent(self):
        for danger in ["逐拳全幅闪白。", "每次命中都整屏反色。", "每击负片加剧震。",
                       "连斩期间反复全屏黑闪。", "连打全程满屏闪白。",
                       "每一记重拳都用全屏白闪。", "每一拳都全屏剧震。"]:
            with self.subTest(danger=danger):
                self.check(danger, "连续特效过载")

    def test_single_accent_or_low_energy(self):
        for ok in ["最后一拳全屏白闪三帧。", "每一拳只有护腕上闪过一线。", "每次命中局部闪光。",
                   "每拳亮一线，末拳才全屏白闪。", "全屏白闪一次，随后进入快拳。",
                   "每次出拳都有少量火花，收尾全屏白闪。",
                   "连打时每拳都有局部火星，护腕被顶开，直到最后才全屏白闪。",
                   "每拳都震起少许砂粒，远处有闪光。", "连打全程只在最后一次全屏闪白。",
                   "每拳只擦出火星，只有终拳全屏白闪。", "每一拳都禁止全屏白闪。",
                   "闪电反复照亮天空。", "每次击鼓都配全屏白闪。"]:
            with self.subTest(ok=ok):
                self.check(ok)

    def test_missing_response_is_a_separate_issue(self):
        rc, out = run("连打时每拳都有局部火星，直到最后才全屏白闪。", "--motion", "--fail-on-review")
        self.assertEqual(rc, 3)
        self.assertTrue(any("承力变化" in w for w in out["risk_warnings"]))
        self.assertFalse(any("连续特效过载" in w for w in out["risk_warnings"]))

    def test_ignore_quotes_and_rejections(self):
        for ok in ["禁止每一拳都全屏白闪。", "别让每次命中都整幅白闪。", "避免每击满屏负片。",
                   "演员说「每次命中都要全屏闪白！」", "她念“每拳都全屏白闪。”",
                   "【负面】每拳全屏白闪、全段切换成三维动画", "不要半写实国漫 CG。",
                   "不切换成三维动画。", "不能整体压暗环境。", "不得变成写实3D。"]:
            with self.subTest(ok=ok):
                self.check("全片二维手绘，明亮通透。\n0–6秒｜展示\n"+ok)

    def test_style_switches(self):
        for prompt in ["全片采用二维手绘。\n0–4秒｜桥\n画面切到三维写实渲染。",
                       "2D赛璐璐。全段换成 3D 写实画风。",
                       "全片实拍。\n0–4秒｜门口\n整体转成二维动画。",
                       "黏土定格。\n0–4秒｜动作\n全程改成真人拍摄。",
                       "全片3D动画，工业产品展示。\n0–5秒｜开箱\n切换到二维手绘。",
                       "按要求全片实拍。\n0–5秒｜慢镜\n切换为二维动画。",
                       "画风锁定二维。\n0–5秒｜样片\n【质感】半写实国漫 CG，体积光。",
                       "0–6秒｜全程二维动画\n全段变成三维写实画风。"]:
            with self.subTest(prompt=prompt):
                self.check(prompt, "画风冲突")

    def test_brightness_lock(self):
        for prompt in ["始终明亮。环境整体压暗。", "曝光锁定。\n0–4秒｜食品\n整体降低曝光。",
                       "全片亮度不变，渲染参数要求环境整体压暗。",
                       "全程明亮通透。\n0–4秒｜展示\n把整个画面压暗。"]:
            with self.subTest(prompt=prompt):
                self.check(prompt, "明暗冲突")

    def test_mixed_media_and_locality(self):
        for ok in ["全片真人实拍。手机屏幕里切到二维动画。",
                   "全片二维手绘。镜头移到电脑屏幕，屏中切换成三维动画。",
                   "全片二维手绘。人物看着电视里播放的实拍镜头。",
                   "全片主体二维，背景采用三维动画。", "真人实拍。仅背景改用3D渲染。",
                   "全片实拍。按要求切到二维动画。", "全片实拍。梦境段转为水墨动画。",
                   "二维手绘，允许切换画风。\n0–5秒｜变身\n切到三维动画。",
                   "全片二维手绘。\n0–5秒｜展台\n采用3D打印的道具。",
                   "三维动画，使用真人配音。", "真人实拍，使用二维坐标演示运动。",
                   "原片为实拍，转绘成二维动画。", "全片二维手绘。临时换色成紫蓝与明黄。",
                   "明亮通透。环境短暂变暗，随后恢复。", "曝光固定，只有鞋底阴影变暗。",
                   "夜间实拍，环境整体压暗。", "半写实国漫 CG，环境整体压暗。",
                   "固定机位，水面反光匀速往返，循环。"]:
            with self.subTest(ok=ok):
                self.check(ok)

    def test_new_warning_is_advisory(self):
        bad = "每一拳都全屏白闪。"
        for flags in [("--clean",), ("--check-risks",), ("--motion",)]:
            rc, out = run(bad, *flags)
            self.assertEqual(rc, 0)
            self.assertTrue(out["passed"])
            self.assertTrue(out["risk_warnings"])
            self.assertEqual(out["review_required"], "--motion" in flags)
        rc, out = run(bad, "--require-timeline", "--motion", "--fail-on-review")
        self.assertEqual(rc, 1)
        self.assertTrue(out["errors"])

    def test_scope(self):
        self.check("全片黑白漫画。\n0–5秒｜跑步\n女孩奔跑。\n【字幕时间轴】\n全段改成实拍。每拳全屏白闪。")
        rc, out = run("截取 1–3秒 全段切换成 CG。每拳全屏白闪。", "--source-ranges", "--clean")
        self.assertEqual((rc, out["risk_warnings"]), (0, []))
        self.check("全片手绘动画。禁止全屏白闪，改用半写实国漫CG。", "画风冲突")

    def test_genres(self):
        self.check("无缝循环。两人匀速冲刺，全程连击。", "等速")
        for text in ["纪实固定镜头，记录织工叠布的全过程。",
                     "0–6秒｜实拍广告\n窗光离开瓶标后文字保持合焦三秒。",
                     "0–7秒｜烹饪\n薄雾升起，散去才露出盘沿。",
                     "定格动画，人物停在原地，雨滴依次悬住。",
                     "0–6秒｜舞蹈\n重拍灯光交替亮起，脚下落点仍清楚。",
                     "0–8秒｜夜间球赛\n镜头守住球门，跟焦点回到白线。"]:
            with self.subTest(text=text):
                self.check(text)


if __name__ == "__main__":
    unittest.main()
