"""Optional literal evidence checks for a designated view. No visual inference."""
from __future__ import annotations

import re
from fractions import Fraction
from math import isfinite

_QUOTED = re.compile(r"「[^」\n]*」|“[^”\n]*”")
# Distinguish editing instructions from subject motion, negation and sound editing.
_SOUND = r"(?:声轨|声音|音轨|音效|音乐|环境声|风声|雨声|铃声|脚步声|配乐|对白|旁白|BGM)"
_CUT = r"(?:硬切|跳切|快切|切镜|切换镜头|(?:画面|镜头|机位)?切(?:到|向|回|至)|(?:镜头|画面)切入|(?:镜头|画面)(?:转到|切换|换到)|CUT\s+TO\b)"
_NOT_CUT = re.compile(
    _SOUND + r"(?:先|突然|立刻|直接|单独|瞬间|立即|才|再|猛然)*" + _CUT +
    r"|" + _CUT + r"(?:到|至|为)?(?:焦点|焦平面|对焦|景深|" + _SOUND + r")"
    r"|(?:一|不)切(?:到位|正常|准备就绪)|(?:刀尖|刀刃|菜刀|持刀|侧身|斜向|转身|横向|斜|横)切(?:到|向|回|至)", re.I)
_BOUNDARY = re.compile(_CUT + r"|(?:转到|换到)(?=空无一人|另一个场景|空镜)|"
                       r"切(?=全景|特写|大远景|中景|近景|远景|俯拍|仰拍)", re.I)
_SKIP = re.compile(r"(?:不要|不许|避免|禁止|拒绝|不可|不能|切忌|没有|未曾|并未|别让|不得|不切|未见|并非|"
                   r"不让|无需|不再|未能|尚未|未(?=见|出|切|显|露)|不(?=硬切|跳切|快切|出现|露出|显示|换镜|转场|切镜))"
                   r"[^，。；！？,;\n]*")
_BLANK = re.compile(r"(?:整段|全程|整个画面|全画面|满屏|全屏|完全|彻底)(?:(?!不|无|未)[^。！？；，,\n]){0,18}"
                    r"(?:遮住|遮挡|盖住|遮没|遮满|挡死|遮蔽|白屏|黑屏)|"
                    r"(?<!不)(?<!未)(?<!无)(?:遮住|挡住|盖住|遮没|吞没)(?:了)?(?:整个画面|全部动作|整幅画面|双方|两人|交手处)")
_EMPTY = re.compile(r"^(?:到|至|为|了)?(?:一片|一段|一处|一条)?(?:空无一人|无人空镜|空镜|空场|全黑画面|纯白画面)")
_NEG = re.compile(r"(?:不要|禁止|不可|没有|不准|避免|别|不|未|并未|并非|从未|不能|不再|不得|不允许)(?:出现|让|将|把)?$")


def projection(rows):
    """Mask common non-picture clauses, keeping the source line numbers."""
    out = []
    for line, body in rows:
        text = _QUOTED.sub(' ', body)
        text = _NOT_CUT.sub(' ', text)
        text = _SKIP.sub(' ', text)
        out.append((line, text))
    return out


_REVEAL_CUT = re.compile(_BOUNDARY.pattern + r"|切(?:正|大|斜)?(?:俯|仰|侧|顶|过肩|全|中|近|远|特写)", re.I)
_REVEAL = re.compile(
    r"图穷匕[见現现]|(?:卷底|卷中|夹层|暗格|匣底|盒底|箱底|袖中|袖口内|布下|帘后)"
    r"[^，。；！？,;\n]{0,12}?(?:露出|显露|现出|显现|露了出来|露出来)")
_COVER = re.compile(r"(?<!没)(?<!未)(?<!不)(?:遮住|盖住|遮严|裹住|覆盖|挡住|包住|藏在|藏于|紧闭|合拢|严丝合缝)")
_EXPOSED = re.compile(r"(?<!不)(?<!未)(?:看清|清晰可见|一览无余|摆在明面|露在外面|已经露出|已露出|露出全貌)")
_UNCOVER = re.compile(r"滚开|滚动|滚过|展开|摊开|抖开|揭开|揭起|掀开|掀起|移开|拉开|打开|滑开|抽开|拨开|退开|翻开|推开|移走|扯下")


def reveal_warnings(rows):
    """Conservative cue for concealed objects. A cue chain never verifies actual visibility."""
    history = ''
    for line, body in projection(rows):
        body = re.sub(r'"[^"\n]*"|『[^』\n]*』', ' ', body)
        for hit in _REVEAL.finditer(body):
            # Require evidence after the last cut. Ignore an earlier shot's finished action.
            prefix = history + body[:hit.start()]
            start = max((m.end() for m in _REVEAL_CUT.finditer(prefix)), default=0)
            local = prefix[start:]
            cover = _COVER.search(local)
            move = _UNCOVER.search(local, cover.end()) if cover else None
            if not move or _EXPOSED.search(local, 0, move.start()):
                yield (f"第{line}行「{hit[0]}」揭晓待核。检查上一镜是否已做完动作、"
                       "切入首帧是否提前露底。若需现场揭开，交代遮住什么、谁移开遮挡、"
                       "最先露出哪一部分。若为有意省略或观众先知，按剧本核对人物视线。")
        history = (history + body + '\n')[-140:]


