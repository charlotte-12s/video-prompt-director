# coding: utf-8
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from check_assets import verify


class Assets(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.path = root/"manifest.json"
        self.text = root/"p.txt"
        self.text.write_text('@图片1 小满正面 左眉痣\n@图片2 小满衣领 雨衣\n',encoding="utf-8")
        self.lib = {}
        for i, cue in [('a','正面'),('b','衣领')]:
            (root/i).write_bytes(i.encode())
            self.lib[i]=dict(file=i,card='雨天',field=cue,usage='input',cue=cue,
                             sha256=hashlib.sha256(i.encode()).hexdigest())
        self.shot=dict(id='S',prompt='p.txt',active=['雨天'],order=['a','b'])
        self.cards={'雨天':dict(required_fields=['正面','衣领'],fixed=['左眉痣'],exclude=['右眉痣'])}

    def check(self):
        self.path.write_text(json.dumps(dict(images=self.lib,shots=[self.shot],cards=self.cards)),encoding='utf-8')
        return verify(self.path)

    def test_ok(self):
        self.assertEqual(self.check(),['S a→b'])

    def test_review_only(self):
        self.lib['b']['usage']='study'
        self.assertRaises(ValueError,self.check)

    def test_wrong_variant(self):
        self.lib['a']['card']='晴天'
        self.assertRaises(ValueError,self.check)

    def test_reorder(self):
        self.shot['order'].reverse()
        self.assertRaises(ValueError,self.check)

    def test_changed_bytes(self):
        (self.path.parent/'a').write_bytes(b'x')
        self.assertRaises(ValueError,self.check)

    def test_duplicate_field(self):
        self.lib['b']['field']='正面'
        self.assertRaises(ValueError,self.check)

    def test_missing_view(self):
        self.cards['雨天']['required_fields'].append('侧面')
        self.assertRaises(ValueError,self.check)

    def test_wrong_side(self):
        self.text.write_text('@图片1 正面 左眉痣\n@图片2 衣领 右眉痣',encoding='utf-8')
        self.assertRaises(ValueError,self.check)

    def test_outside_root(self):
        self.lib['b']['file']='../outside'
        self.assertRaises(ValueError,self.check)

    def test_extra_number(self):
        self.text.write_text('@图片1 正面 左眉痣\n@图片2 衣领 同@图片4',encoding='utf-8')
        self.assertRaises(ValueError,self.check)
