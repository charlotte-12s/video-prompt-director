"""Check manually observed event order, offsets and durations. No media inference."""
import argparse
import hashlib
import json
import math
from itertools import groupby
from fractions import Fraction
from pathlib import Path
import sys
import unicodedata


def require(ok, message):
    if not ok:
        raise ValueError(message)


def label(value):
    return isinstance(value, str) and bool(value.strip())


def kana(value):
    """Compare manually transcribed readings, retaining small kana and long vowels."""
    require(label(value), '读音须为非空假名')
    out = []
    for c in unicodedata.normalize('NFKC', value):
        if c.isspace() or c == '・':
            continue
        if 'ァ' <= c <= 'ヶ':
            c = chr(ord(c) - 0x60)
        require('ぁ' <= c <= 'ゖ' or c == 'ー', '读音只填口播假名，不含汉字或句末标点')
        out.append(c)
    require(any(c != 'ー' for c in out), '读音缺假名')
    return ''.join(out)


def track(samples, frame, fps, name, second_landmark=None):
    """One comparable, uninterrupted view. Horizontal or vertical coordinates on one axis."""
    require(isinstance(samples, list) and len(samples) >= 3,
            name+' 至少三次取样，每行填帧号、地标、甲、乙在同一轴上的位置')
    require(all(isinstance(r, list) and len(r) == 4 for r in samples), name+' 缺少坐标')
    positions = [frame(r[0]) for r in samples]
    steps = [b-a for a,b in zip(positions,positions[1:])]
    require(steps[0] > 0 and len(set(steps)) == 1, name+' 必须递增、等帧距取样')
    for r in samples:
        require(all(type(x) in (float,int) and math.isfinite(x) for x in r[1:]),
                name+' 坐标须为有限数值，缺少证据请整组填 null')
    _, mark, left, right = zip(*samples)

    def difference(xs, ys):
        return [round(x-y, 4) for x,y in zip(xs,ys)]

    def changes(xs):
        return difference(xs[1:], xs[:-1])

    gaps = difference(right,left)
    result = dict(sample_frames=positions, step_frames=steps[0], step_seconds=round(float(steps[0]/fps),4),
                landmark_step=changes(mark), a_step=changes(left), b_step=changes(right),
                a_relative_step=changes(difference(left,mark)),
                b_relative_step=changes(difference(right,mark)), signed_gap=gaps,
                gap_step=changes(gaps), basis='同轴画内位置，乙减甲为有向间距，不能据此推断三维速度')

    if second_landmark is not None:
        require(isinstance(second_landmark,list) and len(second_landmark) == len(positions)
                and all(type(n) in (int,float) and math.isfinite(n) for n in second_landmark),
                name+' 每帧须给同一第二地标的有限坐标')
        widths = [b-a for a,b in zip(mark,second_landmark)]
        require(all(w > 0 for w in widths) or all(w < 0 for w in widths),
                name+' 两参照重合或换边，请分段取样')

        def relative(xs):
            return [(x-m)/w for x,m,w in zip(xs,mark,widths)]

        result['relative_to_span'] = dict(landmark_span=widths, a_step=changes(relative(left)),
                                          b_step=changes(relative(right)),
                                          gap_step=changes([(b-a)/w for a,b,w in zip(left,right,widths)]),
                                          basis='同一平面两参照间距为单位，仅近似扣除平移和统一缩放')
    return result


def impact(row, frame, fps, name):
    """Body response and separation can occur in either order."""
    first = frame(row['contact'])
    result = dict(contact=first)
    unknown = False
    for k in ('local','balance','release'):
        at = row[k]
        if at is None:
            unknown = True
            result[k] = None
            continue
        delta = frame(at)-first
        require(delta >= 0, name+' 反应或分离早于接触，预判动作另记')
        result[k] = dict(frame=at, delay_frames=delta, delay_seconds=round(float(delta/fps),4))
    return ('待核' if unknown else '仅测量'), result


_ABSENT = object()