def matches_chain(text, pattern):
    # Earliest possible end leaves the most space for the following evidence.
    start = 0
    for choices in pattern:
        choices = [choices] if isinstance(choices, str) else choices
        ends = []
        for word in choices:
            pos = text.find(word, start)
            while pos >= 0 and _NEG.search(text[max(0,pos-7):pos]):
                pos = text.find(word, pos+1)
            if pos >= 0:
                ends.append(pos+len(word))
        if not ends:
            return False
        start = min(ends)
    return True


# Each named cue begins a separate clause. This prevents accepting 甲's
# action from 木甲, or a name in the object position of another actor's line.
_CLAUSE = re.compile(r"[，。、；！？：｜|,;!?:.\n]")
_EXTRA_QUOTES = re.compile(r'"[^"\n]*"|『[^』\n]*』')


def check_interaction(label, relation, views, required, chain, errors):
    """Check authored literal cues in a shared view, without guessing agency."""
    def valid(s):
        return isinstance(s, str) and bool(s.strip()) and not _CLAUSE.search(s)

    if not isinstance(relation, dict) or not relation or any(
        not valid(name) or not isinstance(actions, list) or not actions
        or not all(valid(a) for a in actions) for name, actions in relation.items()
    ):
        errors.append(f"{label} interaction 须按对象给出非空动作列表，姓名和动作写在同一分句")
        return

    cues = {name: tuple(name + act for act in actions) for name, actions in relation.items()}
    seen = set()
    for body in views:
        clauses = [part.strip() for part in _CLAUSE.split(body) if part.strip()]
        found = set()
        for clause in clauses:
            owners = [name for name, prefixes in cues.items() if clause.startswith(prefixes)]
            # Ambiguous prefixes must not let two subjects share one cue.
            if len(owners) == 1:
                found.add(owners[0])
        seen.update(found)
        if (len(found) == len(relation)
                and all(matches_chain(body, [term]) for term in required)
                and (chain is None or matches_chain(body, chain))):
            return
    absent = [name for name in relation if name not in seen]
    if absent:
        errors.append(f"{label}未找到独立动作依据「{'、'.join(absent)}」，核对分句开头的对象、动作和重名歧义")
    else:
        errors.append(f"{label}各方动作、约定对象或顺序未在同一取景内同时满足，核对此处换镜与交接")


def verify_view(label, event, current, earlier, span, errors):
    chain = event.get('same_view')
    first = event.get('first_show')
    def phrase(t):
        return isinstance(t, str) and bool(t.strip())
    def options(t):
        return isinstance(t, list) and bool(t) and all(phrase(v) for v in t)
    text = '\n'.join(t for _,t in projection(current))
    if 'visible_for' in event:
        seconds = event['visible_for']
        if type(seconds) not in (int, float) or not 0 < seconds < float("inf"):
            errors.append(f"{label} visible_for 请填正数秒数")
        elif not all(isfinite(v) for v in span) or Fraction(str(span[1])) - Fraction(str(span[0])) < Fraction(str(seconds)):
            errors.append(f"{label}单段展示区间不足 {seconds:g} 秒，移焦和转入另计")
        for word in event['require']:
            if not matches_chain(text, [word]):
                errors.append(f"{label}展示依据「{word}」缺失或只在引语、否定中出现")
        errors.extend(continuity_risks(current, label))
    if 'same_view' in event:
        if not isinstance(chain, list) or len(chain)<2 or not all(phrase(x) or options(x) for x in chain):
            errors.append(f"{label} same_view 需要至少两处证据，每项填原句或非空等义短语列表")
            chain = None
        elif not any(matches_chain(view,chain) for view in _BOUNDARY.split(text)):
            why = "明确换镜分开了关键动作" if matches_chain(text,chain) else "未依次找到指定动作或人物"
            errors.append(f"{label}同镜检查未通过，{why}。核对动作归属、原文与视点")
    if 'interaction' in event:
        check_interaction(label, event['interaction'], _BOUNDARY.split(_EXTRA_QUOTES.sub(' ', text)),
                          event['require'], chain, errors)
    if 'first_show' in event:
        if not options(first):
            errors.append(f"{label} first_show 需要非空原句列表")
            return
        prior = projection(earlier)
        for term in first:
            if not matches_chain(text,[term]):
                errors.append(f"{label}首次揭晓缺少「{term}」")
            for line,body in prior:
                if matches_chain(body,[term]):
                    errors.append(f"{label}「{term}」在第{line}行已经出现，核对是否提前揭晓")
                    break


def continuity_risks(rows, label):
    notes = []
    for n,text in projection(rows):
        location = label if f'（第{n}行）' in label else f'{label}第{n}行'
        if any(_EMPTY.match(text[m.end():].lstrip()) for m in _BOUNDARY.finditer(text)):
            notes.append(f"{location}连续区间切到空镜。核实指定内容是否仍可见，另算离画时间")
        for hit in _BLANK.finditer(text):
            if _NEG.search(text[max(0, hit.start()-7):hit.start()]):
                continue
            tail = text[hit.end():].lstrip('了')
            if re.match(r'(?:远处|背景|后景|画角|远景|部分|一角)',tail):
                continue
            notes.append(f"{location}有大范围遮挡「{hit[0]}」。核对必要的接触或展示时长是否被遮掉")
            break
    return notes
