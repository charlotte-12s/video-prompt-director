"""Advisory checks on picture instructions only. No flash-rate or style inference from media."""
import re

_QUOTE = re.compile(r'「[^」\n]*」|“[^”\n]*”|"[^"\n]*"|『[^』\n]*』')
_NEG = re.compile(
    r"避免|严禁|禁止|不许|不能|不做|不得|不可|不要|拒绝|防止|切忌|(?<![分区识景])别让|"
    r"不(?:再|用|加|要|许|可|让|转|切|换|变(?:成|为)|闪|压|逐|每|全|采|带|叠|做|出现|允许|会)|"
    r"没有|无(?:需|任何|白闪|黑闪|频闪|全屏|强闪|大面积|剧震|三维|写实|3D|CG)|勿", re.I)
_AVOID_LINE = re.compile(r"^(?:【|\[)?(?:负[面向](?:提示词|词|清单)?|禁用(?:词)?|反例)(?:栏)?(?:】|\]|[：:])")
_EACH = re.compile(
    r"(?:每(?:一)?(?:次(?:出拳|命中|交锋|碰撞|撞击|攻击|打击|接触|格挡|击中|挥动|挥拳|击打)|"
    r"(?:记|下)?(?:短|快|直|重|轻|勾|摆)?(?:拳|击|刀|剑|招|锤|脚))|"
    r"逐(?:拳|击|刀)|拳拳|刀刀|招招|所有(?:拳|攻击|命中|撞击|打击|碰撞)|每个(?:接点|撞点|命中点))")
_RUSH = re.compile(r"连打|连击|连斩|快拳|连拳|连续出拳|连续攻防|快速交锋|密集(?:挥|出|拳|打)")
_LOOP = re.compile(r"不断|反复|全(?:段|程)|持续|频繁|连续|高频|每次|轮流|循环|密集|交替|频闪")
_FLASH = re.compile(r"闪[白黑]|[黑白强爆]闪|负片|反色|闪光|频闪|[黑白]帧|[黑白]屏|闪成[黑白]|[黑白]场")
_WIDE = re.compile(r"全[屏幅画]|整[屏幅]|整个画面|满[屏幅]|覆盖画面|铺满|通屏|全景白")
_HEAVY = re.compile(r"剧(?:烈)?(?:震|振)|强(?:震|烈震)|猛震|大幅(?:抖动|震)|定格|停格|顿帧|"
                    r"鱼眼|冲击波|冲击帧|震屏|震动|抖屏|[2-9两三四五六七八九十]帧")
_LIMIT = re.compile(r"仅(?:在|限|有|最后|终)|只(?:在|有|留给|允许|给)|(?:最后|收尾|终结|末|终|决胜|关键)(?:一|第)?(?:拳|击|招|刀)|"
                    r"一次性|仅一次|只闪一次|唯一一次|局部反光|屏幕里|电视里|最后才|收尾(?:时|才|全)|结束后")
_SCOPE_END = re.compile(r"[。；！？;!?\n]")
_NEW_EVENT = re.compile(r"切到|转到|随后|转而|接着转入|唯独|但只|另一个镜头")


def _overloaded(sentence):
    """Look for a repeated attack sharing a clause with global or stacked accents."""
    for match in _EACH.finditer(sentence):
        # Keep '每一拳...，终拳才全屏闪白' and local sparks out.
        span = _LIMIT.split(sentence[match.start():match.end()+42], 1)[0]
        if _FLASH.search(span) and (_WIDE.search(span) or _HEAVY.search(span)):
            return span
        if _WIDE.search(span) and re.search("剧震|剧烈震|重震|定格|停格", span):
            return span
    if (_RUSH.search(sentence) and _WIDE.search(sentence) and _FLASH.search(sentence)
            and not _LIMIT.search(sentence)
            and _LOOP.search(_RUSH.sub("", sentence))):
        return sentence[:44]
    return ""