def continuous(window, observed, frame, fps, name, splits=(), voice=_ABSENT):
    """Compare tagged half-open runs with one required, uninterrupted window."""
    def bounds(pair):
        require(isinstance(pair, list) and len(pair) == 2, name+' 需要 [起帧, 结束帧]，含起不含止')
        a, b = frame(pair[0]), frame(pair[1], True)
        require(a < b, name+' 区间需正长')
        return a, b

    start, stop = bounds(window)
    edges = [start, *(frame(t) for t in splits), stop]
    require(all(a < b for a,b in zip(edges,edges[1:])), name+' 切分帧须递增并严格落在目标窗内')
    result = dict(window=window, target_frames=stop-start, target_seconds=round(float((stop-start)/fps),4))
    if voice is not _ABSENT and voice is not None:
        bounds(voice)
    if observed is None:
        return '待核', result
    require(isinstance(observed, list), name+' observed 需要连续段列表或 null')
    runs = []
    for pair in observed:
        a, b = bounds(pair)
        require(not runs or a >= runs[-1][1], name+' 连续段须有序且不能重叠')
        if runs and a == runs[-1][1]:
            runs[-1][1] = b
        else:
            runs.append([a, b])
    clipped = [[max(start,a), min(stop,b)] for a,b in runs if a < stop and b > start]
    missing = []
    cursor = start
    for a,b in clipped:
        if cursor < a:
            missing.append([cursor,a])
        cursor = b
    if cursor < stop:
        missing.append([cursor, stop])

    def size(span):
        return span[1]-span[0]

    longest = max(runs, key=size, default=None)
    length = size(longest) if longest else 0
    result.update(runs=runs, total_frames=sum(map(size, runs)),
                  longest_run=longest, longest_frames=length,
                  longest_seconds=round(float(length/fps), 4),
                  covered_frames=sum(map(size, clipped)),
                  longest_in_window=max(map(size, clipped), default=0),
                  uncovered=missing, uncovered_frames=sum(map(size, missing)))
    # Coverage of a planned phase is a time measurement only. A full phase
    # can still have the wrong action; verify the actual results with events.
    def coverage(a,b):
        lengths = [max(0,min(b,y)-max(a,x)) for x,y in runs]
        return dict(window=[a,b], covered_frames=sum(lengths),
                    longest_frames=max(lengths,default=0), missing_frames=b-a-sum(lengths))

    result['coverage_percent'] = round(100*result['covered_frames']/(stop-start),2)
    result['longest_shortfall_frames'] = max(0, stop-start-length)
    if splits:
        result['slices'] = [coverage(a,b) for a,b in zip(edges,edges[1:])]
    if clipped:
        result['start_gap_frames'] = clipped[0][0]-start
        result['end_gap_frames'] = stop-clipped[-1][1]
        result['internal_gap_frames'] = sum(y-x for (_,x),(y,_) in zip(clipped,clipped[1:]))
    if voice is not _ABSENT:
        result['voice_overlap'] = None if voice is None else coverage(*voice)
        result['voice_starts_in_action'] = None if voice is None else any(a <= voice[0] < b for a,b in runs)
    if missing or result.get('voice_starts_in_action') is False:
        return '偏离', result
    return ('待核' if voice is None else '标记相符'), result


def reveal(row, frame, name):
    """A required on-screen uncovering. Only inspect the manually tagged view."""
    window, trigger, runs = row['window'], row['trigger'], row['observed']
    require(isinstance(window, list) and len(window) == 2, name+' 需要揭晓核查区间')
    start, stop = frame(window[0]), frame(window[1], True)
    require(start < stop, name+' 区间需正长')
    if trigger is not None and trigger != 'absent':
        require(start <= frame(trigger) < stop, name+' 揭开动作起帧须在区间内')
    require(runs is None or isinstance(runs, list), name+' observed 须为区间列表或 null')
    first, cursor, gaps = None, start, []
    for run in runs or []:
        require(isinstance(run, list) and len(run) == 3, name+' 需要 [起帧,止帧,可见状态]')
        a, b, status = frame(run[0]), frame(run[1], True), run[2]
        require(cursor <= a < b <= stop, name+' 标记须有序、无重叠且在核查区间内')
        require(status in ('covered','partial','full','unknown'), name+' 可见状态无效')
        if cursor < a:
            gaps.append([cursor,a])
        if status == 'unknown':
            gaps.append([a,b])
        elif status in ('partial','full') and first is None:
            first = a
        cursor = b
    if cursor < stop:
        gaps.append([cursor,stop])
    details = dict(window=window, trigger=trigger, first_seen=first, unverified=gaps)
    if trigger == 'absent':
        return '偏离', dict(details, reason='确认未见要求的揭开动作')
    if first is not None and trigger is not None and first < trigger:
        return '偏离', dict(details, reason='动作前已经露出', early_frames=trigger-first)
    if gaps or trigger is None or trigger == start:
        return '待核', dict(details, reason='缺少动作前的遮挡、起帧或连续画面证据')
    if first is None:
        return '偏离', dict(details, reason='目标在核查区间内始终未露出')
    return '标记相符', details


