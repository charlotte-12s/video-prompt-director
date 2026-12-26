import hashlib,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from check_take import audit

class Evidence(unittest.TestCase):
    def verify(self, **row):
        return audit(dict(frames=240,fps='24000/1001',checks=[dict(name='test',**row)]))[0]

    def test_training_sample(self):
        data = json.loads(Path(__file__).with_name('sample_take.json').read_text(encoding='utf8'))
        order, rebound, cue, board, signal = audit(data)
        self.assertEqual((order['state'], order['counts']), ('偏离', [2, 3]))
        self.assertEqual((rebound['state'], rebound['seconds']), ('仅测量', 0.3))
        self.assertEqual((cue['state'], cue['frames']), ('标记相符', -4))
        self.assertEqual((board['state'], board['frames']), ('偏离', 55))
        self.assertEqual(signal['state'], '待核')

    def test_same_count_wrong_actor(self):
        for obs,want in [([[3,'甲'],[12,'乙']],'标记相符'),([[3,'乙'],[12,'甲']],'偏离'),(None,'待核'),([],'偏离')]:
            self.assertEqual(self.verify(type='events',expected=['甲','乙'],observed=obs)['state'],want)

    def test_measurements(self):
        self.assertEqual(self.verify(type='span',start=216,end=240)['seconds'],1.001)
        self.assertEqual(self.verify(type='offset',start=44,end=40,max_frames=-1)['state'],'标记相符')
        self.assertEqual(self.verify(type='span',start=1,end=None,max_frames=2)['state'],'待核')

    def test_cadence(self):
        regular = self.verify(type='cadence',observed=[0,6,12,18])
        self.assertEqual(regular['state'], '仅测量')
        self.assertEqual(regular['interval_frames'], [6,6,6])
        changing = self.verify(type='cadence',observed=[222,230,235,239])
        self.assertEqual(changing['interval_frames'], [8,5,4])
        self.assertEqual(changing['interval_seconds'], [0.3337,0.2085,0.1668])
        self.assertEqual(self.verify(type='cadence',observed=None)['state'], '待核')

    def test_invalid_cadence(self):
        for marks in ([],[4],[4,4],[12,6],[2,240],[0,False],[3,None],['3',4]):
            with self.subTest(marks=marks), self.assertRaises(ValueError):
                self.verify(type='cadence',observed=marks)
        with self.assertRaises(ValueError):
            self.verify(type='cadence')

    def test_invalid(self):
        for row in [dict(type='span',start=1,end=4,max_frame=2),dict(type='events',expected=['甲'],observed=[[3,'甲'],[3,'甲']]),dict(type='events',expected=[],observed=[[240,'甲']]),dict(type='span',start=9,end=8),dict(type='events',expected=[])]:
            with self.assertRaises((ValueError,KeyError)):
                self.verify(**row)

    def test_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'file'
            p.write_bytes(b'clean')
            data=dict(fps=24,frames=24,sha256=hashlib.sha256(b'clean').hexdigest(),checks=[dict(name='tail',type='span',start=0,end=24)])
            self.assertEqual(audit(data,p)[0]['seconds'],1)
            p.write_bytes(b'raw')
            with self.assertRaises(ValueError):
                audit(data,p)