# Match the actual medium, not an isolated word such as "真人配音" or "3D 打印".
_MEDIA = {
    "二维": re.compile(r"黑白(?:拳击)?漫画|二维(?!码|坐标|图表|数组)|2D(?!码)|赛璐璐|手绘动画|水墨动画|二维漫画", re.I),
    "三维": re.compile(r"(?:三维|3D)\s*(?:国漫|写实|动画|渲染|建模|CG|画风|风格|卡通|质感|场景|影像|实景|电影|[，。；、]|$)|"
                     r"(?<![A-Za-z])CG(?![A-Za-z])|虚幻引擎(?:写实|渲染)", re.I),
    "实拍": re.compile(r"实拍(?!级|感|参考|质感)|真人(?:摄影|影像|纪录片|短剧|电影|拍摄|镜头|剧集)"),
    "定格": re.compile(r"定格动画|黏土定格|粘土定格|逐格木偶"),
}
_GLOBAL = re.compile(r"全片|全程|通篇|始终|统一|主画风|画风锁|风格锁|全局|全段|全景别")
_CHANGE = re.compile(r"切(?:换|入|到|回|成|至)|转(?:向|换|入|为|成|到|回)|改(?:用|成|为)|换(?:成|为)|"
                     r"变(?:成|为|作|回)|渲染[成为]|改画|变身为")
_RENDER = re.compile(r"采用|使用|(?:画风|质感|风格|渲染)[】 ：:]|半写实国漫\s*CG", re.I)
_MIX = re.compile(r"混合媒介|混合画风|混合风格|混合技法|混媒|多种画风|"
                  r"允许(?:换|转|切|混)(?:换)?(?:画风|媒介|风格)|画风切换设计|分段换风格|实拍与动画结合|真人与动画结合")
_INTENT = re.compile(r"有意(?:切换|换风格|转绘)|按(?:要求|约定|指定|原稿|原案|用户要求|原设定)|刻意(?:切|换|转)")
_LOCAL = re.compile(r"(?:电视|手机|电脑|显示屏|屏幕|海报|插画|漫画书|画框|投影|窗户|镜子|倒影|画中画|银幕|屏内|片中片|广告牌)"
                    r"(?:画面|里|中|内|上|内容|显示|播放|映出|的)|仅(?:在|限|有|把|背景|道具|局部)|"
                    r"局部|背景(?:采用|使用|切|变|转|改|是|用)|(?:片头|片尾|梦境|回忆|插叙|插入|图解|示意|演示|过场)(?:段|镜|中|里|画|转|切|改|用|采用)|"
                    r"屏中|屏内|画框内|合成层|叠加|贴纸|保留原|参考素材|建模参考|转绘自|转绘为|转绘成|原片为|实拍底片|特效层")
_BRIGHT = re.compile(r"(?:明亮通透|高调布光|高调照明|高调明亮|始终明亮|保持明亮|通透明亮|恒定曝光|"
                     r"曝光(?:保持|全程)?(?:不变|固定|锁定)|亮度(?:保持|全程)?(?:不变|固定|锁定))")
_DIM = re.compile(r"(?:环境|背景与人物|全片|全场|全画面|画面|整体|全局)(?:光线|曝光|亮度|整体|全部|统一|大幅|全程|强制|一起|持续|同步){0,3}"
                  r"(?:压暗|调暗|变暗|降低曝光|降亮度)|(?:压暗|调暗)(?:整个|全局|所有|全部|整体)?(?:环境|画面|全场)|"
                  r"(?:整个|全局|全部)(?:画面|环境)(?:都|一并|一起)?(?:调暗|压暗)")
_INSTANT = re.compile(r"瞬间|短暂|短促|一瞬|一帧|一拍|随后恢复|立刻恢复|回彩|换色|冲击帧")