def cadence_runs(points, gaps):
    """Runs of at least three identical intervals, not a quality verdict."""
    at, runs = 0, []
    for step, group in groupby(gaps):
        count = sum(1 for _ in group)
        if count >= 3:
            runs.append(dict(start=points[at], last=points[at+count],
                             interval_frames=step, intervals=count))
        at += count
    return runs


def benchmark(row, frame, fps, name):
    """Compare manually paired landmarks in real time, with no rounding at the boundary."""
    ref = row["reference"]
    require(isinstance(ref, dict) and set(ref) == {"source", "fps", "frames", "start", "end"}
            and label(ref["source"]), name+" 参照需注明来源、帧率、总帧数、起止帧")
    ref_fps = Fraction(str(ref["fps"]))
    total = ref["frames"]
    require(ref_fps > 0 and type(total) is int and total > 0, name+" 参照帧率或总帧数无效")
    a, b = row["start"], row["end"]
    x, y = ref["start"], ref["end"]
    for n in (x, y):
        require(n is None or (type(n) is int and 0 <= n < total), name+" 参照事件帧无效")
    for n in (a, b):
        if n is not None:
            frame(n)
    require(x is None or y is None or x < y, name+" 参照事件顺序错误")
    require(a is None or b is None or a <= b, name+" 实测事件顺序错误")
    detail = dict(reference=ref, start=a, end=b)
    if None in (a, b, x, y):
        return "待核", detail
    actual = (b-a)/fps
    target = (y-x)/ref_fps
    detail.update(seconds=round(float(actual), 5), reference_seconds=round(float(target), 5),
                  delta_seconds=round(float(actual-target), 5), max_delay_frames=int(target*fps))
    return ("偏离" if actual > target else "标记相符"), detail


