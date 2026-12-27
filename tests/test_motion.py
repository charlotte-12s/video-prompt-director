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
