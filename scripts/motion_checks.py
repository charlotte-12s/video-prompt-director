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


# 只在同一局部动作中找竞争信号。不能由词表断言出拳、遮挡或实际时长。
FIRST = re.compile(r"首拳|第一(?:记|下)?(?:直|短|重)?拳|第一下(?:打|撞|抵|落)|首击")
FOLLOW = re.compile(r"后拳|第二拳|换手|另一拳|后手|连(?:打|击|拳)|密集|快拳|短拳|追拳|连敲|连续出拳")
DIVERSION = re.compile(
    r"(?:切到|切向|特写|转拍|单拍|插入|转看|切出|切至)[^，。；！？\n]{0,9}"
    r"(?:落地|嘴|侧脸|脚跟|观众|表情|远景|特写|镜片|掉落)|"
    r"(?:远处|背景|后景|身后|巨钟|铜钟|方块|石块|重物|台阶|空阶|高台|楼顶|吊灯|碎石|塔楼|箱子)"
    r"[^，。；！？\n]{0,15}(?:落下|落地|坠入|砸入|炸开|落入|坠落|爆开|坍塌|落水|砸下|落进|倒塌|掉落)(?!声|音)|"
    r"(?:停手|停拳|收拳|站定|等到)[^。；！？\n]{0,14}(?:看|等待|等到|亮相|念完|读完|说完|喊完)")
OPTIC = re.compile(r"光(?:束|丝|线|柱|带|缆|索|链|路)|射线|激光|(?:一道|一条|射出|牵出|拉出)金线|能量(?:丝|线|束|带)")
ENDPOINT = re.compile(r"拳(?:背|套|锋|面|头)|金拳|掌心|[左右手]腕|指尖|护腕|杖尖|剑尖|枪口|胸甲|胸板|盾心")
PORTRAIT = re.compile(r"侧唇|嘴部|唇形|嘴形|侧脸|眼睛|眼鼻|口型|正脸|嘴角|眉眼")
SEPARATE = re.compile(r"(?:脸|唇|眉眼|线|光束|嘴|光带)[^。！？；，\n]{0,10}"
                      r"(?:错开|错层|避开|下方|上方|下沿|侧下|侧上|上半幅|下半幅|左下|右下|画角|负空间)|"
                      r"避开(?:脸|嘴|眼|光)|留出净空|净空带|胸下空隙|画外续声|画外续完")
ORBIT = re.compile(r"(?:环绕|绕拍|运镜|机位|摄影机|镜头)[^。！？；\n]{0,24}?"
                   r"(?:360\s*(?:度|°)|(?:绕|转)(?:行|满|完|拍|过)?(?:一整|一|整)(?:圈|周))|"
                   r"(?:360\s*(?:度|°)|整圈)(?:连续|高速|的)?(?:环绕|运镜|绕拍)")
SPRINT = re.compile(r"蹬离|再蹬|蹬地|突进|冲刺|起跳|冲过|猛冲|跨越|越过|疾冲|飞身|踏过")
RAPID = re.compile(r"连打|连续出拳|连环拳|密集(?:的)?(?:短|快|直)?拳|连续快拳|连番快拳|连击")
CONTACT = re.compile(r"击中|命中|砸中|撞上|打中|打在|撞在|落在|敲在|抵实|抵上|压上|碰上|接触")
RESULT = re.compile(
    r"内折|后仰|退开|退了|踉跄|压低|沉下|弹开|内陷|凹|压陷|压沉|抬高|逼退|弹回|弹起|弯腰|收紧|"
    r"失衡|折腰|弯折|震退|退过|退至|倒飞|让位|挤|坍|错位|变形|压扁|顶回|偏转|退步|卸力|失守|撞退|挑开|崩开|失去|滑退")
