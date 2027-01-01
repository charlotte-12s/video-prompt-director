"""A neatly ordered action list can still give the reveal away."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from check_take import audit
from view_checks import reveal_warnings


class Reveal(unittest.TestCase):
    def test_cut_resets_concealment(self):
        for earlier in ('卷轴咚地停住。', '地图盖住匕首，卷轴滚开。'):
            rows = [(4, earlier), (5, '切正俯近景，一镜看清两手和刀尖。卷底匕首露出。')]
            self.assertEqual(len(list(reveal_warnings(rows))), 1)

    def test_covered_then_opened(self):
        for text in ['切俯拍，末圈仍盖住匕首。卷轴滚开，卷底匕首露出。',
                     '盒盖紧闭，手掀开盖子，盒底戒指露出。']:
            self.assertFalse(list(reveal_warnings([(2, text)])))
        for text in ['盒底戒指露出。', '先掀开盒盖，丝绒盖住戒指，盒底戒指露出。',
                     '切俯拍，看清刀尖。纸卷盖住匕首，末圈滚开，卷底匕首露出。']:
            self.assertTrue(list(reveal_warnings([(2, text)])))

    def test_not_a_concealed_object(self):
        for text in ['大笑露出门牙。', '旁白「图穷匕见」。', '禁止卷底匕首露出。', '匕首当啷落地。']:
            self.assertFalse(list(reveal_warnings([(8, text)])))

    def inspect(self, trigger, runs):
        row = dict(name='观众看见藏物', type='reveal', window=[10,20],
                   trigger=trigger, observed=runs)
        return audit(dict(fps=24, frames=20, checks=[row]))[0]

    def test_leak_even_one_frame(self):
        runs = [[10,11,'full'], [11,16,'covered'], [16,20,'partial']]
        result = self.inspect(14, runs)
        self.assertEqual((result['state'],result['first_seen'],result['early_frames']), ('偏离',10,4))

    def test_cut_in_and_missing_reveal(self):
        self.assertEqual(self.inspect('absent', [[10,20,'full']])['state'], '偏离')
        self.assertEqual(self.inspect(14, [[10,20,'covered']])['state'], '偏离')

    def test_positive(self):
        for at in (14,16):
            result = self.inspect(14, [[10,at,'covered'],[at,20,'partial']])
            self.assertEqual((result['state'],result['first_seen']), ('标记相符',at))

    def test_insufficient(self):
        for trigger, runs in [(14,None), (14,[]), (None,[[10,20,'full']]), (10,[[10,20,'full']]),
                              (14,[[10,13,'covered'],[14,20,'full']]),
                              (14,[[10,14,'unknown'],[14,20,'full']])]:
            self.assertEqual(self.inspect(trigger, runs)['state'], '待核')

    def test_invalid(self):
        for trigger, runs in [(True,[]), (20,[]), (12,[[9,11,'covered']]),
                              (12,[[10,13,'covered'],[12,20,'full']]), (13,[[10,20,'pass']])]:
            with self.assertRaises(ValueError):
                self.inspect(trigger, runs)