def _positive(line):
    """Mask dialogue and negative clauses while preserving sentence boundaries."""
    line = _QUOTE.sub(" ", line)
    if _AVOID_LINE.match(line.strip()):
        return ""
    parts = re.split(r"([，,。；！？;!?])", line)
    for i in range(0, len(parts), 2):
        match = _NEG.search(parts[i])
        if match:
            parts[i] = parts[i][:match.start()] + "。"
    return "".join(parts)


def effect_warnings(rows, shots):
    """Use the declared prologue, or an explicit global/first-line cue for untimed copy."""
    rows = [(n, _positive(line)) for n, line in rows]
    first = shots[0]["line"] if shots else None
    head = [(n, line) for n, line in rows if first is None or n <= first]
    locks = {}
    bright = None
    for n, line in head:
        for sentence in re.split(r"[。；！？;!?，,]", line):
            if _LOCAL.search(sentence) or _MIX.search(sentence) or _CHANGE.search(sentence):
                continue
            if _BRIGHT.search(sentence) and not _INSTANT.search(sentence):
                bright = bright or n
            if locks and n > min(locks.values()):
                continue
            for name, pattern in _MEDIA.items():
                if pattern.search(sentence):
                    locks.setdefault(name, n)
    base = next(iter(locks)) if len(locks) == 1 else None
    if any(_MIX.search(line) for _, line in head):
        base = None
    warnings = []
    for n, line in rows:
        seen = set()
        for sentence in _SCOPE_END.split(line):
            if not sentence.strip():
                continue
            risk = next(filter(None, map(_overloaded, _NEW_EVENT.split(sentence))), "")
            if risk and "flash" not in seen:
                warnings.append(f"第{n}行连续特效过载「{risk[:36]}」。核查反复强闪或停顿是否盖住受力与换手，"
                                "可让旧尾先退、重音只突出局势变化。指定节拍效果另验可读性")
                seen.add("flash")
            if _MIX.search(sentence) or (_INTENT.search(sentence) and _CHANGE.search(sentence)):
                continue
            for part in re.split("[，,]", sentence):
                if not part.strip() or _LOCAL.search(part):
                    continue
                if (bright and n >= bright and "light" not in seen and _DIM.search(part)
                        and not _INSTANT.search(sentence)):
                    warnings.append(f"第{n}行明暗冲突「{_DIM.search(part)[0]}」与第{bright}行原定亮度并存。"
                                    "确认是否授权整体变暗，局部受光可保留环境亮度")
                    seen.add("light")
                if not base or n < locks[base] or "style" in seen:
                    continue
                targets = [k for k, pattern in _MEDIA.items() if k != base and pattern.search(part)]
                if (len(targets) == 1 and (_CHANGE.search(part) or _GLOBAL.search(part)
                                           or _RENDER.search(part))):
                    warnings.append(f"第{n}行画风冲突「{part[:40]}」。第{locks[base]}行的{base}与此处的{targets[0]}并存。"
                                    "核实换媒介是否约定、影响范围和退出点，避免套用异类渲染模板")
                    seen.add("style")
    return warnings


# Optional check for a user-selected flat illustration target. Perspective
# and overlap alone are compatible with hand drawing.
_VOLUME_CUE = re.compile(
    r"(?:三维|3D)\s*(?:空间|体积|角色|人物|材质|光影)|三渲二|PBR(?:材质|渲染)|"
    r"体积光|次表面散射|镜面高光|球面反射|(?:皮肤|面颊|脸部|脸颊).{0,8}(?:柔滑渐变|连续渐变|渐变塑形)", re.I)


def flat_art_warnings(rows):
    for line_no, raw in rows:
        for part in re.split(r"[。！？；，,]", _positive(raw)):
            if _LOCAL.search(part) or re.search(r"去掉|删去|消除|避开|远离|杜绝|不含", part):
                continue
            cue = _VOLUME_CUE.search(part) or _MEDIA["三维"].search(part)
            if cue:
                yield (f"第{line_no}行「{cue[0]}」与纯二维平涂目标可能冲突。"
                       "用重叠、远近大小和布景错移表达纵深，用轮廓与色块塑造人脸。")
                break
