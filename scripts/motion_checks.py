"""Text-only review of explicit shot beats. No frame timing inferred from prose."""
from __future__ import annotations

import re

if __package__:
    from .view_checks import continuity_risks
else:
    from view_checks import continuity_risks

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


def prefix_rows(pairs, segment, start):
    """Collect all picture text before the matching absolute beat."""
    for n, line in cue_lines(pairs, segment):
        m = BEAT.match(line)
        if m:
            a = float(m["a"]) + (.5 if m["start_half"] == "秒半" or
                                (not m["b"] and m["half"]) else 0)
            if a >= start:
                return
        yield n, line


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
    # Explicit non-combat loops may require uniform motion across their seam.
    loop = (all(re.search(r"无缝循环|匀速(?:往返|旋转|移动)[，, ]*循环|循环播放", part)
                for part in re.split(r"[。！？；\n]", body) if EVEN.search(part))
            and not (BARRAGE.search(body) or EXCHANGE.search(body) or SPRINT.search(body)))
    if even and not local_only and not loop:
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
    r"失衡|折腰|弯折|震退|退过|退至|倒飞|让位|挤|坍|错位|变形|压扁|[打砸撞压]瘪|挑高(?:双臂|手肘|护腕|盾)|顶回|偏转|退步|卸力|失守|撞退|挑开|崩开|失去|滑退")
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


# Pressure on the same stretch of screen time, independent of character count.
# These are prompts to rehearse, not an estimate of what a model can generate.
STOP_RUSH = re.compile(r"(?:连打|快拳|连击)[^，。！？\n]{0,6}(?:骤收|结束|收住|停下|骤停|收尾|告终)|(?:结束|停止|收住)(?:连打|快拳|连击)")
COUNTER = re.compile(r"反扑|反打|反攻|反击|回扫|截回|反手横扫|反身出拳")
RESET = re.compile(r"(?<![不未没别])(?:停手|停拳|停下出拳|中断交手|暂停交手|退回原位|重新摆架|停下来|"
                   r"暂停连打|停下等|插入特写|切到远景|单拍|转拍|停下攻击|切[到至]观众)")
FINISH = re.compile(r"终拳|终结拳|升龙拳|最后一拳蓄|拉弓蓄|蓄势|蓄力|冲入云|冲天而起|星爆|击飞|轰飞")
SHIFT = re.compile(r"换线|变线|长摆|拉长拳|收短回程|缩短回程|拳程骤短|截停|换步|改线|绕到")
PURSUE = re.compile(r"追上|追进|逼过|追打|追击|蹬进|后滑|滑出|退过|越过|掠过|跨过|冲过")
GUARD = re.compile(r"护腕|护臂|肩甲|胸甲|交叉腕|黑腕|护胸|肋甲|盾|格挡|守方|对手")
BODY_MOVES = re.compile(r"(?:髋|腰带|腰扣|胯|躯干|肩头|腰身|胸口|肩线|后脚|脚跟|鞋跟|靴跟|脚底|前脚)"
                        r"[^，。！？\n]{0,10}(?:越|过|蹬|压|急停|撤|横移|挤|错|撞|让|滑|飘|冲|沉|偏|退|转|跨|离|贴)")
RHYTHM = re.compile(r"反蹬|受阻|截停|抵住|刹|急停|刚被|变向|转向|换线|只挪|缩短|回程|猛蹬|先.{0,6}再|收短|突然|弹回|先停|骤停")
GROUND = re.compile(r"门框|门槛|柱边|柱影|墙根|墙缝|边线|白线|枕木|台阶|砖缝|地标|地砖|轨面|桥缝|接缝|台沿|地缝|横梁|绳边|护栏|脚印|栏杆|立柱|标线")
ACTION_SPRINT = re.compile(r"加速(?:冲锋|冲刺|冲出|突进|扑向|逼近)|疾冲|猛冲|冲刺|急冲|突进|全速冲|暴冲")
RUSH_FX = re.compile(r"闪光|火花|星环|拳影|残影|震屏|光爆|爆光|光点|光环|金光|火星")
FIXED = re.compile(r"原地压制|原地格挡|钉住不退|原地练习|练拳|固定靶|站桩练习|原地对练")


