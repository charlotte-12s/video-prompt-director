"""Exercise the CLI with an independent, fixed script and per-scene requirements."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_prompt.py"
DRAFT = ('【全片说明】\n外婆在场。\n0–4秒｜上车\n姐姐问“到齐了？”弟弟抢答“等等！”\n'
         '4–8秒｜合影\n姐姐、弟弟、外婆站在一起。外婆挥手，掌心越过窗沿。三人齐声“出发！”')
LINES = [{"text": "到齐了？", "cue": "姐姐问", "segment": 1},
         {"text": "等等！", "cue": "弟弟抢答", "segment": 1},
         {"text": "出发！", "cue": "三人齐声", "segment": 2}]
SPEC = {"dialogue": LINES, "events": [
    {"segment": 2, "name": "合影", "require": ["姐姐", "弟弟", "外婆"]},
    {"segment": 2, "name": "挥手", "require": ["挥手", "越过窗沿"]}]}


class StoryChecks(unittest.TestCase):
    def check(self, text, spec=SPEC, ok=True, args=()):
        with tempfile.TemporaryDirectory() as folder:
            draft = Path(folder) / "稿.txt"
            table = Path(folder) / "核对.json"
            draft.write_text(text, encoding="utf-8")
            table.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            run = subprocess.run([sys.executable, "-B", str(SCRIPT), str(draft), "--json",
                                  "--story-check", str(table), *args], text=True, capture_output=True)
            self.assertEqual(run.returncode, 0 if ok else 1, run.stderr or run.stdout)
            result = json.loads(run.stdout)
            self.assertIs(result["passed"], ok)
            return result

    def test_summon_does_not_count_as_visible_or_counter(self):
        spec = {"quotes": "「」", "dialogue": [
            {"cue": "甲喊", "text": "光れ！", "segment": 1},
            {"cue": "乙答", "text": "今だ！", "segment": 1}],
            "events": [{"segment":1,"name":"反制","require":["双影同框"],
                        "order":["甲喊","双影同框","扑空","乙答","回身"]}]}
        scene = "0–5秒｜对位\n甲喊「光れ！」双影同框，扑空，乙答「今だ！」回身。"
        self.check(scene, spec)
        for a,b in [("双影同框",""),("扑空，乙答「今だ！」","乙答「今だ！」扑空"),
                    ("乙答","甲答"),("今だ！」","今だ！"),("甲喊「光れ！」","")]:
            self.check(scene.replace(a,b),spec,ok=False)
        self.check(scene,dict(spec,quotes="<>"),ok=False)
        self.check(scene,{"quotes":"「」"},ok=False)
        self.check(scene,{"quotes":"「」","events":[
            {"segment":1,"name":"画面","require":["光れ！"]}]},ok=False)
        self.check("甲的「护卫」说“好。”",{"dialogue":[{"text":"好。","cue":"说"}]})

    def test_clean_and_chorus(self):
        result = self.check(DRAFT.replace('抢答“', '抢答： “'), args=("--clean", "--duration", "8"))
        self.assertFalse(result["warnings"])

    def test_duplicate_localized(self):
        errors = self.check(DRAFT.replace('等等！”', '等等！”又说“等！”'), ok=False)["errors"]
        self.assertIn("“等！”", str(errors))
        self.assertNotIn("出发", str(errors))

    def test_intended_repeat(self):
        self.check('甲喊“走！”甲喊“走！”', {"dialogue": [{"cue": "甲喊", "text": "走！"}] * 2})

    def test_missing_or_reordered(self):
        for draft in [DRAFT.replace('弟弟抢答“等等！”', ''),
                      DRAFT.replace('姐姐问“到齐了？”弟弟抢答“等等！”', '弟弟抢答“等等！”姐姐问“到齐了？”')]:
            self.check(draft, ok=False)

    def test_wrong_speaker(self):
        result = self.check(DRAFT.replace("弟弟抢答", "姐姐抢答"), ok=False)
        self.assertIn("弟弟抢答", str(result["errors"]))

    def test_no_unwarranted_speaker_claim(self):
        result = self.check('她说“好。”', {"dialogue": [{"text": "好。"}]})
        self.assertIn("人工核对", str(result["warnings"]))

    def test_wrong_segment(self):
        spec = {"dialogue": [dict(LINES[0], segment=2), *LINES[1:]]}
        self.assertIn("预期第2段", str(self.check(DRAFT, spec, ok=False)["errors"]))

    def test_roster_local_to_scene_excludes_dialogue_and_global(self):
        draft = DRAFT.replace('姐姐、弟弟、外婆', '弟弟、外婆').replace('“出发！”', '“姐姐！”')
        draft += '\n【声画收束】\n姐姐。'
        result = self.check(draft, {"events": SPEC["events"]}, ok=False)
        self.assertIn("姐姐", str(result["errors"]))

    def test_unfinished_action(self):
        self.check(DRAFT.replace("越过窗沿", "停在窗下"), ok=False)
        self.check(DRAFT.replace("挥手", "抬手"), ok=False)

    def test_bad_input(self):
        for spec in [{}, {"dialogues": []}, {"events": []}, {"dialogue": [{"text": ""}]},
                     {"events": [{"segment": True, "name": "问", "require": ["问"]}]},
                     {"events": [{"segment": 4, "name": "问", "require": ["问"]}]}]:
            self.check(DRAFT, spec, ok=False)
        self.check('她说“好。', {"dialogue": []}, ok=False)

    def test_global_header_stats_keep_local_sound_effect(self):
        for header in ("【声画收束】", "【全片声画收束】", "## 声画收束"):
            draft = '0–4秒｜窗前\n【音效】\n风声\n' + header + '\n全场“远响”。'
            result = self.check(draft, {"dialogue": []}, args=("--segment-stats",))
            self.assertEqual(result["timeline"]["segments"][0]["stats"]["non_whitespace_chars"], 8)

class ExactMentions(unittest.TestCase):
    check = StoryChecks.check
    body = "0–4秒｜交手\n第0秒，露出铜钟。他喊「撞钟！」\n第3秒，撞钟，松手。"
    event = {"segment":1, "name":"全镜", "require":["露出铜钟"], "counts":{"撞钟":1}}
    spec = {"quotes":"「」", "events":[event, {"segment":1,"name":"收束","window":[3,4],"require":["撞钟"]}]}

    def test_repetition_and_timing_are_independent(self):
        self.check(self.body, self.spec)
        self.check(self.body.replace("松手","松手后又撞钟"), self.spec, ok=False)
        self.check(self.body.replace("撞钟，松手","松手").replace("露出铜钟","露出铜钟，撞钟"), self.spec, ok=False)
        event = dict(self.event, counts={"撞钟":2})
        self.check(self.body.replace("松手","松手后又撞钟"), dict(self.spec,events=[event]))

    def test_exclude_dialogue_and_earlier_action(self):
        row = dict(self.event,name="前段",window=[0,3],counts={"撞钟":0})
        self.check(self.body, dict(self.spec,events=[row]))

    def test_count_validation(self):
        for val in [{},None,[],{"撞钟":-1},{"":1},{"撞钟":True},{"撞钟":1.2}]:
            with self.subTest(value=val):
                self.check(self.body,dict(self.spec,events=[dict(self.event,counts=val)]),ok=False)
