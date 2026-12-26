"""Text-only review of explicit shot beats. No frame timing inferred from prose."""
from __future__ import annotations

import re

# 行首或句首绝对秒数。孤立的起点延续至下一标记或本镜结束。
BEAT = re.compile(
    r"^\s*第(?P<a>\d+(?:\.\d+)?)(?:(?P<start_half>秒半|秒)?\s*[-–—~～至到]\s*"
    r"(?P<b>\d+(?:\.\d+)?))?秒(?P<half>半)?(?=[，,、：:。\s｜|]|$)"
)
SPEECH = re.compile(r"「[^」\n]*」|“[^”\n]*”")
MOVE = re.compile(r"急推|猛推|推近|推镜|急拉|骤拉|拉远|甩镜|仰甩|环绕|绕拍|横移|跟拍|追拍|切(?:到|向|回|近景|远景|特写)|俯拍|仰拍")
EVEN = re.compile(r"等速|匀速|速度始终不变|同一速度|等间隔(?:重复|出拳|挥拳)|等距回收")
SYNC = re.compile(r"(?:相机|镜头|摄影机|机位)[^。！？；，、\n]{0,18}?(?:同步|同速|等速|匀速|锁在画心|固定大小)")
NEG = re.compile(r"(?:不再|避免|禁止|不要|不可|不能|切忌|拒绝|防止|并非|不让|别|勿|不以|不做)[^，。；！？\n]{0,14}$")


def cue_lines(pairs, segment):
    """Also handle a compact paragraph of sentence-initial beats, preserving line numbers."""
    for number, line in pairs:
        if number == segment["line"]:
            line = line.partition(segment["raw"])[2].lstrip(" 】]）:：|｜")
        start = 0
        masked = SPEECH.sub(lambda m: " " * len(m[0]), line)
        for stop in re.finditer(r"[。！？；]\s*(?=第\d)", masked):
            boundary = stop.end()
            if BEAT.match(line[boundary:]):
                yield number, line[start:boundary]
                start = boundary
        yield number, line[start:]


def beat_groups(pairs, segment):
    """Return (windows, issues). Never silently sort overlapping cues."""
    items, issues = [], []
    for number, line in cue_lines(pairs, segment):
        match = BEAT.match(line)
        if match:
            start = float(match["a"]) + (.5 if match["start_half"] == "秒半" else 0)
            end = float(match["b"]) if match["b"] else None
            if match["half"]:
                if end is None:
                    start += .5
                else:
                    end += .5
            items.append([start, end, [(number, line[match.end():].lstrip(" ，,、:：｜|"))]])
        elif items:
            items[-1][2].append((number, line))
    groups = []
    for i, (start, end, rows) in enumerate(items):
        stop = items[i + 1][0] if i + 1 < len(items) else segment["end"]
        end = stop if end is None else end
        if not segment["start"] <= start < end <= segment["end"] or end > stop:
            issues.append(f"第{rows[0][0]}行镜内标记越界、重叠或倒序，请核实是否使用全片绝对秒数")
        else:
            groups.append((start, end, rows))
    return ([] if issues else groups), issues


# 仅指出同时出现的文字要求。方向延续、固定机位、一镜到底各自都不等于锁构图。
BARRAGE = re.compile(r"连打|快拳|连续出拳|连拳|密集拳|连续抢入|两轮(?:追打|交锋|攻防|连击)|拳影")
FRAME_LOCK = re.compile(
    r"(?:共用|始终|全程|一直|从头到尾|保持不变|固定在|只用|始终保持)[^。！？；，,\n]{0,14}"
    r"(?:中全景|全景|全身|同框|同一构图|同一景别|同一画幅|画面正中|侧面跟拍|大小不变)|"
    r"(?:同一构图|同一景别|同框|全景|全身)[^。！？；，,\n]{0,8}(?:贯穿|拍完|不变|到底)"
)
FOOT = re.compile(r"靴|鞋|脚底|脚下|落脚|脚踝|脚尖|脚跟|前脚|后脚|一脚|足下|踩|跨过")
FACE = re.compile(r"嘴形|嘴型|口型|侧唇|嘴部|脸部|下颌|白须|嘴角|侧脸|开口|对嘴|正脸")
EXCHANGE = re.compile(r"连打|第二轮|连拳|连击|快拳|换手|反击|格挡|反扑|出拳|拳面|抢入")
OVERLAP = re.compile(r"同时|同一瞬|同步|一边|又要|还要|同框|始终|边喊边|一齐|同一画面")
HOLD = re.compile(r"(?:拳面|拳头|拳锋|重拳|终拳)[^。！？；，,\n]{0,10}"
                  r"(?:持续|一直|始终|长时间|久久)(?:压在|贴住|抵着|抵住|压住|顶住|紧贴)")