RUSH_DURATION = re.compile(
    r"(?:首拳|第一(?:记|下)?拳)[^。！？；，,\n]{0,12}?(?:到|至)(?:末拳|最后一拳)?(?:收手|收离|收拳|离开|弹离)"
    r"(?:正好|恰好|持续|总计|全程|至少|接满|共|整|满){0,3}(?:\d+(?:\.\d+)?|[一二三四五六七八九十两]+)秒半?|"
    r"(?<![第至到–—~\d.])(?:\d+(?:\.\d+)?|[一二三四五六七八九十两]+)秒半?"
    r"(?:的|连续|可见|不停|密集|变速|双拳|拳脚|高速){0,6}(?:连打|追打|连续出拳|攻防|快拳|连击)|"
    r"(?:连打|追打|密集出拳|连续出拳|快拳|连击)(?:要|必须|至少|持续|打满|足足|接满|整整|不停|连续|共|达|满|保持|占){0,4}"
    r"(?:\d+(?:\.\d+)?|[一二三四五六七八九十两]+)秒半?")


def live_rush(body):
    return RAPID.search(STOP_RUSH.sub(" ", body))


def staging_warnings(rows, label, duration, protected=False):
    """Competing changes of intent, and cases where a camera could do all the work."""
    body = action_text(rows)
    notes = []
    if (ACTION_SPRINT.search(body) and (RUSH_CAMERA.search(body) or re.search(r"跟拍|追拍|加速|速度线", body))
            and not (BODY_MOVES.search(body) or (GROUND.search(body) and (PURSUE.search(body) or RHYTHM.search(body)))
                     or re.search(r"(?:间距|空隙|距离)[^，。！？\n]{0,7}(?:缩|合|小|消失|收窄)",body))
            and not (REACH_ONLY.search(body) or re.search(r"瞬移|原地|等速|匀速", body))):
        notes.append(f"{label}冲刺与推跟或速度词同拍，缺少可辨的起速参照。遮住手臂，"
                     "用同一处地标比前后两步的躯干位移，接近时让机位先到")
    if not protected and not live_rush(body):
        return notes
    notes.extend(continuity_risks(rows, label))
    interruption = any(not re.search(r"(?:没有|无需|不曾|并未|不会|不必|不得|从未)$",body[:m.start()])
                       for m in RESET.finditer(body))
    if interruption or FINISH.search(body):
        notes.append(f"{label}连打与停手、转拍或终招共用一段。分清末次收离，"
                     "核对真正连续的可见交手够不够，蓄势和离场另计")
    if (re.search(r"(?:守方|对手|受击者|防守者|两人)[^，。！？\n]{0,6}(?:钉在原地|纹丝不动|始终未动|站在原处|身体不动)", body)
            and (PURSUE.search(body) or RUSH_FX.search(body)) and not FIXED.search(body)):
        notes.append(f"{label}连续出拳但防守者保持原姿。若要追打，核对支点是否松开。"
                     "刻意守在原处时，让护腕、肩缝或承力手出现不同变化")
    elif (RUSH_FX.search(body) and not (RESULT.search(body) or BODY_MOVES.search(body)
            or re.search(r"滑出|后滑|高举|架偏|压弯|后撤|掀开|压到|错开|退回|沉半|顶开|挑高", body))
            and not (CONTACT.search(body) or FIXED.search(body))):
        notes.append(f"{label}快拳和光效可见，未辨出承力变化。去掉拳影，指出先让位的部位和下一拳利用的空隙")
    if (PURSUE.search(body) and GUARD.search(body) and not FIXED.search(body)
            and not (GROUND.search(body) or BODY_MOVES.search(body) or RESULT.search(body))):
        notes.append(f"{label}追打缺少参照。检查守方肩、裤缝或脚跟是否离开旧位置，"
                     "让追者的下一步赶上它")
    if duration and duration <= 3 and COUNTER.search(body) and (SHIFT.search(body) or PURSUE.search(body)):
        extra = "，还有起音" if any(SPEECH.search(s) for _, s in rows) else ""
        notes.append(f"{label}连打里另有反扑、改线或追步{extra}。试着删去后半轮，"
                     "若仍能直接回扫接终招，把拦截并入换手，让追步末姿成为终招唯一入口")
    return notes


