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


def track(samples, frame, fps, name):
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
    return dict(sample_frames=positions, step_frames=steps[0], step_seconds=round(float(steps[0]/fps),4),
                landmark_step=changes(mark), a_step=changes(left), b_step=changes(right),
                a_relative_step=changes(difference(left,mark)),
                b_relative_step=changes(difference(right,mark)), signed_gap=gaps,
                gap_step=changes(gaps), basis='同轴画内位置，乙减甲为有向间距，不能据此推断三维速度')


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


def continuous(window, observed, frame, fps, name):
    """Compare tagged half-open runs with one required, uninterrupted window."""
    def bounds(pair):
        require(isinstance(pair, list) and len(pair) == 2, name+' 需要 [起帧, 结束帧]，含起不含止')
        a, b = frame(pair[0]), frame(pair[1], True)
        require(a < b, name+' 区间需正长')
        return a, b

    start, stop = bounds(window)
    result = dict(window=window, target_frames=stop-start)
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
    return ('偏离' if missing else '标记相符'), result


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
        if kind == 'events':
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
            keys.add('observed')
            require('observed' in row, name+' 缺少取样或 null')
            if actual is None:
                state = '待核'
            else:
                details = track(actual, frame, fps, name)
        elif kind == 'impact':
            keys.update(('contact','local','balance','release'))
            state, details = impact(row, frame, fps, name)
        elif kind == 'continuous':
            keys.update(('window','observed'))
            require('observed' in row, name+' 未填 observed，无法判断是否已观察')
            state, details = continuous(row['window'], actual, frame, fps, name)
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
