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

    def test_both_actors_are_needed_besides_their_summons(self):
        g = dict(segment=1, name='四方', require=['船舷'], interaction={
            '程绫':['抽绳','拽紧绳头'], '灵鹭':['衔住绳圈'], '安树':['推篙'], '玄鲸':['撑开篙尖']})
        text = '0–2秒｜船舷一侧，程绫抽绳，安树推篙。灵鹭衔住绳圈，玄鲸撑开篙尖。'
        self.check(text,g)
        self.check(text.replace('程绫抽绳，安树推篙','安树推篙，程绫拽紧绳头'),g)
        for name,action in g['interaction'].items():
            line = name+action[0]
            for replacement in (name+'看着', '别人'+action[0], '妹妹转述「'+line+'」'):
                with self.subTest(name=name,replacement=replacement):
                    errors=self.check(text.replace(line,replacement),g,expected=1)['errors']
                    self.assertIn(name,str(errors))

    def test_alternative_spellings_do_not_credit_props_or_narration(self):
        g = dict(segment=1,name='发力',require=['盾'],interaction={'甲':['拉紧左绳']})
        for lead in ('木甲拉紧左绳','他提醒甲拉紧左绳','记者说“甲拉紧左绳”','别让甲拉紧左绳',
                     '没有甲拉紧左绳','不要甲拉紧左绳','旁白说「前面，甲拉紧左绳」','甲并未拉紧左绳',
                     '有人说"接着，甲拉紧左绳"','有人说"切到雨里，甲拉紧左绳"','她说『镜头中，甲拉紧左绳』'):
            self.check('0–3秒｜盾牌，'+lead+'。',g,expected=1)
        self.check('0–3秒｜盾牌，甲拉紧左绳。',g)

    def test_each_role_needs_a_distinct_cue(self):
        g = dict(segment=1,name='两个身份',require=['白绸'],interaction={'青':['羽接住'], '青羽':['接住']})
        self.check('0–2秒｜青羽接住白绸。',g,expected=1)

    def test_one_view_includes_object_and_order(self):
        g = dict(segment=1,name='交接',require=['白灯'],interaction={'云':['松指'],'舟':['接稳']},
                 same_view=['飞起','落下'])
        self.check('0–3秒｜白灯飞起，舟接稳。云松指，灯落下。',g)
        for text in ('白灯飞起，舟接稳。切到舱尾，云松指，灯落下。',
                     '白灯飞起，云松指，舟接稳。切到岸边，飞起后落下。',
                     '白灯。切到另一艘船，飞起，云松指，舟接稳，落下。'):
            self.check('0–3秒｜'+text,g,expected=1)
        self.check('0–3秒｜白灯飞起，云松指，舟接稳。切到岸边，白灯飞起，舟接稳，云松指，灯落下。',g)

    def test_camera_audio_and_focus_do_not_split_handoff(self):
        g = dict(segment=1,name='收下',require=['扣件'],interaction={'徒弟':['托住盒底'], '师父':['放开扣件']})
        for h in ('音轨硬切到雨声。','镜头切换焦点。','不切镜。','他说「切到空镜」。'):
            self.check('0–3秒｜徒弟托住盒底。'+h+'师父放开扣件。',g)
        for h in ('切到空镜。','镜头转到另一人。','硬切至特写。','切近景，'):
            self.check('0–3秒｜徒弟托住盒底。'+h+'师父放开扣件。',g,expected=1)

    def test_role_action_is_local_and_combines_with_other_checks(self):
        g = dict(segment=2,name='上锁',window=[3,5],require=['锁眼'],first_show=['白点对齐'],
                 visible_for=2, interaction={'乙':['按住弹片']})
        t='乙按住弹片。\n0–2秒｜乙按住弹片。\n2–5秒｜第2至3秒，乙按住弹片。第3至5秒，乙按住弹片，锁眼在上，白点对齐。'
        self.check(t,g)
        for old,new in [('乙按住弹片，锁眼','甲按住弹片，锁眼'),('0–2秒｜','0–2秒｜白点对齐。'),
                        ('锁眼在上','锁眼在上，全屏白光完全盖住画面')]:
            self.check(t.replace(old,new),g,expected=1)

    def test_role_action_needs_a_well_formed_spec(self):
        for value in ({},None,[],True,{'甲':'张手'},{'甲':[]},{'乙':[3]},{' ':['抽刀']},
                      {'甲':['  ']},{'甲':['握住，乙拿走']},{'甲，乙':['松手']}):
            g = dict(segment=1,name='接应',require=['扳手'],interaction=value)
            self.check('0–2秒｜扳手，甲握住，乙拿走。',g,expected=1)

    def test_story_check_readme_example(self):
        g = dict(segment=1,name='交棒',require=['接力棒'],interaction={'林远':['托住红端','稳住红端'],'江竹':['抓牢白端']},
                 same_view=['江竹抓牢白端','林远才松指'])
        self.check('0–2秒｜交棒\n侧面中景，接力棒压在两手之间。林远托住红端，江竹抓牢白端，林远才松指。',g)