def adjacent_warnings(windows, index, protected):
    notes = []
    beats = [(a, b, action_text(rows)) for a,b,rows in windows]
    rapid = [(index,a,b) in protected or bool(live_rush(body)) for a,b,body in beats]
    for i, (a, b, body) in enumerate(beats):
        left = beats[i-1][2] if i and beats[i-1][1] == a else ""
        right = beats[i+1][2] if i+1 < len(beats) and beats[i+1][0] == b else ""
        label = f"第{index}镜 {a:g}–{b:g}秒"
        # A camera that stops at the END of the orbit cannot restore a lost takeoff.
        if (ORBIT.search(body) and SPRINT.search(left)
                and re.search(r"绕向|沿外弧|绕到|环绕|绕拍|转到背|绕行", left)):
            notes.append(f"{label}整圈运镜可能盖过上一拍的蹬离或突进。"
                         "让起跳时的支点留在画内，环绕完成后用同一参照接住加速")
        if (rapid[i] and right and b-a <= 3 and COUNTER.search(body)
                and COUNTER.search(right) and not rapid[i+1]):
            notes.append(f"{label}连打中和收离后各有一次反扑，可能提前转入收尾。"
                         "核对两次是否各有必要，后一次须由最后一串造成的新失守触发")
        if (b-a <= 1.25 and left and rapid[i-1] and COUNTER.search(body) and
                re.search(r"下潜|闪躲|闪过|避过|避开|躲过|后仰", body)
                and re.search(r"拉至|蓄|暴转|蹬裂|拉满|锁成|拉弓|摆架|锁死", body)
                and (FINISH.search(right) or FINISH.search(body))):
            notes.append(f"{label}紧接连打的短段要回击、闪躲、蓄势再接终招。"
                         "压成一次借力或把被动蓄能并入先前回拳，别向前借走追打时间")
    return notes


def review_shot(pairs, seg, index, motion, protected=()):
    windows, warnings = beat_groups(pairs, seg)
    # Include the opening action before a first absolute cue. It used to
    # escape local density/staging review as soon as a later cue existed.
    if windows and seg["start"] < windows[0][0]:
        opening = list(prefix_rows(pairs, seg, windows[0][0]))
        if action_text(opening).strip():
            windows.insert(0, (seg["start"], windows[0][0], opening))
    stats = []
    if motion:
        warnings.extend(camera_warnings(pairs, f"第{index}镜", seg["end"]-seg["start"]))
        if not windows:
            warnings.extend(focus_warnings(pairs, f"第{index}镜"))
            warnings.extend(staging_warnings(pairs, f"第{index}镜", seg["end"]-seg["start"]))
        warnings.extend(adjacent_warnings(windows, index, protected))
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
            warnings.extend(staging_warnings(rows, label, b-a, (index,a,b) in protected))
        if motion and b-a <= 2 < seg["end"]-seg["start"]:
            # Movement and cadence cues were already checked at shot level.
            warnings.extend(camera_warnings(rows, label, b-a, local_only=True))
    return stats, warnings


# Review cues only. A missing match cannot establish off-screen time.
CLASH = re.compile(r"交刃|交锋|对撞|相撞|撞实|激撞|对攻|抢刺|反挑|反击|挑中|磕偏|格挡|劈中|砸中|击中|掀掉|连打|连拳|对拳|拆招|架住")
LINK = re.compile(r"两人|双方|双人|二人|对手|追兵|追者|守方|攻方|彼此|同框|"
                  r"(?:逼|追|扑|压|退|冲|撞|滑|弹|擦|逼退)(?:近|至|到|过|回|开|向|上|抵|出|退|进|离|下|中)[^。！？，；\n]{0,5}(?:身前|肩后|胸甲|杆身|护臂|腕甲|前臂|肘边)|"
                  r"(?:磕|压|拨|砸|挡|挑|架|接|撞|截|扭|扣|掀|弹|托)(?:上|偏|住|开|中|回|起|下|高|落|掉|实)[^。！？，；\n]{0,6}(?:刀|剑|枪|拳|刃|锋|杆|甲|臂|肩|手腕)|"
                  r"(?:刀|剑|枪|拳|刃|锋|杆|甲|臂|肩|肘|护腕)[^。！？，；\n]{0,6}(?:交错|相碰|相撞|折回|被迫|被压|被震|失守|脱手)")
INSERT = re.compile(r"倒影|微距|特写|眼部|瞳孔|靴|脚尖|鞋底|刀光|剑光|电弧|水墙|水幕|烟幕|雾墙|火墙|光幕|浪尖|浪头|爆光|碎屑|火星")
HIT = re.compile(r"撞实|撞上|砸中|命中|击中|对撞|相撞|打中|劈中|碰撞|交刃")
STICK = re.compile(r"(?:定格|停住|僵住|粘住|黏住|维持原姿|保持原姿|停留|静止|纹丝不动)[^。！？，；\n]{0,6}(?:秒|帧|等到|直到)|(?:火花|白光|爆光|光芒|特效)[^。！？，；\n]{0,6}(?:散尽|退尽|消失|结束)[^。！？，；\n]{0,3}才")
BREAK = re.compile(r"弹开|分离|震退|甩开|倒飞|后仰|折回|失衡|滑脱|退开|后退|反弹|退步|弹起|飞出|崩开|后滑")
INTENT = re.compile(r"角力|僵持|蓄力|有意停|刻意停|冻结时间|时间冻结|冲击帧|慢镜|慢动作|慢放|锁刀|锁刃|锁住|压制")