LATE = re.compile(r"(?:光|特效|烟|尘|火花|闪光|爆炸)[^。！？；\n]{0,12}(?:消散|散尽|褪去|退尽|熄灭|结束|散去)"
                  r"[^。！？；\n]{0,12}才(?:开始)?(?:后仰|失衡|倒飞|退开|滑退|弯腰|倒退|弹开|踉跄)")


def framing_warnings(pairs, label):
    """Flag global and per-shot locks. A lock is a design question, not a ban."""
    notes = []
    for n, line in pairs:
        body = SPEECH.sub(" ", line)
        for m in FRAME_LOCK.finditer(body):
            if NEG.search(body[max(0, m.start()-18):m.start()]) or NEG.search(m[0]):
                continue
            scope = body[max(0, m.start()-90):m.end()+100]
            if BARRAGE.search(scope):
                notes.append(f"{label}第{n}行「{m[0]}」覆盖连续交手。核实要锁的是方向还是景别。"
                             "保留指定构图时用纵深和让位交接，否则让上一轮的失守带出新视角")
                break
        for m in HOLD.finditer(body):
            if (not NEG.search(body[max(0, m.start()-18):m.start()]) and not NEG.search(m[0])
                    and LATE.search(body[m.end():m.end()+80])):
                notes.append(f"{label}第{n}行「{m[0]}」后等退光才见失衡。核对是否刻意延迟，"
                             "瞬发重击应先有受力变化，再让特效收尾")
                break
    return notes


def camera_warnings(pairs, label, duration=None, *, local_only=False):
    body = "\n".join(SPEECH.sub("", line) for _, line in pairs)

    def finds(pattern):
        return [m[0] for m in pattern.finditer(body)
                if not NEG.search(body[max(0, m.start()-18):m.start()])
                and not NEG.search(m[0])]

    warnings = []
    if not local_only:
        warnings.extend(framing_warnings(pairs, label))
    # Only for an explicitly requested contrast in speed. A choice can be intentional.
    even = finds(EVEN)
    if even and not local_only:
        warnings.append(f"{label}有等速或等拍指令「{even[0]}」。核对它是局部对照还是贯穿主动作")
    sync = finds(SYNC)
    if sync and not local_only:
        warnings.append(f"{label}有同步跟随「{sync[0]}」。检查画内大小、间距或地标是否仍能显示主体加速")
    moves = finds(MOVE)
    if duration and 0 < duration <= 2 and len(moves) >= 3:
        warnings.append(f"{label}短时连续调机位（{'、'.join(moves[:4])}），核对接触或转折是否留在画内")
    if duration and 0 < duration <= 2:
        feet, face, exchange = (next(iter(finds(pat)), None) for pat in (FOOT, FACE, EXCHANGE))
        redirect = re.search(r"(?:镜头|机位|摄影机)[^。！？\n]{0,16}(?:下压|下沉|俯|仰|上摇|下摇)|"
                             r"抬到|切到|切向|甩向|切回|切特写", body)
        if feet and face and exchange and (redirect or (finds(OVERLAP) and finds(BARRAGE))):
            warnings.append(f"{label}脚下、面部和交手争夺视线（{feet}、{face}、{exchange}）。"
                            "先看哪一处改变局面，让上一动作的结果带出下一处，别为看齐三处拉远整轮")
    return warnings


def review_shot(pairs, seg, index, motion):
    windows, warnings = beat_groups(pairs, seg)
    stats = []
    if motion:
        warnings.extend(camera_warnings(pairs, f"第{index}镜", seg["end"]-seg["start"]))
    for a, b, rows in windows:
        count = sum(len("".join(line.split())) for _, line in rows)
        rate = count / (b-a)
        stats.append(dict(start=a, end=b, line=rows[0][0], chars=count, chars_per_second=round(rate, 1)))
        label = f"第{index}镜 {a:g}–{b:g}秒（第{rows[0][0]}行）"
        if rate > 110:
            warnings.append(f"{label}镜内局部密度约{rate:.1f}字/秒。复查调机位、台词与动作能否同时看清")
        if motion and b-a <= 2 < seg["end"]-seg["start"]:
            # Movement and cadence cues were already checked at shot level.
            warnings.extend(camera_warnings(rows, label, b-a, local_only=True))
    return stats, warnings


def repeated_routes(groups):
    """Flag adjacent identical multi-move sequences for review, not repeated static framing."""
    notes = []
    previous = []
    for i, pairs in enumerate(groups, 1):
        body = "\n".join(SPEECH.sub("", line) for _, line in pairs)
        route = [m[0] for m in MOVE.finditer(body)
                 if not NEG.search(body[max(0, m.start()-18):m.start()])]
        if len(route) >= 3 and route == previous:
            notes.append(f"第{i-1}、{i}镜连续使用同一组运镜（{'、'.join(route[:5])}），"
                         "确认是有意呼应，或给后一次转折换观察位置")
        previous = route
    return notes
