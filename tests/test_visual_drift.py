# coding: utf-8
import json,subprocess,unittest,sys,tempfile
from pathlib import Path

CLI=Path(__file__).resolve().parents[1]/"scripts/check_prompt.py"
T='夯土台，短刺发，肩环纹。\n0–2秒｜收掌。露出夯土。\n2–4秒｜左脚踩实，土屑飞起，起跳，落到对岸。她说“浪花。”'
S={'preamble':{'require':['短刺发','肩环纹'],'exclude':['玻璃墙']},'events':[{'segment':2,'name':'土台','require':['土屑'],'order':['左脚踩实','起跳','落到对岸'],'exclude':['浪花','透明薄层']}]}
class VisualDrift(unittest.TestCase):
    def run_check(self,x=T,spec=S,ok=False):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'draft';q=Path(d)/'spec'
            p.write_text(x,encoding='utf-8');q.write_text(json.dumps(spec),encoding='utf-8')
            r=subprocess.run([sys.executable,'-B',str(CLI),str(p),'--json','--story-check',str(q)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0 if ok else 1,r.stdout+r.stderr)
            self.assertEqual(json.loads(r.stdout)['passed'],ok)
    def test_dialogue_exempt(self):self.run_check(ok=True)
    def test_only_requested_section(self):self.run_check(T.replace('收掌','浪花，收掌'),ok=True)
    def test_unintended_global(self):self.run_check('玻璃墙。'+T)
    def test_missing_global_despite_later_word(self):self.run_check(T.replace('肩环纹','双环').replace('收掌','肩环纹，收掌'))
    def test_early_effect(self):self.run_check(T.replace('土屑','透明薄层，土屑'))
    def test_premature_repeated_impact(self):self.run_check(T.replace('左脚踩实','落到对岸，左脚踩实'))
    def test_event_missing(self):self.run_check(T.replace('起跳',''))
    def test_out_of_order(self):self.run_check(T.replace('左脚踩实，土屑飞起，起跳','起跳，土屑飞起，左脚踩实'))
    def test_invalid(self):
        for k in [[],['左脚'],['左脚','左脚'],[{},'落到对岸']]:
            self.run_check(spec={'events':[dict(S['events'][0],order=k)]})
    def test_no_header_scope_without_timeline(self):self.run_check('短刺发，肩环纹。',{'preamble':S['preamble']})