# In a fast exchange, a full visual flourish between a blow and the
# first visible response can invite an unintended held pose.
_ARMOR_HIT = re.compile(r"掀掉|挑中|砸中|撞实|击中|命中|打中|劈中")
_RECOIL = re.compile(r"转肩|折回|屈膝|膝.{0,2}折|失衡|滑脱|踉跄|后仰|弹开|甩开|被迫补步|倒飞|震退|翻身|滑退|肩.{0,3}(?:沉|歪|退|扭)")
_FLOURISH = re.compile(r"水弧|白弧|月弧|光弧|光环|冲击波|火花|水花|电弧|光圈|光幕|气浪|飞墨|雨环")
_FADE = re.compile(r"散尽|消退|熄灭|断成|散成|消失|退去|飞散|散开|落地|落尽")
_TETHER_CHAIN = re.compile(r"铁索|铁链|锁链|长链|长索|钢索|黑索")
_TETHER_ANCHOR = re.compile(r"石桩|门桩|青石柱|石柱|木桩|地桩|铁环|柱环|桩环|拴在|扣牢")
_TETHER_INTERACT = re.compile(r"缠|拽|扯|拉|甩|抡|抽|扫|砸断|崩断|砸碎|砸实|硬架|滑过|钻过")


def delayed_response(body):
    hits = list(_ARMOR_HIT.finditer(body))
    for i, hit in enumerate(hits):
        stop = hits[i+1].start() if i+1 < len(hits) else len(body)
        response = _RECOIL.search(body, hit.end(), stop)
        if response is None:
            continue
        gap = body[hit.end():response.start()]
        effect = _FLOURISH.search(gap)
        if effect and _FADE.search(gap, effect.end()) and not INTENT.search(gap):
            return hit[0], effect[0], response[0]
    return None


def fight_warnings(groups, shots):
    """Find runs bracketed by action, plus explicit holds before recoil."""
    bodies = [action_text(g) for g in groups]
    notes = []
    anchor = None
    tether_shots = []
    tether_anchored = False
    for i, body in enumerate(bodies):
        if _TETHER_CHAIN.search(body) and _TETHER_INTERACT.search(body):
            tether_shots.append(i + 1)
            if _TETHER_ANCHOR.search(body):
                tether_anchored = True
        if i and shots[i-1]["end"] != shots[i]["start"]:
            anchor = None
        if not INTENT.search(body):
            delayed = delayed_response(body)
            if delayed:
                strike, effect, reaction = delayed
                notes.append(f"第{i+1}镜「{strike}」与「{reaction}」之间写完了「{effect}」的起落。"
                             "查身体是否要等特效退场，快击可让受力与接触同起，余迹留在原地。")
            hit = HIT.search(body)
            hold = hit and STICK.search(body, hit.end())
            if (hold and not BREAK.search(body, hit.end(), hold.start())
                    and BREAK.search(body, hold.end())):
                notes.append(f"第{i+1}镜命中后可能停等特效或定姿才回弹。核对受力者何时换姿，"
                             "若需快击，让肘或肩先离线，效果跟随余势。指定停格保留")
        if LINK.search(body) or CLASH.search(body):
            if anchor is not None and i-anchor >= 4:
                run = bodies[anchor+1:i]
                a, b = shots[anchor+1]["start"], shots[i-1]["end"]
                if (sum(bool(INSERT.search(s)) for s in run) >= 2
                        and any(CLASH.search(s) for s in bodies[max(0,anchor-1):anchor+1])
                        and CLASH.search(body)
                        and not any(INTENT.search(s) for s in run)):
                    notes.append(f"第{anchor+2}–{i}镜 {a:g}–{b:g}秒连续细节或特效之间缺少明确的双方位置线索。"
                                 "回看追击者如何逼近、对手怎样被迫改招。若有意藏人，核对进入遮挡和重现方向。"
                                 "这是文字候选区间，不能当作成片断点时长")
            anchor = i
    if tether_anchored and len(tether_shots) >= 3:
        sample = "、".join(f"第{n}镜" for n in tether_shots[:4])
        notes.append(f"多镜连续追踪拴桩柔性链索（{sample}等共{len(tether_shots)}镜）。"
                     "纯文生跨镜极易出现链条分叉、粗细漂移或桩柱瞬移，可改单件刚性兵器，或将软链动作收束在单镜内。")
    return notes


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