def audit(data, video=None):
    require(isinstance(data, dict), '需要 JSON 对象')
    fps = Fraction(str(data['fps']))
    total = data['frames']
    require(fps > 0 and type(total) is int and total > 0, '帧率或帧数无效')
    if video is not None:
        digest = hashlib.sha256()
        with Path(video).open('rb') as f:
            for chunk in iter(lambda: f.read(1048576), b''):
                digest.update(chunk)
        require(digest.hexdigest() == data.get('sha256'), '净片与标注文件不匹配，先核对片头裁剪和版本')
    entries = data['checks']
    require(isinstance(entries, list) and entries, '没有标记')
    results, seen = [], set()

    def frame(x, end=False):
        require(type(x) is int and 0 <= x < total + int(end), '帧号越界或非整数')
        return x

    for row in entries:
        require(isinstance(row, dict), '标记项需要对象')
        name, kind = row['name'], row['type']
        require(label(name) and name not in seen, '标记缺名称或重复')
        seen.add(name)
        keys = {'name', 'type', 'note'}
        actual = row.get('observed')
        state, details = '仅测量', {}
        if kind == 'reveal':
            keys.update(('window','trigger','observed'))
            state, details = reveal(row, frame, name)
        elif kind == 'events':
            keys.update(('expected', 'observed'))
            expected = row['expected']
            require(isinstance(expected, list) and all(map(label, expected)), name+' 预期须为事件名列表')
            require('observed' in row, name+' 未填 observed，无法判断是否已观察')
            if actual is None:
                state = '待核'
            else:
                require(isinstance(actual, list), name+' 实测须为列表或 null')
                require(all(isinstance(v, list) and len(v) == 2 and label(v[1]) for v in actual), name+' 每项应为 [起始帧,事件名]')
                frames = [frame(v[0]) for v in actual]
                require(all(a < b for a,b in zip(frames,frames[1:])), name+' 按独立事件起帧递增，同一帧并发请分组')
                got = [v[1] for v in actual]
                state = '标记相符' if expected == got else '偏离'
                details = dict(expected=expected, observed=actual, counts=[len(expected),len(got)])
        elif kind == 'cue':
            keys.update(('target_seconds', 'observed', 'tolerance_frames'))
            target, tolerance = row['target_seconds'], row.get('tolerance_frames')
            require(type(target) in (float, int), name+' 目标秒数须为数字')
            planned = Fraction(str(target)) * fps
            require(0 <= planned < total, name+' 目标时点超出视频')
            require(tolerance is None or (type(tolerance) is int and tolerance >= 0),
                    name+' 容差须为非负整数帧')
            require('observed' in row, name+' 缺少实测帧或 null')
            details = dict(target_seconds=target, observed=actual)
            if actual is None:
                state = '待核'
            else:
                delta = frame(actual) - planned
                details.update(observed_seconds=round(float(actual/fps), 4),
                               delta_seconds=round(float(delta/fps), 4),
                               delta_frames=round(float(delta), 4))
                if tolerance is not None:
                    state = '标记相符' if abs(delta) <= tolerance else '偏离'
        elif kind == 'reading':
            keys.update(('expected', 'observed'))
            expected = kana(row['expected'])
            require('observed' in row, name+' 缺少听辨假名或 null')
            details = dict(expected=row['expected'], observed=actual)
            if actual is None:
                state = '待核'
            else:
                state = '标记相符' if expected == kana(actual) else '偏离'
        elif kind == 'track':
            keys.update(('observed','second_landmark'))
            require('observed' in row, name+' 缺少取样或 null')
            if actual is None:
                state = '待核'
            else:
                details = track(actual, frame, fps, name, row.get("second_landmark"))
        elif kind == 'impact':
            keys.update(('contact','local','balance','release'))
            state, details = impact(row, frame, fps, name)
        elif kind == 'continuous':
            keys.update(('window','observed','splits','voice'))
            require('observed' in row, name+' 未填 observed，无法判断是否已观察')
            splits = row.get('splits', [])
            require(isinstance(splits,list),name+' splits 应为切分帧列表')
            state, details = continuous(row['window'], actual, frame, fps, name, splits, row.get('voice', _ABSENT))
        elif kind == 'cadence':
            keys.add('observed')
            require('observed' in row, name+' 未填 observed，无法判断是否已观察')
            if actual is None:
                state = '待核'
            else:
                require(isinstance(actual, list) and len(actual) >= 2,
                        name+' 至少需要两个同类事件的起帧')
                points = [frame(n) for n in actual]
                gaps = [b-a for a,b in zip(points,points[1:])]
                require(all(n > 0 for n in gaps), name+' 事件起帧须严格递增')
                details = dict(observed=points, interval_frames=gaps,
                               interval_seconds=[round(float(n/fps),4) for n in gaps],
                               equal_runs=cadence_runs(points, gaps))
        elif kind == "benchmark":
            keys.update(("start", "end", "reference"))
            state, details = benchmark(row, frame, fps, name)
        elif kind in ('span','offset'):
            keys.update(('start','end','min_frames','max_frames'))
            a,b = row['start'],row['end']
            low,high = row.get('min_frames'),row.get('max_frames')
            require(all(x is None or type(x) is int for x in (low,high)), name+' 限值须为帧数')
            require(low is None or high is None or low <= high, name+' 限值颠倒')
            if a is not None:
                frame(a)
            if b is not None:
                frame(b, kind=='span')
            if a is None or b is None:
                state = '待核'
            else:
                size = b-a
                require(kind=='offset' or size>0, name+' 区间需正长')
                details = dict(frames=size, seconds=round(float(size/fps),4))
                if low is not None or high is not None:
                    bad = (low is not None and size < low) or (high is not None and size > high)
                    state = '偏离' if bad else '标记相符'
        else:
            raise ValueError(name+' 未知检查类型')
        require(not set(row)-keys, name+' 含未知字段，检查是否拼错')
        results.append(dict(name=name, state=state, **details))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('observations', type=Path)
    parser.add_argument('--video', type=Path, help='可选，按标注中的 SHA-256 核对本地视频身份')
    args = parser.parse_args()
    try:
        results = audit(json.loads(args.observations.read_text(encoding='utf-8-sig')),args.video)
    except (OSError,ValueError,KeyError,TypeError,ArithmeticError) as exc:
        print('无法核查：'+str(exc),file=sys.stderr)
        return 2
    print(json.dumps(dict(results=results, note='只计算人工标记。未自动识别动作、效果、台词、发音或打击感。'),ensure_ascii=False,indent=2))
    return int(any(r['state'] in ('偏离','待核') for r in results))


if __name__=='__main__':
    sys.exit(main())
