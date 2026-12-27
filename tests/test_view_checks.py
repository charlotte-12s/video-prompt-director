"""Visible dependencies in different genres. No network, only temporary text."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1]/'scripts'/'check_prompt.py'

class ScreenChecks(unittest.TestCase):
    def check(self, body, event=None, flags=(), expected=0):
        with tempfile.TemporaryDirectory() as tmp:
            text = Path(tmp)/'draft.txt'
            text.write_bytes(body.encode('utf-8'))
            cmd = [sys.executable,'-B',str(SCRIPT),str(text),'--json','--clean',*flags]
            if event is not None:
                guard = Path(tmp)/'guard.json'
                guard.write_text(json.dumps({'events':[event]}),encoding='utf-8')
                cmd.extend(['--story-check',str(guard)])
            r = subprocess.run(cmd,text=True,capture_output=True)
            self.assertEqual(r.returncode,expected,r.stderr or r.stdout)
            return json.loads(r.stdout)

    def test_same_lens_handoff(self):
        g = dict(segment=1,name='舞蹈换手',require=['带尖'],same_view=[['左手托住带尖','左掌托住带尖'],'右手松开'])
        for insert in ('音轨硬切到雨声。','镜头切换焦点。','不切镜。','她喊「切到夜空！」','音乐硬切。','手斜切入弧线。'):
            self.check('0–2秒｜左掌托住带尖。'+insert+'右手松开。',g)
        for insert in ('硬切到舞台外。','画面转到天空。','切近景。','CUT TO the sky.'):
            self.check('0–2秒｜左手托住带尖。'+insert+'右手松开。',g,expected=1)
        self.check('0–2秒｜左手托住带尖。切近景，左手托住带尖，右手松开。',g)

    def test_tutorial_only_receives_valid_evidence(self):
        g = dict(segment=1,name='穿扣',require=['扣眼'],same_view=['红线穿过扣眼','背面拉紧'])
        for line in ('蓝线穿过扣眼，背面拉紧。','她说“红线穿过扣眼”，看扣眼，背面拉紧。',
                     '避免红线穿过扣眼，背面拉紧。','背面拉紧，红线穿过扣眼。'):
            self.check('0–3秒｜'+line,g,expected=1)
        self.check('0–3秒｜红线穿过扣眼，背面拉紧。',g)

    def test_handoff_interrupted_by_a_new_view_before_contact(self):
        g = dict(segment=2,name='传递',require=['接住'],same_view=['甲递出','乙接住'])
        self.check('0–1秒｜甲递出。\n1–2秒｜乙接住。',g,expected=1)

    def test_reveal_excludes_prior_setup_and_speech(self):
        g = dict(segment=2,name='揭晓',require=['灯罩'],first_show=['红印显现'])
        h = '人物设定，红印显现。\n0–2秒｜'
        t = '\n2–4秒｜灯罩倒转，红印显现。'
        self.check(h+'母亲说“红印显现”。不要让红印显现。'+t,g)
        self.check(h+'红印显现。'+t,g,expected=1)
        self.check(h+'红印显现。'+t.replace('红印显现','尚未显现'),g,expected=1)

    def test_reveal_with_beats_in_one_line(self):
        g = dict(segment=1,name='广告',window=[1.5,3],require=['表面'],first_show=['品牌清晰'])
        base = '0–3秒｜第0秒，盒盖合住。第1秒半，表面转正，品牌清晰。'
        self.check(base,g)
        self.check(base.replace('合住','合住，倒影内品牌清晰'),g,expected=1)
        self.check(base.replace('第0秒','品牌清晰。第0秒'),g,expected=1)

    def test_reveal_negative_specs(self):
        base = dict(segment=1,name='试验',require=['托住'])
        for x in ([[],'揭开'],False,None,'揭开',['只有一项'],[1,2]):
            self.check('0–1秒｜托住，揭开。',dict(base,same_view=x),expected=1)
        for x in (False,None,[],[1],[' ']):
            self.check('0–1秒｜托住，揭开。',dict(base,first_show=x),expected=1)

    def test_local_visibility_risks_not_background_or_audio(self):
        args = ('--motion','--fail-on-review')
        base = '0–3秒｜连打时腕甲凹陷。'
        for mid in ('火花完全遮住背景。','白光不遮住双方。','音效硬切到雨声。','全程无遮挡。','全程保持清楚，移焦到护甲。'):
            self.check(base+mid,flags=args)
        for mid in ('整幅画面被白光完全遮住。','镜头切到空无一人的海滩。','转到空无一人的山顶。'):
            self.check(base+mid,flags=args,expected=3)

    def test_static_and_even_are_valid_when_intended(self):
        for body in ('固定全景，传送带全程匀速。','机位完全静止，两人走入画面。','整段机位不动，雨滴落在叶片上。'):
            data=self.check(body,flags=('--duration','5'))
            self.assertFalse(data['risk_warnings'],data)

    def test_utf8_budget_honors_crlf_and_multibyte(self):
        s = '表盖\r\nカチッ✨'
        n = len(s.encode('utf-8'))
        self.assertEqual(self.check(s,flags=('--max-bytes',str(n)))['utf8_bytes'],n)
        self.check(s,flags=('--max-bytes',str(n-1)),expected=1)

    def test_display_reads_only_in_designated_span(self):
        g = dict(segment=2,name='微距',require=['刻字可读'],visible_for=2)
        template = '0–9秒｜移焦完成。\n9–11秒｜刻字可读。'
        self.check(template,g)
        self.check(template.replace('11秒','10.5秒'),g,expected=1)
        for tail in ('切到空无一人的门外。','全屏白光完全盖住画面。'):
            self.check(template+tail,g,expected=1)
        self.check(template+'白光只遮住远处背景。声音硬切到铃声。',g)
        self.check(template.replace('刻字可读','「刻字可读」'),g,expected=1)

    def test_display_uses_subwindow_and_validates_limits(self):
        g = dict(segment=1,name='教程',window=[1.2,3.5],require=['断面清楚'],visible_for=2.3)
        body = '0–6秒｜第0秒，转向。第1.2至3.5秒，断面清楚。第3.5秒，切到空镜。'
        self.check(body,g)
        for invalid in (2.31,4,0,-1,True,[],None,"1"):
            self.check(body,dict(g,visible_for=invalid),expected=1)