RUSH_CAMERA = re.compile(r"(?:镜头|机位|摄影机)[^。！？；，\n]{0,8}(?:猛推|急推|推近|拉近|跟拍|推进|向前冲|飞速前移)")
REACH_ONLY = re.compile(r"原地(?:伸|挥|出|抡|摆)|双脚(?:始终)?(?:钉|不动)|只(?:有|靠|见)?(?:伸臂|手臂|拳头)|两人间距不变|双方距离不变")
BEAM_SOURCE = re.compile(r"眼中射出|吐息|从(?:口|嘴|眼|目光)(?:中|里|内|部)?(?:射|喷|吐|发)")


def action_text(rows):
    raw = "\n".join(SPEECH.sub(" ", line) for _, line in rows)
    # Ignore prohibitions in their own clause, not a later positive action.
    return re.sub(r"(?:不要|避免|不可|不能|不再|禁止|勿|切忌|不让|防止|不切|不许|(?<![分区识景])别)"
                   r"[^，。！？；,;\n]*", " ", raw)


def focus_warnings(rows, label):
    """Read adjacent lines within a beat, even when the shot average is low."""
    body = action_text(rows)
    notes = []
    for first in FIRST.finditer(body):
        after = body[first.end():first.end()+165]
        aside = DIVERSION.search(after)
        if aside and FOLLOW.search(after[aside.end():]) and not FOLLOW.search(after[:aside.start()]):
            notes.append(f"{label}首拳与续拳之间出现「{aside[0]}」。核对是否要另看一件事，"
                         "让回弹直接带入下一拳，同拍事件可只在护具上留反光或声音")
            break
    if (PORTRAIT.search(body) and OPTIC.search(body) and ENDPOINT.search(body)
            and not SEPARATE.search(body) and not BEAM_SOURCE.search(body)):
        notes.append(f"{label}脸、光路与手或器物同拍。核对连线会不会被嘴眼截断，"
                     "先露清两端，或把说话人的脸移到连线侧下方")
    orbit = ORBIT.search(body)
    if orbit and SPRINT.search(body) and not re.search(
            r"(?:镜头|机位|摄影机)[^。！？；，\n]{0,8}(?:提前停|先停|先刹|停稳后)", body[orbit.end():]):
        notes.append(f"{label}整圈运镜与突进共用一拍。核对人物越过地标时机位能否让开，"
                     "确认环绕没有抵消加速或遮住落点")
    if RUSH_CAMERA.search(body) and REACH_ONLY.search(body):
        notes.append(f"{label}推跟与站定或伸臂同拍。若需要突进，遮去手臂看髋与地标、双方间距是否真变")
    if (RAPID.search(body) and CONTACT.search(body) and not RESULT.search(body)
            and re.search(r"拳|甲|盾|踢|掌|肘|踹|膝|格挡|挥剑|持棍", body)):
        notes.append(f"{label}连击写到触点，未辨出具体受力后果。检查挡住时哪处让位、下一拳为何改线")
    return notes


def review_shot(pairs, seg, index, motion):
    windows, warnings = beat_groups(pairs, seg)
    stats = []
    if motion:
        warnings.extend(camera_warnings(pairs, f"第{index}镜", seg["end"]-seg["start"]))
        if not windows:
            warnings.extend(focus_warnings(pairs, f"第{index}镜"))
        for (_, end, left), (start, _, right) in zip(windows, windows[1:]):
            if end < start and RAPID.search(action_text(left)) and RAPID.search(action_text(right)):
                warnings.append(f"第{index}镜 {end:g}–{start:g}秒两段连击之间没有动作标记。"
                                "若要求连续，核对是否漏写换手和追步，有意停顿则保留")
    for a, b, rows in windows:
        count = sum(len("".join(line.split())) for _, line in rows)
        rate = count / (b-a)
        stats.append(dict(start=a, end=b, line=rows[0][0], chars=count, chars_per_second=round(rate, 1)))
        label = f"第{index}镜 {a:g}–{b:g}秒（第{rows[0][0]}行）"
        if rate > 110:
            warnings.append(f"{label}镜内局部密度约{rate:.1f}字/秒。复查调机位、台词与动作能否同时看清")
        if motion:
            warnings.extend(focus_warnings(rows, label))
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
