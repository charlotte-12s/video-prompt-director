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

    def test_middle_can_drift_while_ending_on_time(self):
        data = dict(fps=24, frames=1081, checks=[
            dict(type='cue', name='mid', target_seconds=19, observed=369),
            dict(type='cue', name='hit', target_seconds=35, observed=822, tolerance_frames=2),
            dict(type='cue', name='end', target_seconds=42, observed=1012, tolerance_frames=4)])
        mid, hit, end = audit(data)
        self.assertEqual((mid['delta_frames'],mid['delta_seconds'],mid['state']),(-87,-3.625,'仅测量'))
        self.assertEqual((hit['delta_seconds'],hit['state']),(-0.75,'偏离'))
        self.assertEqual((end['delta_frames'],end['state']),(4,'标记相符'))

    def test_fractional_cue(self):
        r = self.verify(type='cue', target_seconds=1.001, observed=24, tolerance_frames=0)
        self.assertEqual((r['delta_frames'], r['state']), (0, '标记相符'))
        r = self.verify(type='cue', target_seconds=1, observed=24, tolerance_frames=0)
        self.assertEqual((r['delta_seconds'],r['state']), (0.001,'偏离'))
        self.assertEqual(self.verify(type='cue', target_seconds=0, observed=None)['state'],'待核')

    def test_kana_comparison(self):
        for given, heard, state in [('こてんりきがく','コテン リキガク','标记相符'),
                                   ('こてんりきがく','コクテンリキガク','偏离'),
                                   ('ブレイク','ﾌﾞﾚｲｸ','标记相符'),
                                   ('ひかりでしばる',None,'待核'),
                                   ('クラウン','くらうん','标记相符'),
                                   ('スーパー','スパー','偏离'),
                                   ('きって','きて','偏离'),
                                   ('きゃく','きやく','偏离'),
                                   ('かんそく','かそく','偏离')]:
            with self.subTest(given=given, heard=heard):
                self.assertEqual(self.verify(type='reading',expected=given,observed=heard)['state'],state)

    def test_bad_cue_and_reading_inputs(self):
        for args in [dict(target_seconds=0),dict(target_seconds=10.01,observed=0),
                     dict(target_seconds=-1,observed=None),dict(target_seconds=True,observed=3),
                     dict(target_seconds=1,observed=240),dict(target_seconds=1,observed=2,tolerance_frames=-1)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.verify(type='cue', **args)
        for args in [dict(expected='テスト'),dict(expected='古典', observed=None),
                     dict(expected='コテン',observed=''),dict(expected='コテン',observed='・ー')]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.verify(type='reading', **args)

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

    def test_tracking_gap_and_ground_displacement(self):
        rows = [[10,30,60,95],[16,50,60,95],[22,70,80,90],[28,90,110,90]]
        r = self.verify(type="track", observed=rows)
        self.assertEqual(r["step_frames"],6)
        self.assertEqual(r["landmark_step"],[20,20,20])
        self.assertEqual(r["a_step"],[0,20,30])
        self.assertEqual(r["a_relative_step"],[-20,0,10])
        self.assertEqual(r["b_relative_step"],[-20,-25,-20])
        self.assertEqual(r["signed_gap"],[35,35,10,-20])
        self.assertEqual(r["gap_step"],[0,-25,-30])
        self.assertEqual(r["state"],"仅测量")

    def test_tracking_rejects_incomparable_input(self):
        rows = [[1,20,5,10],[6,20,6,10]]
        for tail in [[], [[9,20,10,20]], [[11,1,2]], [[11,2,3,None]], [[11,True,3,25]], [[11,0,float('nan'),4]]]:
            with self.subTest(tail=tail), self.assertRaises(ValueError):
                self.verify(type='track',observed=rows+tail)
        self.assertEqual(self.verify(type='track',observed=None)['state'],'待核')

    def test_impact_recoil_can_precede_loss_of_balance(self):
        r = self.verify(type='impact',contact=90,local=90,balance=114,release=92)
        self.assertEqual(r["local"]["delay_frames"],0)
        self.assertEqual(r["balance"]["delay_seconds"],1.001)
        self.assertEqual(r["release"]["delay_frames"],2)
        self.assertEqual(r['state'],'仅测量')

    def test_unknown_response_is_not_zero(self):
        r = self.verify(type='impact',contact=10,local=None,balance=14,release=None)
        self.assertEqual(r['state'],'待核')
        self.assertIsNone(r['local'])
        self.assertEqual(r['balance']['delay_frames'],4)
        for b in (9,False,240):
            with self.assertRaises(ValueError):
                self.verify(type='impact',contact=10,local=10,balance=b,release=20)

    def test_cumulative_duration_does_not_imply_continuity(self):
        r = self.verify(type='continuous',window=[30,90],observed=[[24,36],[51,99]])
        self.assertEqual(r['state'], '偏离')
        self.assertEqual(r['total_frames'], r['target_frames'])
        self.assertEqual(r['longest_frames'], 48)
        self.assertEqual(r['longest_seconds'], 2.002)
        self.assertEqual(r['longest_in_window'], 39)
        self.assertEqual(r['covered_frames'], 45)
        self.assertEqual(r['uncovered'], [[36,51]])
        self.assertEqual(r['uncovered_frames'],15)

    def test_contiguous_camera_change_and_last_frame(self):
        marks = [[30,42],[42,87],[87,240]]
        r = self.verify(type='continuous',window=[40,240],observed=marks)
        self.assertEqual(r['state'], '标记相符')
        self.assertEqual(r['longest_run'],[30,240])
        self.assertEqual(r['longest_in_window'],200)
        self.assertEqual(r['uncovered'],[])
        self.assertEqual(marks[0],[30,42])

    def test_unseen_is_not_absent(self):
        r = self.verify(type='continuous', window=[10,30], observed=None)
        self.assertEqual(r['state'],'待核')
        self.assertNotIn('covered_frames',r)
        for segments in ([], [[0,10],[30,90]]):
            r = self.verify(type='continuous', window=[10,30], observed=segments)
            self.assertEqual(r['state'],'偏离')
            self.assertEqual(r['uncovered'],[[10,30]])
            self.assertEqual(r['longest_in_window'],0)

    def test_malformed_run_data(self):
        for bad in [False, 1, [False,2],[2,2],[-1,3],[8,7],[7,241],[1,4,9],[None,10]]:
            with self.subTest(pair=bad):
                with self.assertRaises(ValueError):
                    self.verify(type='continuous',window=bad,observed=None)
                with self.assertRaises(ValueError):
                    self.verify(type='continuous',window=[0,10],observed=[bad])
        for bad in [['z'],[[1,3],[2,4]],[[5,9],[0,3]],'']:
            with self.assertRaises(ValueError):
                self.verify(type='continuous',window=[0,10],observed=bad)
        with self.assertRaises(ValueError):
            self.verify(type='continuous',window=[0,30])

    def test_compare_coverage_to_independent_count(self):
        # All 256 occupancy patterns, including truncated starts and ends.
        for mask in range(256):
            marks = [[i,i+1] for i in range(8) if mask & (1 << i)]
            r = self.verify(type='continuous',window=[1,7],observed=marks)
            target = ''.join('1' if mask & (1 << i) else '0' for i in range(1,7))
            self.assertEqual(r['covered_frames'],target.count('1'))
            self.assertEqual(r['uncovered_frames'],target.count('0'))
            self.assertEqual(r['longest_in_window'],max(map(len,target.split('0'))))
            self.assertEqual(r['state']=='标记相符','0' not in target)

    def test_even_run_inside_irregular_phrase(self):
        r = self.verify(type='cadence',observed=[1,7,10,13,16,19,24,27])
        self.assertEqual(r['state'],'仅测量')
        self.assertEqual(r['equal_runs'],[dict(start=7,last=19,interval_frames=3,intervals=4)])
        self.assertFalse(self.verify(type='cadence',observed=[0,5,10,13,18])['equal_runs'])

    def test_24fps_rush_regression(self):
        # Manually tagged short take. Start is nearly on time, following phase absent.
        data = dict(frames=1081, fps=24, checks=[
            dict(name="连打",type="continuous",window=[834,942],splits=[882],observed=[[835,876]]),
            dict(name="终击",type="cue",target_seconds=40.25,observed=904)])
        r, last = audit(data)
        self.assertEqual(r["state"],"偏离")
        self.assertEqual((r["start_gap_frames"],r["end_gap_frames"],r["internal_gap_frames"]),(1,66,0))
        self.assertEqual((r["target_seconds"],r["longest_seconds"],r["longest_shortfall_frames"]),(4.5,1.7083,67))
        self.assertEqual([x["covered_frames"] for x in r["slices"]],[41,0])
        self.assertEqual(r["coverage_percent"],37.96)
        self.assertEqual(last["delta_frames"],-62)

    def test_separate_truncation_shift_and_interruption(self):
        def check(runs):
            return self.verify(type="continuous",window=[10,70],splits=[40],observed=runs)
        late = check([[20,80]])
        self.assertEqual((late["start_gap_frames"],late["longest_shortfall_frames"]),(10,0))
        mid = check([[10,35],[45,70]])
        self.assertEqual(mid["internal_gap_frames"],10)
        self.assertEqual([s["missing_frames"] for s in mid["slices"]],[5,5])
        for t in [[],[[0,10]]]:
            self.assertNotIn("start_gap_frames",check(t))
            self.assertEqual(check(t)["uncovered_frames"],60)
        self.assertNotIn("coverage_percent",check(None))
        for bad in [[0],[10],[70],[30,30],[40,20],[-1],[True],False,None]:
            with self.assertRaises(ValueError):
                self.verify(type="continuous",window=[10,70],observed=[],splits=bad)

    def test_voice_onset_and_overlap(self):
        def check(voice):
            return self.verify(type="continuous",window=[10,70],observed=[[10,70]],voice=voice)
        self.assertEqual(check([0,10])["voice_overlap"]["covered_frames"],0)
        self.assertEqual(check([5,20])["state"],"偏离")
        self.assertEqual(check([5,20])["voice_overlap"]["covered_frames"],10)
        self.assertEqual(check([10,20])["state"],"标记相符")
        self.assertEqual(check([69,90])["voice_overlap"]["covered_frames"],1)
        self.assertEqual(check([70,80])["state"],"偏离")
        self.assertEqual(check(None)["state"],"待核")

    def test_camera_pan_and_zoom(self):
        rows = [[0,0,20,80],[3,10,50,170],[6,20,100,180]]
        def check(other):
            return self.verify(type="track",observed=rows,second_landmark=other)
        r = check([100,210,220])["relative_to_span"]
        self.assertEqual(r["a_step"],[0,0.2])
        self.assertEqual(r["b_step"],[0,0])
        self.assertEqual(r["gap_step"],[0,-0.2])
        for bad in [[100,210],[0,100,220],[-10,0,220],[100,None,220]]:
            with self.assertRaises(ValueError):
                check(bad)
