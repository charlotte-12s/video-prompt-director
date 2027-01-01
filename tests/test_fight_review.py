"""Regression cases for multi-shot duels and mixed frame rates."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from check_take import audit
from motion_checks import fight_warnings, review_shot


def warnings(lines):
    return fight_warnings([[(i, s)] for i,s in enumerate(lines)],
                          [dict(start=i*2, end=i*2+2) for i in range(len(lines))])


class FightReview(unittest.TestCase):
    def test_run_between_contacts(self):
        lines = ["两人交刃", "微距追着断口", "烟幕冲天", "低头看靴下", "转身反击"]
        self.assertIn("2–8秒", warnings(lines)[0])
        self.assertTrue(warnings(lines[:2]+["她喊“双方交锋！”"]+lines[3:]))
        self.assertTrue(warnings(lines[:2]+["避免两人同框。"]+lines[3:]))
        self.assertFalse(warnings(lines[:2]+["刀背磕开枪尖，追者退至桥头"]+lines[3:]))
        self.assertFalse(warnings(lines[:2]+["烟幕中二人角力。"]+lines[3:]))
        self.assertFalse(warnings(["灯亮",*lines[1:4],"舞者转身"]))

    def test_explicit_wait_before_reaction(self):
        self.assertTrue(warnings(["前拳命中。白光消失才后退。"]))
        self.assertFalse(warnings(["前拳命中。肘先折回，白光消失才后退。"]))
        self.assertFalse(warnings(["双刀相撞。锁刀角力，停住一秒才弹开。"]))
        self.assertFalse(warnings(["前拳命中。指定慢镜，停住一秒才弹开。"]))
        self.assertFalse(warnings(["刀刃相撞。避免停住一秒才弹开。"]))

    def test_opening_before_first_cue(self):
        shot = dict(start=2,end=4,line=1,raw="2–4秒")
        pairs = [(1,"2–4秒｜"+"刀背"*32+"。第2.5秒，压腕。")]
        stats, notes = review_shot(pairs,shot,1,True)
        self.assertEqual([(s["start"],s["end"]) for s in stats],[(2,2.5),(2.5,4)])
        self.assertTrue(any("局部密度" in note for note in notes))
        stats, notes = review_shot([(1,"2–4秒｜第2.5秒，压腕。")],shot,1,True)
        self.assertEqual(len(stats),1)

    def compare(self, end, rate=24, **ref):
        other = dict(source="test",fps=30,frames=90,start=10,end=20)
        other.update(ref)
        return audit(dict(fps=rate,frames=60,checks=[
            dict(type="benchmark",name="guard",start=10,end=end,reference=other)]))[0]

    def test_equal_seconds_and_slow_take(self):
        self.assertEqual(self.compare(18)["state"],"标记相符")
        self.assertEqual(self.compare(27)["state"],"偏离")
        self.assertEqual(self.compare(27)["max_delay_frames"],8)
        self.assertEqual(self.compare(27)["delta_seconds"],0.375)
        self.assertEqual(self.compare(18, "24000/1001")["state"],"偏离")
        self.assertEqual(self.compare(10)["state"],"标记相符")
        self.assertEqual(self.compare(None)["state"],"待核")
        self.assertEqual(self.compare(18,start=None)["state"],"待核")

    def test_bad_evidence(self):
        for ref in (dict(fps=0),dict(frames=20),dict(start=20),dict(start=True),dict(source=""),dict(typo=True)):
            with self.assertRaises(ValueError):
                self.compare(18,**ref)
        with self.assertRaises(ValueError):
            self.compare(9)
