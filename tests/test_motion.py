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

    def test_multi_round_lock_in_global_brief(self):
        prompt = "两轮连打共用同一条斜侧中全景，四者一直可见。\n" + TEXT
        r = self.check(prompt)
        self.assertEqual(len(r["risk_warnings"]), 1)
        self.assertIn("第1行",r["risk_warnings"][0])
        self.assertTrue(r["passed"])
        self.assertFalse(self.check(prompt, flags=("--clean",))["risk_warnings"])
        self.assertFalse(self.check("两轮连打在同一侧，镜头先让开再接住。\n"+TEXT)["risk_warnings"])

    def test_same_composition_is_not_automatically_wrong(self):
        for phrase in ["全程保持四人全身同框，慢舞排练。", "两轮连打无需切镜，避免始终同框。",
                       "第一轮同框，第二轮从腕下抢进。", "他喊「快拳全程全景！」",
                       "快拳一镜到底，沿梁追到斜侧。", "不让拳面一直抵着，光散尽才后仰。"]:
            with self.subTest(phrase=phrase):
                self.assertEqual(self.check(phrase)["risk_warnings"], [])

    def test_overloaded_stable_shot(self):
        line = "第3秒半，第二轮，后脚拨开棍尾，同时侧脸开口，双拳连续抢入。"
        x = TEXT.replace("第3秒半，第二轮。镜头横移，后手抢进。",line)
        notes = self.check(x)["risk_warnings"]
        self.assertEqual(len(notes),1)
        self.assertIn("3.5–5秒",notes[0])
        self.assertFalse(self.check(x.replace("同时侧脸开口","镜头沿棍尾看清空隙"))["risk_warnings"])

    def test_hold_with_delayed_body_reaction(self):
        x = "终拳一直抵住盾牌，等金光散尽，持盾人才后仰。"
        self.assertEqual(len(self.check(x)["risk_warnings"]),1)
        for body in ["终拳顶住就弹开，肩膀早已后仰，金光散尽。","拳头持续抵着盾，双腿逐渐失衡。", "她说「"+x+"」"]:
            self.assertFalse(self.check(body)["risk_warnings"])

    def test_half_second_start_and_end(self):
        t = "0–5秒｜两轮\n第0至1秒半，接住。\n第1秒半至3秒半，拨开。\n第3秒半至5秒，收束。"
        groups = self.check(t)["timeline"]["segments"][0]["beats"]
        self.assertEqual([(b["start"],b["end"]) for b in groups],[(0,1.5),(1.5,3.5),(3.5,5)])
        self.check(TEXT.replace("第3秒半，","第3秒半至5秒，"),SPEC)

    def test_first_and_next_hit_do_not_share_the_frame_with_an_insert(self):
        t = '0–4秒｜攻防\n第0秒，首拳撞盾。\n远处铜钟坠入海里，后拳贴着盾沿抢入。\n第2秒，扭肩冲出。'
        r = self.check(t)
        self.assertTrue(r['passed'] and r['review_required'])
        self.assertIn('0–2秒',r['risk_warnings'][0])
        self.assertFalse(self.check(t,flags=('--clean',))['review_required'])
        for cue in ['钟响从身后传来','铜钟落地声','不要切到落地特写','她喊「远处铜钟坠入海里」']:
            self.assertFalse(self.check(t.replace('远处铜钟坠入海里',cue))['review_required'])

    def test_camera_movement_is_not_actor_displacement(self):
        for t in ('镜头推进，两人原地伸臂。','他蹬地冲刺，机位绕行一整圈。'):
            self.assertTrue(self.check(t)['review_required'])
        for t in ('镜头推进，避免原地伸臂。','转盘绕行一圈，小车越过白线。',
                  '整圈环绕。镜头提前停在木桩侧，他再蹬地冲刺。'):
            self.assertFalse(self.check(t)['review_required'])

    def test_from_first_contact_to_release_needs_its_own_window(self):
        for line in ('首拳触纸到收手正好4.5秒','第一记拳落下至末拳收离共四秒半',
                     '连续快拳打满3秒','4.5秒快拳'):
            notes = self.check('0–6秒｜'+line+'。')['risk_warnings']
            self.assertTrue(any('独立连续时段' in note for note in notes),notes)
        for line in ('退到墙边用4.5秒','她说「首拳到收手至少4秒」','第4.5秒，快拳收住。'):
            self.assertFalse(self.check('0–6秒｜'+line)['review_required'])

    def test_malleable_armor_and_a_raised_guard_count_as_reactions(self):
        line = '0–3秒｜木偶连续快拳，首拳撞上守方臂甲，'
        for effect in ('肘底挑高双臂','接连砸瘪肩头'):
            self.assertFalse(self.check(line+effect)['review_required'])
        self.assertTrue(self.check(line+'两道亮光掠过')['review_required'])

    def test_contact_needs_a_recipient(self):
        x = '0–4秒｜两轮连打，拳面撞上臂甲，金光炸开。'
        self.assertTrue(self.check(x)['review_required'])
        self.assertFalse(self.check(x+'臂甲内折，肩膀跟着偏转。')['review_required'])

    def test_face_and_beam_compete_within_one_beat(self):
        x = '0–6秒｜反击\n第0秒，镜头抬到侧脸。\n掌心光束连着盾心。'
        self.assertTrue(self.check(x)['review_required'])
        self.assertFalse(self.check(x+'侧脸落在光束下方。')['review_required'])
        self.assertFalse(self.check(x.replace('掌心','第3秒，掌心'))['review_required'])
        self.assertFalse(self.check('眼睛射出一道光束。')['review_required'])

    def test_explicit_gap_between_rounds(self):
        x = '0–4秒｜追击\n第0至1秒，连打压低护腕。第2至4秒，连打逼退两步。'
        self.assertIn('1–2秒',self.check(x)['risk_warnings'][0])
        self.assertFalse(self.check(x.replace('0至1','0至2'))['review_required'])

    def test_consequences_cannot_be_replaced_by_a_title_or_an_earlier_mention(self):
        t = ('0–6秒｜红衣撞进缆绳，铜甲压弯护栏\n第0秒，第一轮。挡住第一拳，盾沿翘起，后拳贴盾底抢入。'
             '第2秒，第二轮。肩膀挤进盾下，靴跟滑出白线。第4秒，红衣撞进缆绳，铜甲压弯护栏。')
        spec = {'events':[
            dict(name='接续',segment=1,window=[0,2],require=['盾沿翘起'],order=['挡住第一拳','盾沿翘起','后拳贴盾底抢入']),
            dict(name='换步',segment=1,window=[2,4],require=['靴跟滑出白线']),
            dict(name='离场',segment=1,window=[4,6],require=['红衣撞进缆绳','铜甲压弯护栏'])]}
        self.check(t,spec)
        for word in ['后拳贴盾底抢入','靴跟滑出白线','第4秒，红衣撞进缆绳']:
            self.check(t.replace(word,'第4秒，他们' if word.startswith('第') else '加速'),spec,rc=1)

    def test_protected_exchange_text_and_voice(self):
        draft = ("0–6秒｜桥上\n第0至2秒，首拳抵腕，甲喊「今だ！」短拳接连挑起盾边，露出肋侧。\n"
                 "第2至4.5秒，后拳沿肋侧连续抢入，守方以肩顶住。追者腰带越过桥缝，连打收短回程，盾底铆钉弹出。\n"
                 "第4.5至6秒，盾面回扫，追者下潜，终拳托中露出的钉孔。")
        a = dict(segment=1, name="破架", window=[0,2], require=["挑起盾边"],
                 order=["首拳抵腕","甲喊","露出肋侧"], speech=["今だ！"])
        b = dict(segment=1, name="追打", window=[2,4.5], require=["收短回程"],
                 order=["沿肋侧","腰带越过桥缝","铆钉弹出"])
        requirement = dict(name="压制",window=[0,4.5],min_seconds=4.5,events=["破架","追打"],
                           exclude=["盾面回扫","终拳托中"])
        spec = dict(events=[a,b], quotes="「」", continuous=[requirement])
        strict = ("--motion","--fail-on-review")
        self.check(draft, spec, flags=strict)
        self.check(draft.replace("。\n","。"),spec,flags=strict)
        for x,y in [("首拳抵腕，甲喊「今だ！」","甲喊「今だ！」首拳抵腕，"),
                    ("铆钉弹出","光芒四射"),("腰带越过桥缝","禁止腰带越过桥缝"),
                    ("沿肋侧","「沿肋侧」"),("挑起盾边","猛击"),
                    ("铆钉弹出","铆钉弹出，盾面回扫"),("甲喊「今だ！」","甲喊")]:
            with self.subTest(x=x,y=y):
                self.check(draft.replace(x,y),spec,rc=1)
        self.check(draft.replace("第2至","第2.2至"),
                   dict(spec,events=[a,dict(b,window=[2.2,4.5])]),rc=1)
        self.check(draft.replace("4.5","3.5"),dict(spec,events=[a,dict(b,window=[2,3.5])],
                   continuous=[dict(requirement,window=[0,3.5])]),rc=1)
        self.check(draft,dict(spec,events=[a,b,b]),rc=1)
        self.check(draft,dict(spec,events=[a,dict(b,order=[])]),rc=1)
        for defect in [dict(min_seconds=False),dict(min_seconds=0),dict(window=[0,0]),
                       dict(events=["追打","破架"]),dict(events=["破架"]),dict(events=["破架","破架"]),
                       dict(events=["破架","不存在"]),dict(exclude="回扫"),dict(event=["追打"])]:
            self.check(draft,dict(spec,continuous=[dict(requirement,**defect)]),rc=1)

    def test_protected_across_shots_and_decimal_boundary(self):
        story = dict(events=[
            dict(segment=1,name="挡",window=[0.1,0.2],require=["抵"],order=["抵","弹"]),
            dict(segment=2,name="接",window=[0.2,0.3],require=["钻"],order=["钻","退"])],
            continuous=[dict(name="不中断",window=[0.1,0.3],min_seconds=0.2,events=["挡","接"])])
        self.check("0–0.2秒｜甲\n第0.1秒，抵腕回弹。\n0.2–1秒｜乙\n第0.2至0.3秒，钻入逼退。",story)

    def test_short_low_density_takeover(self):
        draft = ("0–5秒｜贴身\n第0至2.5秒，连打压低护腕，截回半臂，长摆荡开反扑，追击越过门槛。"
                 "第2.5至3.5秒，回扫，下潜，三环暴转。第3.5至5秒，升龙拳冲入云层。")
        result = self.check(draft, flags=("--motion","--fail-on-review"),rc=3)
        self.assertTrue(result["passed"] and result["review_required"])
        self.assertTrue(any("0–2.5秒" in w for w in result["risk_warnings"]))
        self.assertTrue(any("2.5–3.5秒" in w for w in result["risk_warnings"]))
        self.assertFalse(self.check(draft,flags=("--clean",))["review_required"])
        self.check(draft.replace("截回半臂，长摆荡开反扑，","").replace("回扫，下潜，三环暴转","双肩前扣"),
                   flags=("--motion","--fail-on-review"))

    def test_orbit_across_beats_and_chasing_with_no_distance(self):
        bad = "0–3秒｜追入\n第0秒，追者蹬离，机位沿外弧绕向背后。第1秒，镜头完成360度环绕，机位先刹住。"
        self.assertTrue(self.check(bad)["review_required"])
        self.assertFalse(self.check(bad.replace("追者蹬离","追者俯身"))["review_required"])
        for draft in ["镜头急推，他突然冲刺，速度线飞掠。","连打拳影不断，守方纹丝不动，墙壁崩开。","连打拳影铺开，盾牌炸开金光。","连打后停手，单拍落地，反击。"]:
            self.assertTrue(self.check(draft)["review_required"])
        for draft in ["镜头急推，他全速冲刺，腰带越过门槛。","连打让护腕内折，拳影铺开。","她说「连打后停手」",
                      "避免连打后停手，侧身迎进。","连打骤收，回扫后蓄力。"]:
            self.assertFalse(self.check(draft)["review_required"])

    def test_declared_duration_and_interruptions_without_a_repeat_of_the_label(self):
        draft = "连续追打4.5秒。\n0–5秒｜擂台\n第0至4.5秒，短拳挤入。后靴离开白线。"
        flags = ("--motion","--fail-on-review")
        spec = dict(events=[dict(segment=1,name="追",window=[0,4.5],require=["白线"],
                                 order=["短拳","后靴"],speech=[])],
                    continuous=[dict(name="追打",window=[0,4.5],min_seconds=4.5,events=["追"])])
        self.check(draft, flags=flags,rc=3)
        self.check(draft.replace("连续追打4.5秒","四秒半连续可见的双拳攻防"),flags=flags,rc=3)
        self.check(draft, spec, flags=flags)
        self.check(draft+"甲喊“停手！”",spec,flags=flags,rc=1)
        for insert in ["两人中途停手一秒，再继续。","暂停交手。","退回原位。"]:
            self.check(draft.replace("后靴",insert+"后靴"),spec,flags=flags,rc=3)
        for insert in ["不停手。","不要停手。","没有停手。","观众喊「停手！」","拳风未停。"]:
            self.check(draft.replace("后靴",insert+"后靴"),spec,flags=flags)
