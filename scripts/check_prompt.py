#!/usr/bin/env python3
"""
video-prompt-director 确定性校验脚本。

仅执行确定性检查：
1. 提示词字符和 UTF-8 字节统计与上限核对
2. 时间轴覆盖、空档、重叠、倒退与目标总时长核对
3. 净稿元信息污染与越界声明检查（可选 --clean）
4. Skill 目录内部链接与配置完整性检查（--check-skill）
5. 可选的编号素材越界、原句缺失与显式时间轴检查
6. 可选的分段时长、文本行数和非空白字符分布
7. 按给定单次时长范围，提示逐段独立生成的素材需求
8. 按独立核对表检查引号对白、发声提示与指定段落、镜内区间的原文
9. 可选的局部密度、等速跟随、运镜冲突、重复强闪与画风冲突提示

明确限制：本脚本不评估画面美感、打击感、物理合理性或实际成片效果。
"""

from __future__ import annotations

import argparse
import json
import math
from fractions import Fraction
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

if __package__:
    from .effect_checks import effect_warnings, flat_art_warnings
    from .view_checks import reveal_warnings, verify_view
    from .motion_checks import (fight_warnings, RUSH_DURATION, action_text, beat_groups, camera_warnings, prefix_rows,
                                focus_warnings, repeated_routes, review_shot, staging_warnings)
else:
    from effect_checks import effect_warnings, flat_art_warnings
    from view_checks import reveal_warnings, verify_view
    from motion_checks import (fight_warnings, RUSH_DURATION, action_text, beat_groups, camera_warnings, prefix_rows,
                                focus_warnings, repeated_routes, review_shot, staging_warnings)


@dataclass
class Segment:
    line_no: int
    raw: str
    start: float
    end: float


# 支持常见时间段写法：
# - 0-2.5秒 / 0.0–2.5s / 0.0s-2.5s / [0.0-2.5秒] / 【0.0—2.5秒】
# - 0:00-0:04 / 00:00–00:04.5
TIME_RANGE_PATTERNS = [
    re.compile(
        r"(?:^|[\s【\[（(])"
        r"(\d+(?:\.\d+)?)\s*(?:seconds?|secs?|s|秒)?\s*[-–—~～至到]\s*"
        r"(\d+(?:\.\d+)?)\s*(?:seconds?|secs?|s|秒)"
        r"(?=[\s】\]）)：:，,。\.|｜]|$)", re.I
    ),
    re.compile(
        r"(?:^|[\s【\[（(])"
        r"(\d{1,2}):(\d{2}(?:\.\d+)?)\s*[-–—~～至到]\s*"
        r"(\d{1,2}):(\d{2}(?:\.\d+)?)"
        r"(?=[\s】\]）)：:，,。\.|｜]|$)"
    ),
]

ASSET_REF = re.compile(
    r"[@＠]\s*(图片|图像|图|image|视频|video|音频|audio)\s*(\d+)(?![a-z0-9_])",
    re.I,
)
ASSET_KIND = {"图片": 0, "图像": 0, "图": 0, "image": 0, "视频": 1, "video": 1, "音频": 2, "audio": 2}

POLLUTION_PATTERNS = [
    (r"(?:综合评分|自评分数|导演评分|得分[：:]\s*\d+)", "疑似混入自评/打分内容"),
    (r"(?:^|\n)#+\s*(?:审稿记录|多版本评审|选片结论|问题\s*\d+|修改办法|验证方法|备选方案|操作教程)", "疑似混入审稿或教程章节"),
    (r"(?:原稿证据|可能原因|验证方法)[：:]", "疑似混入复盘模板字段"),
    (r"(?m)^[ \t]*(?:[-*][ \t]+)?(?:\*\*)?(?:选片结论|选片依据|首次偏离|验收条件)"
     r"(?:\*\*)?[ \t]*[：:]", "疑似混入选片或局部修订记录"),
    (r"(?:已绑定原曲|已经绑定原曲|已加载原曲音频)", "越界声明：不得在仅文字描述时声称已绑定原曲"),
    (r"(?:保证爆款|确保爆款|保证高赞|100%\s*生成成功|确保一次成功)", "越界声明：不得承诺爆款或生成成功率"),
]

# 实拍高危风险预警（仅产生 [WARN]，不阻断合法稿件）：
NEGATIVE_CUE_PATTERN = re.compile(
    r"(?:不[要再得能会是许用让动停离变转回移遮跨显换滑倒留加提甩追跟迎接重复压看笑]"
    r"|未[露触再回头举]|无[五官字墨光声笑红针字幕水印配乐对白盖袋表领带说话口型触发遮挡]"
    r"|没有|别让|没[折有]|禁[止用])"
)
NEGATIVE_SECTION_PATTERN = re.compile(
    r"(?m)^[ \t]*(?:#{1,6}\s*)?(?:【(?:负面词|负向词|负向提示词|负面提示词)】|(?:负面词|负向提示词|负面提示词)[：:])"
)
SUBSECOND_TIMECODE_PATTERN = re.compile(r"(?<![0-9.:])\d+\.\d{2}\s*(?:秒|s\b)", re.I)
OFFSCREEN_LIMB_PATTERN = re.compile(
    r"(?:画外.{0,8}[手腕指脚鞋袖]|画外的.{0,6}[手腕指脚鞋袖])"
)
STATIC_DRIFT_PATTERN = re.compile(
    r"(?:纹丝不动|完全静止|全程静止|始终静止|静止不动|整段机位不动)"
)
UI_EMPTY_SCREEN_PATTERN = re.compile(
    r"(?:空屏|空白屏|状态窗|状态屏|素灰空白|后期贴字|供后期合成|仪表盘|终端面板)"
)


# 只在明确的独立声音时间表里排除时码。镜内【音效】和源片编辑区间保持原义。
AUDIO_SECTION = re.compile(
    r"^(?:#{1,6}\s+|【(?=[^】]+】$))(?:[一二三四五六七八九十0-9]+[、.．]\s*)?"
    r"(?:音乐与声音统一设计|(?:配乐|声音|音乐|BGM|旁白|配音|拟音|字幕)时间轴"
    r"|(?:配音与逐句台本|原创配乐|拟音与落字|配音|旁白|配乐|拟音|字幕)\s*[·｜|]\s*后配)】?$", re.I
)
SHOT_PREFIX = re.compile(r"^(?:#{1,6}\s+)?【?\s*(?:镜头|分镜)\s*\d+\s*[｜|]\s*")


def picture_lines(text: str):
    audio = False
    for idx, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if AUDIO_SECTION.match(stripped):
            audio = True
        elif (SHOT_PREFIX.match(stripped) or
              re.match(r"^(?:#{1,6}\s+|【)(?:[一二三四五六七八九十0-9]+[、.．]\s*)?(?:画面|镜头|分镜|\d+秒.*分镜)", stripped)):
            audio = False
        if stripped and not audio:
            yield idx, SHOT_PREFIX.sub("", stripped, count=1)


def parse_segments(text: str) -> List[Segment]:
    segments: List[Segment] = []
    for idx, stripped in picture_lines(text):
        # 优先匹配行首或镜头标记处的时间段，避免正文内部动作跨度误算为分镜时间段
        m_sec = TIME_RANGE_PATTERNS[0].search(stripped)
        if m_sec and m_sec.start() <= 18:
            start = float(m_sec.group(1))
            end = float(m_sec.group(2))
            segments.append(Segment(idx, m_sec.group(0).strip(), start, end))
            continue

        m_mmss = TIME_RANGE_PATTERNS[1].search(stripped)
        if m_mmss and m_mmss.start() <= 18:
            start = int(m_mmss.group(1)) * 60 + float(m_mmss.group(2))
            end = int(m_mmss.group(3)) * 60 + float(m_mmss.group(4))
            segments.append(Segment(idx, m_mmss.group(0).strip(), start, end))
    return segments


# 源片时码可嵌入编辑句，也可在同一行列出多段。无单位的数值区间不视为秒数。
SOURCE_RANGE = re.compile(
    r"(?<![0-9.:+\-−])(?:(?P<m1>\d{1,2}):(?P<s1>\d{2}(?:\.\d+)?)"
    r"\s*[-–—~～至到]\s*(?P<m2>\d{1,2}):(?P<s2>\d{2}(?:\.\d+)?)"
    r"(?![\d.])|(?P<a>\d+(?:\.\d+)?)\s*(?:seconds?|secs?|s|秒)?"
    r"\s*[-–—~～至到]\s*(?P<b>\d+(?:\.\d+)?)\s*(?:seconds?|secs?|s|秒))", re.I
)


def source_segments(text: str, errors: List[str]) -> List[Segment]:
    segments = []
    for idx, line in enumerate(text.splitlines(), 1):
        for match in SOURCE_RANGE.finditer(line):
            if match["m1"] is not None:
                if max(float(match["s1"]), float(match["s2"])) >= 60:
                    errors.append(f"第 {idx} 行分秒时码无效：{match[0]}")
                start = int(match["m1"]) * 60 + float(match["s1"])
                end = int(match["m2"]) * 60 + float(match["s2"])
            else:
                start, end = float(match["a"]), float(match["b"])
            segments.append(Segment(idx, match[0], start, end))
    return segments


# 独占一行的全局章节标题结束当前分镜。段内的【音效】等小标题仍计入。
GLOBAL_SECTION = re.compile(
    r"^(?:#{1,6}\s+|【(?=[^】]+】$))(?:全片|全局|最终生成|最终质量|负面|附录|片尾说明|声画收束(?=】?$))"
)


def segment_lines(lines, segments, index):
    """Shared boundaries for density, dialogue, and event checks."""
    start = segments[index]["line"] - 1
    stop = segments[index + 1]["line"] - 1 if index + 1 < len(segments) else len(lines)
    for pos in range(start, stop):
        line = lines[pos]
        if GLOBAL_SECTION.match(line.strip()) or AUDIO_SECTION.match(line.strip()):
            break
        yield pos + 1, line


DIALOGUE = re.compile(r'“([^“”\n]*)”')


def check_story(text, segments, path, errors, warnings, protected=None):
    """Check literal cues supplied independently of the draft. Never infer speakers."""
    try:
        spec = json.loads(Path(path).expanduser().read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        errors.append(f"无法读取剧情核对表 {path}：{exc}")
        return
    if not isinstance(spec, dict) or not (set(spec) - {"quotes"}) or set(spec) - {"dialogue", "events", "preamble", "quotes", "continuous"}:
        errors.append("剧情核对表须包含 dialogue、events 或 preamble，不接受未知字段")
        return
    quotes = spec.get("quotes", "“”")
    if quotes not in ("“”", "「」"):
        errors.append("quotes 只支持 “” 或 「」")
        return
    dialogue_re = DIALOGUE if quotes == "“”" else re.compile(r'「([^「」\n]*)」')
    lines = text.splitlines()
    groups = [list(segment_lines(lines, segments, i)) for i in range(len(segments))]
    if not groups:
        groups = [list(enumerate(lines, 1))]

    def literal(value):
        return isinstance(value, str) and bool(value.strip())

    def valid_segment(n):
        return type(n) is int and 1 <= n <= len(segments)

    def terms(value):
        return isinstance(value, list) and bool(value) and all(map(literal, value))

    def valid_counts(value):
        return (isinstance(value, dict) and bool(value)
                and all(literal(k) and type(v) is int and v >= 0 for k, v in value.items()))

    def check_visible(label, pairs, rules):
        # Plain text only. A negation or a title is still a literal mention.
        clean = [(no, dialogue_re.sub(" ", line)) for no, line in pairs]
        body = "\n".join(line for _, line in clean)
        missing = [word for word in rules.get("require", []) if word not in body]
        if missing:
            errors.append(f"{label}未找到指定文字：{'、'.join(missing)}，请核对漏项或改写")
        for word in rules.get("exclude", []):
            if word in body:
                no = clean[body[:body.index(word)].count("\n")][0]
                errors.append(f"{label}第{no}行出现约定排除的原文「{word}」，请核实语境")
        for word, expected_count in rules.get("counts", {}).items():
            actual_count = body.count(word)
            if actual_count != expected_count:
                errors.append(f"{label}指定原文「{word}」应出现{expected_count}次，实际{actual_count}次，请核对重复或漏写")
        # First mentions, not any subsequence. A premature result cannot be
        # hidden by repeating that result later in the shot.
        last_end = 0
        for word in rules.get("order", []):
            pos = body.find(word)
            if pos < 0:
                errors.append(f"{label}顺序项缺失「{word}」")
            elif pos < last_end:
                errors.append(f"{label}首次出现顺序不符或短语重叠「{word}」")
            if pos >= 0:
                last_end = max(last_end, pos + len(word))

    if "preamble" in spec:
        pre = spec["preamble"]
        if (not segments or not isinstance(pre, dict) or not pre
                or set(pre) - {"require", "exclude"} or not all(map(terms, pre.values()))):
            errors.append("preamble 需要显式时间轴与非空的 require 或 exclude 原文列表")
        else:
            check_visible("全局说明", list(enumerate(lines[:segments[0]["line"]-1], 1)), pre)

    # Keep the actual timed rows, never a global mention or a segment title.
    timed = {}
    events = spec.get("events", [])
    if not isinstance(events, list) or ("events" in spec and not events):
        errors.append("events 须为非空数组")
        return

    def valid_window(w):
        return (isinstance(w, list) and len(w) == 2
                and all(type(x) in (int, float) and 0 <= x < math.inf for x in w)
                and w[0] < w[1])

    for i, event in enumerate(events, 1):
        if (not isinstance(event, dict) or not {"segment","name","require"} <= set(event)
                or set(event) - {"segment", "name", "require", "exclude", "order", "window", "counts", "speech", "first_show", "same_view", "visible_for", "interaction"}
                or ("counts" in event and not valid_counts(event["counts"]))
                or not valid_segment(event["segment"]) or not literal(event["name"])
                or not all(terms(event[k]) for k in ("require", "exclude", "order") if k in event)
                or ("speech" in event and event["speech"] != [] and not terms(event["speech"]))
                or ("order" in event and (len(event["order"]) < 2
                    or len(set(event["order"])) != len(event["order"])))):
            errors.append(f"第{i}个事件需提供有效段号 segment、名称 name 和非空原文列表 require。可选 exclude、window、speech、first_show、same_view、visible_for、interaction、counts（原文到非负整数的映射），order 至少两项且不重复")
            continue
        n = event["segment"]
        pairs = groups[n-1]
        label = f"第{n}段「{event['name']}」"
        if "window" in event:
            interval = event["window"]
            if not valid_window(interval):
                errors.append(f"{label}的 window 须为递增的两个非负绝对秒数")
                continue
            groups_in_shot, issues = beat_groups(pairs, segments[n-1])
            scope = [rows for start, end, rows in groups_in_shot if [start, end] == interval]
            if not scope:
                errors.extend(issues)
                errors.append(f"{label}没有明确对应的镜内区间 {interval}，请核对行首或句首标记")
                continue
            pairs = scope[0]
            label += f" {interval[0]:g}–{interval[1]:g}秒"
            timed.setdefault(event["name"], []).append((event, pairs))
        if {"same_view", "first_show", "visible_for", "interaction"}.intersection(event):
            earlier = [row for group in groups[:n-1] for row in group]
            if "window" in event:
                # The prefix before the first beat and earlier beats may share a line.
                earlier.extend(prefix_rows(groups[n-1], segments[n-1], interval[0]))
            shot = segments[n-1]
            span = event.get("window", (shot["start"], shot["end"]))
            verify_view(label, event, pairs, earlier, span, errors)
        check_visible(label, pairs, event)
        if "speech" in event:
            spoken = [s for _, line in pairs for s in dialogue_re.findall(line)]
            if spoken != event["speech"]:
                errors.append(f"{label}本段发声原文或顺序不符，实见{spoken}，核对起音所随的动作")

    # Compare the union of *named* positive action phases to an independent
    # requirement. Scene length, other events and a repeated heading do not count.
    if "continuous" in spec:
        goals = spec["continuous"]
        if not isinstance(goals, list) or not goals:
            errors.append("continuous 须为非空数组")
            return
        for i, goal in enumerate(goals, 1):
            if (not isinstance(goal, dict)
                    or set(goal) - {"name", "window", "min_seconds", "events", "exclude"}
                    or not literal(goal.get("name")) or not valid_window(goal.get("window"))
                    or type(goal.get("min_seconds")) not in (int, float)
                    or not 0 < goal["min_seconds"] < math.inf
                    or not terms(goal.get("events")) or len(set(goal["events"])) != len(goal["events"])
                    or ("exclude" in goal and not terms(goal["exclude"]))):
                errors.append(f"第{i}个 continuous 需要 name、window、正数 min_seconds 和不重复的 events 名称列表，可选 exclude")
                continue
            label = f"连续段「{goal['name']}」"
            start, stop = goal["window"]
            if Fraction(str(stop))-Fraction(str(start)) < Fraction(str(goal["min_seconds"])):
                errors.append(f"{label}整窗 {start:g}–{stop:g}秒短于要求的{goal['min_seconds']:g}秒")
            cursor = start
            previous_segment = 0
            for ref in goal["events"]:
                if len(timed.get(ref, [])) != 1:
                    errors.append(f"{label}找不到唯一的镜内事件「{ref}」，核对名称和 window")
                    continue
                event, pairs = timed[ref][0]
                a, b = event["window"]
                if a != cursor or b > stop or event["segment"] < previous_segment:
                    errors.append(f"{label}「{ref}」{a:g}–{b:g}秒与要求不连续、乱序或超窗，预期从{cursor:g}秒衔接")
                cursor, previous_segment = b, event["segment"]
                if protected is not None:
                    protected.add((previous_segment,a,b))
                order = event.get("order", [])
                if not order:
                    errors.append(f"{label}「{ref}」需用 order 核对动作与可见结果")
                body = action_text(pairs)
                if any(word not in body for word in order + event["require"]):
                    errors.append(f"{label}「{ref}」动作依据缺失或仅见于引语、否定句，请核对正向动作")
                for term in goal.get("exclude", []):
                    if term in body:
                        errors.append(f"{label}「{ref}」{a:g}–{b:g}秒提前出现独立动作「{term}」")
            if cursor != stop:
                errors.append(f"{label}结束于{cursor:g}秒，要求连续覆盖至{stop:g}秒")

    if "dialogue" not in spec:
        return
    expected = spec["dialogue"]
    if not isinstance(expected, list):
        errors.append("dialogue 须为按发声顺序排列的数组")
        return
    for i, item in enumerate(expected, 1):
        if (not isinstance(item, dict) or set(item) - {"text", "cue", "segment"}
                or not literal(item.get("text")) or ("cue" in item and not literal(item["cue"]))
                or ("segment" in item and not valid_segment(item["segment"]))):
            errors.append(f"台本第{i}句请检查 text、可选的 cue 和有效段号 segment")
            return
    actual = []
    for n, group in enumerate(groups, 1):
        for line_no, line in group:
            if any(q in dialogue_re.sub("", line) for q in quotes):
                errors.append(f"第{line_no}行对白引号未配对或跨行，请人工核对")
            for match in dialogue_re.finditer(line):
                prefix = line[:match.start()].rstrip().rstrip("：:").rstrip()
                actual.append((match[1], prefix, n, line_no))
    if len(actual) != len(expected):
        errors.append(f"对白条数不符，台本{len(expected)}句，稿中{len(actual)}句")
    # Align by text first so one extra line does not invalidate every subsequent cue.
    from difflib import SequenceMatcher
    matcher = SequenceMatcher(None, [x["text"] for x in expected],
                              [x[0] for x in actual], autojunk=False)
    for tag, a, b, c, d in matcher.get_opcodes():
        if tag != "equal":
            for i in range(a, b):
                errors.append(f"台本第{i+1}句缺失、改写或移位：“{expected[i]['text']}”")
            for spoken, _, _, line_no in actual[c:d]:
                errors.append(f"第{line_no}行额外、重复或移位的对白：“{spoken}”")
            continue
        for i, (spoken, prefix, n, line_no) in enumerate(actual[c:d], a):
            item = expected[i]
            label = f"第{line_no}行台本第{i+1}句“{spoken}”"
            if "segment" in item and n != item["segment"]:
                errors.append(f"{label}落在第{n}段，预期第{item['segment']}段")
            if "cue" not in item:
                warnings.append(f"{label}未指定 cue，说话人需人工核对")
            elif not prefix.endswith(item["cue"]):
                errors.append(f"{label}说话提示与约定「{item['cue']}」不符，请核对归属或改写")



def add_segment_stats(text: str, timeline: dict) -> None:
    """统计时码之后的文字，保留标题和声画描述。行数不推算动作数。"""
    lines = text.splitlines()
    segments = timeline["segments"]
    for i, seg in enumerate(segments):
        start = seg["line"] - 1
        first = lines[start].partition(seg["raw"])[2].lstrip(" \t】]）：:)|｜")
        if SHOT_PREFIX.match(lines[start].strip()) and first.endswith("】"):
            first = first[:-1]
        body = [first]
        for number, line in segment_lines(lines, segments, i):
            if number != start + 1 and not re.fullmatch(r"={3,}", line.strip()):
                body.append(line)
        sec = round(seg["end"] - seg["start"], 6)
        chars = len(re.sub(r"\s+", "", "".join(body)))
        seg["stats"] = {
            "seconds": sec,
            "text_lines": sum(bool(line.strip()) for line in body),
            "non_whitespace_chars": chars,
            "chars_per_second": round(chars / sec, 1) if sec > 0 else None,
        }


def check_clip_range(segments: List[Segment], bounds: Tuple[float, float], warnings: List[str]) -> dict:
    """每行假设单独生成一次。短镜仍是有效的剪辑点，不替用户拆段。"""
    low, high = bounds
    durations = [round(seg.end - seg.start, 9) for seg in segments]
    short = [seg.line_no for seg, sec in zip(segments, durations) if sec < low]
    long = [seg.line_no for seg, sec in zip(segments, durations) if sec > high]
    for rows, why in [(short, "短于单次下限，可合拍或取段"), (long, "超过单次上限，须另核方案")]:
        if rows:
            warnings.append(f"若各段单独生成，{len(rows)} 段{why}（行号 {', '.join(map(str, rows))}）。")
    return {
        "min_seconds": low, "max_seconds": high,
        "short_lines": short, "long_lines": long,
        "min_footage_seconds": None if long else round(math.fsum(max(low, t) for t in durations), 9),
    }


def check_prompt_file(
    file_path: Path,
    expected_duration: Optional[float],
    max_chars: Optional[int],
    clean_mode: bool,
    tolerance: float = 0.02,
    *,
    assets: Optional[Tuple[int, int, int]] = None,
    verbatim: Tuple[str, ...] = (),
    require_timeline: bool = False,
    source_ranges: bool = False,
    segment_stats: bool = False,
    clip_range: Optional[Tuple[float, float]] = None,
    check_risks: bool = False,
    motion: bool = False,
    flat_2d: bool = False,
    story_check: Optional[Path] = None,
    max_bytes: Optional[int] = None,
) -> Tuple[bool, dict]:
    raw = file_path.read_bytes()
    text = raw.decode("utf-8").replace("\r\n","\n").replace("\r","\n")
    total_chars = len(text)
    non_ws_chars = len(re.sub(r"\s+", "", text))

    errors: List[str] = []
    warnings: List[str] = []

    if not non_ws_chars:
        errors.append("提示词文件为空")

    if assets is not None:
        if len(assets) != 3 or min(assets) < 0:
            errors.append("图片、视频、音频数量须为三个非负整数")
        else:
            for n, line in enumerate(text.splitlines(), 1):
                for ref in ASSET_REF.finditer(line):
                    limit = assets[ASSET_KIND[ref[1].lower()]]
                    if not 1 <= int(ref[2]) <= limit:
                        errors.append(f"第 {n} 行素材编号越界：{ref[0]}，此类素材共 {limit} 个")
    for phrase in dict.fromkeys(verbatim):
        if not phrase.strip() or text.count(phrase) < verbatim.count(phrase):
            errors.append(f"指定原文缺失或次数不足：{phrase}")

    if max_bytes is not None and len(raw) > max_bytes:
        errors.append(f"提示词 UTF-8 字节数超出上限：{len(raw)} > {max_bytes}")

    if max_chars is not None and total_chars > max_chars:
        errors.append(f"字符数超出上限：{total_chars} > {max_chars}")

    if expected_duration is not None and (not math.isfinite(expected_duration) or expected_duration <= 0):
        errors.append("时长必须是有限正数")
    segments = source_segments(text, errors) if source_ranges else parse_segments(text)
    timeline_info: dict = {
        "mode": "source_ranges" if source_ranges else "full",
        "segment_count": len(segments),
        "segments": [
            {"line": s.line_no, "raw": s.raw, "start": s.start, "end": s.end}
            for s in segments
        ],
    }

    protected = set()
    if story_check is not None:
        if source_ranges:
            errors.append("剧情核对表不适用于源片编辑区间")
        else:
            check_story(text, timeline_info["segments"], story_check, errors, warnings, protected)

    if clip_range is not None:
        if source_ranges:
            errors.append("单次生成范围仅适用于完整时间轴")
        elif (len(clip_range) != 2 or not all(math.isfinite(v) for v in clip_range)
              or not 0 < clip_range[0] <= clip_range[1]):
            errors.append("单次生成范围须为两个有限正数，下限不能大于上限")
        else:
            require_timeline = True

    if segment_stats:
        if source_ranges:
            errors.append("分段统计仅适用于完整时间轴")
        else:
            require_timeline = True
            add_segment_stats(text, timeline_info)

    if require_timeline and not source_ranges:
        for n, line in picture_lines(text):
            if sum(len(p.findall(line)) for p in TIME_RANGE_PATTERNS) > 1:
                errors.append(f"第 {n} 行含多个时间段，请每段独占一行")
    if segments:
        first_start = segments[0].start
        last_end = segments[-1].end
        timeline_info["first_start"] = first_start
        timeline_info["last_end"] = last_end

        if not source_ranges and first_start > tolerance:
            errors.append(f"时间轴未从 0 秒开始：首段起点为 {first_start}s（第 {segments[0].line_no} 行）")

        for seg in segments:
            if source_ranges and expected_duration is not None and seg.end > expected_duration:
                errors.append(f"第 {seg.line_no} 行超出源片时长：{seg.end}s > {expected_duration}s")
            if seg.end <= seg.start:
                errors.append(
                    f"第 {seg.line_no} 行时间段无效（终点 <= 起点）：{seg.raw}"
                )

        for prev, curr in zip(segments, segments[1:]):
            gap = curr.start - prev.end
            if source_ranges and curr.start < prev.end:
                errors.append(f"第 {curr.line_no} 行源片区间重叠或倒序：{curr.raw}")
            elif gap < -tolerance:
                errors.append(
                    f"时间轴重叠：第 {prev.line_no} 行({prev.start}-{prev.end}s) 与第 {curr.line_no} 行({curr.start}-{curr.end}s) 重叠 {-gap:.2f}s"
                )
            elif not source_ranges and gap > tolerance:
                errors.append(
                    f"时间轴存在空档：第 {prev.line_no} 行({prev.end}s) 到第 {curr.line_no} 行({curr.start}s) 缺失 {gap:.2f}s"
                )

        if expected_duration is not None and not source_ranges:
            if abs(last_end - expected_duration) > tolerance:
                errors.append(
                    f"时间轴终点与目标时长不一致：末段终点 {last_end}s != 目标 {expected_duration}s"
                )
    else:
        if source_ranges:
            errors.append("未检测到源片区间，请写为 3–5秒 或 00:03–00:05")
        elif require_timeline:
            errors.append("要求显式时间轴，未检测到分段。请用 0–2秒：动作，每段独占一行")
        elif expected_duration is not None:
            warnings.append("未在文本行首解析到时间轴分段；若本稿刻意不使用时间轴，请人工核对总时长节奏。")

    if clip_range is not None and not errors:
        timeline_info["clip_range"] = check_clip_range(segments, clip_range, warnings)

    if clean_mode:
        for pattern, reason in POLLUTION_PATTERNS:
            for m in re.finditer(pattern, text):
                snippet = m.group(0).replace("\n", " ").strip()
                errors.append(f"净稿污染检查未通过（{reason}）：命中 `{snippet}`")

    risk_warnings: List[str] = []
    reveal_notes = []
    if clean_mode or check_risks:
        pic_text = "\n".join(line for _, line in picture_lines(text))
        if NEGATIVE_SECTION_PATTERN.search(text):
            risk_warnings.append(
                "检测到独立【负面词/负向提示词】段落：无独立负向栏的视频入口（如可灵单框提交）易将负面词反向激活为穿帮元素，建议改写为正向可见约束或单独填入平台负向栏。"
            )
        neg_hits = NEGATIVE_CUE_PATTERN.findall(pic_text)
        if len(neg_hits) >= 3:
            sample = "、".join(dict.fromkeys(neg_hits[:6]))
            risk_warnings.append(
                f"高频否定词堆叠（共 {len(neg_hits)} 处，如 {sample}）：无负向栏模型易反向激活，建议改写为正向可见状态。"
            )
        # 剔除合法的起止时间段后再检出正文内两位小数秒伪精确卡点
        pic_no_ranges = SOURCE_RANGE.sub("", pic_text)
        subsec_hits = SUBSECOND_TIMECODE_PATTERN.findall(pic_no_ranges)
        if subsec_hits:
            sample = "、".join(dict.fromkeys(subsec_hits[:5]))
            risk_warnings.append(
                f"正文含两位小数秒卡点（{sample}）：视频模型无秒表级执行能力，建议改为自然因果节拍或交后期对齐。"
            )
        off_hits = OFFSCREEN_LIMB_PATTERN.findall(pic_text)
        if off_hits:
            sample = "、".join(dict.fromkeys(off_hits[:4]))
            risk_warnings.append(
                f"命中画外肢体动作描述（{sample}）：中近景易诱发模型将画外手臂强行抬入画面穿帮，请核对首帧景别。"
            )
        if (expected_duration is not None and math.isfinite(expected_duration)
                and expected_duration > 0 and not segments and not source_ranges):
            density = non_ws_chars / expected_duration
            if density > 110.0:
                risk_warnings.append(
                    f"单镜信息密度过高（{non_ws_chars} 字 / {expected_duration:g} 秒 ≈ {density:.1f} 字/秒 > 110）：短镜过载易导致动作吞并，建议精简或拆分。"
                )
        elif segments and not source_ranges:
            if not segment_stats:
                add_segment_stats(text, timeline_info)
            dense_segs = [
                f"第{seg['line']}行≈{seg['stats']['chars_per_second']:.1f}字/秒"
                for seg in timeline_info["segments"]
                if seg.get("stats", {}).get("chars_per_second") is not None
                and seg["stats"]["chars_per_second"] > 110.0
            ]
            if not segment_stats:
                for seg in timeline_info["segments"]:
                    seg.pop("stats", None)
            if dense_segs:
                sample = "、".join(dense_segs[:5])
                risk_warnings.append(
                    f"部分分段信息密度偏高（> 110 字/秒，如 {sample}）：单段过密易导致模型自动跳拍省略过渡细节，建议精简或放宽时长。"
                )
        # A locked camera does not mean the performance in front of it is still.
        static_subject = re.sub(r"(?:机位|镜头|相机|摄影机)(?:保持|始终)?(?:纹丝不动|完全静止|全程静止|始终静止|静止不动)|整段机位不动", "", pic_text)
        static_hits = STATIC_DRIFT_PATTERN.findall(static_subject)
        if static_hits and (
            (expected_duration is not None and math.isfinite(expected_duration) and expected_duration >= 3.0)
            or UI_EMPTY_SCREEN_PATTERN.search(pic_text)
        ):
            sample = "、".join(dict.fromkeys(static_hits[:4]))
            risk_warnings.append(
                f"疑似纯静止长镜（命中 {sample}）：区分静止主体与整幅静帧。保留约定的静止或留白，回片查是否有意外漂移，不自行添加动作。"
            )
        warnings.extend(risk_warnings)

    if flat_2d and not motion:
        errors.append("纯二维检查需配合 --motion")
    if motion and source_ranges:
        errors.append("变速与运镜检查仅用于提示词正文")
    if (motion or clean_mode or check_risks) and not source_ranges:
        lines = text.splitlines()
        shots = timeline_info["segments"]
        notices = effect_warnings(picture_lines(text), shots)
        if flat_2d:
            notices.extend(flat_art_warnings(picture_lines(text)))
        reveal_notes = list(reveal_warnings(picture_lines(text)))
        notices.extend(reveal_notes)
        if motion:
            if not protected:
                duration_cue = RUSH_DURATION.search(action_text(picture_lines(text)))
                if duration_cue:
                    notices.append(f"「{duration_cue[0]}」未按独立连续时段核对。确认是否为硬要求，"
                                   "有明确时码时用 --story-check 的 continuous 验证各轮衔接，否则在稿外核算")
            top = shots[0]["line"] if shots else len(lines)+1
            pre = [(n,l) for n,l in picture_lines(text) if n < top]
            notices.extend(camera_warnings(pre, "全局说明" if shots else "正文",
                                           None if shots else expected_duration))
            if not shots:
                notices.extend(focus_warnings(pre, "正文"))
                notices.extend(staging_warnings(pre, "正文", expected_duration))
        groups = [list(segment_lines(lines, shots, i)) for i in range(len(shots))]
        if motion:
            notices.extend(repeated_routes(groups))
            notices.extend(fight_warnings(groups, shots))
        for i, (shot, pairs) in enumerate(zip(shots, groups)):
            beats, notes = review_shot(pairs, shot, i+1, motion, protected)
            if beats:
                shot["beats"] = beats
            notices.extend(notes)
        warnings.extend(notices)
        risk_warnings.extend(notices)

    passed = len(errors) == 0
    result = {
        "file": str(file_path),
        "passed": passed,
        "char_count": total_chars,
        "utf8_bytes": len(raw),
        "max_bytes": max_bytes,
        "non_whitespace_char_count": non_ws_chars,
        "max_chars": max_chars,
        "expected_duration": expected_duration,
        "clean_mode": clean_mode,
        "timeline": timeline_info,
        "errors": errors,
        "warnings": warnings,
        "risk_warnings": risk_warnings,
        "review_required": bool(reveal_notes or (motion and risk_warnings)),
        "note": "本脚本仅执行文本与时间轴检查，不评估画面美感、打击感、物理合理性或实际成片效果。",
    }
    return passed, result


def check_skill_dir(skill_dir: Path) -> Tuple[bool, dict]:
    errors: List[str] = []
    warnings: List[str] = []
    checked_links: List[dict] = []

    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        return False, {"passed": False, "errors": [f"缺少 SKILL.md：{skill_md}"]}

    content = skill_md.read_text(encoding="utf-8")
    fm_match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
    skill_name = ""
    if not fm_match:
        errors.append("SKILL.md 缺少合法 YAML frontmatter")
    else:
        fm_text = fm_match.group(1)
        name_m = re.search(r"^name:\s*([a-z0-9-]+)\s*$", fm_text, re.MULTILINE)
        desc_m = re.search(r"^description:\s*(.+)$", fm_text, re.MULTILINE)
        if not name_m:
            errors.append("SKILL.md frontmatter 缺少合法的 name 字段")
        else:
            skill_name = name_m.group(1).strip()
            if skill_name != skill_dir.name:
                warnings.append(f"frontmatter name ({skill_name}) 与目录名 ({skill_dir.name}) 不一致")
        if not desc_m:
            errors.append("SKILL.md frontmatter 缺少 description 字段")

    # 检查 SKILL.md 和 references/*.md 中的相对链接
    md_files = [skill_md]
    refs_dir = skill_dir / "references"
    if refs_dir.exists():
        md_files.extend(sorted(refs_dir.glob("*.md")))

    link_re = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
    for md_file in md_files:
        md_text = md_file.read_text(encoding="utf-8")
        for m in link_re.finditer(md_text):
            target = m.group(1).strip()
            if target.startswith(("http://", "https://", "file://", "#")):
                continue
            target_path = target.split("#", 1)[0]
            resolved = (md_file.parent / target_path).resolve()
            exists = resolved.exists()
            checked_links.append(
                {"source": str(md_file.relative_to(skill_dir)), "target": target, "exists": exists}
            )
            if not exists:
                errors.append(f"死链：{md_file.relative_to(skill_dir)} -> {target}")

    # 检查 agents/openai.yaml
    openai_yaml = skill_dir / "agents" / "openai.yaml"
    if openai_yaml.exists():
        oy_text = openai_yaml.read_text(encoding="utf-8")
        if skill_name and f"${skill_name}" not in oy_text:
            warnings.append(f"agents/openai.yaml 的 default_prompt 中未发现 `${skill_name}`")
    else:
        warnings.append("未找到 agents/openai.yaml")

    passed = len(errors) == 0
    return passed, {
        "skill_dir": str(skill_dir),
        "skill_name": skill_name,
        "passed": passed,
        "checked_links_count": len(checked_links),
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="video-prompt-director 确定性校验工具（时间轴/字符数/净稿污染/Skill引用）"
    )
    parser.add_argument("target", help="提示词文件路径，或在配合 --check-skill 时为 Skill 目录路径")
    parser.add_argument("--duration", type=float, default=None, help="完整时间轴目标时长或源片时长（秒）")
    parser.add_argument("--max-bytes", type=int, help="净稿文件的 UTF-8 字节上限，含空格与原始换行")
    parser.add_argument("--max-chars", type=int, default=None, help="提示词最大字符上限")
    parser.add_argument("--clean", action="store_true", help="启用净稿元信息污染、越界声明与实拍高危风险检查")
    parser.add_argument("--check-risks", action="store_true", help="检查否定词、时码、画外动作、密度、纯静止、反复强闪及画风明暗冲突")
    parser.add_argument("--motion", action="store_true",
                        help="需要变速时，提示等速、跟拍锁构图、首拳断档、受力、光路与短时多焦点等文字风险")
    parser.add_argument("--flat-2d", action="store_true",
                        help="配合 --motion，仅在要求纯二维平涂时排查正向体积渲染指令")
    parser.add_argument("--fail-on-review", action="store_true",
                        help="配合 --motion，文字合规但仍需人工复核时退出码 3")
    timeline = parser.add_mutually_exclusive_group()
    timeline.add_argument("--source-ranges", action="store_true", help="只检查源片编辑区间，允许未编辑区间")
    timeline.add_argument("--require-timeline", action="store_true", help="要求可解析时间轴，每段独占一行")
    parser.add_argument("--segment-stats", action="store_true",
                        help="要求完整时间轴，列出各段时长、非空描述行与非空白字符数")
    parser.add_argument("--clip-range", type=float, nargs=2, metavar=("MIN", "MAX"),
                        help="逐段单独生成时的秒数上下限，只提示，不改变剪辑时码")
    parser.add_argument("--assets", type=int, nargs=3, metavar=("IMAGES", "VIDEOS", "AUDIO"),
                        help="检查分类型编号的 @ 素材引用，依次提供图片、视频、音频数量")
    parser.add_argument("--verbatim", action="append", default=[], help="必须逐字保留的片段，可重复")
    parser.add_argument("--story-check", type=Path, metavar="JSON",
                        help="按独立 JSON 核对中文双引号台词、引号前发声提示及指定段落的必含文字")
    parser.add_argument("--check-skill", action="store_true", help="检查 Skill 目录结构与相对引用完整性")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出结果")
    args = parser.parse_args()

    if args.max_bytes is not None and (args.max_bytes <= 0 or args.check_skill):
        parser.error("--max-bytes 仅适用于提示词，须填正整数")
    if args.flat_2d and not args.motion:
        parser.error("--flat-2d 需要 --motion")
    if args.fail_on_review and not args.motion:
        parser.error("--fail-on-review 需要 --motion")
    if args.motion and (args.source_ranges or args.check_skill):
        parser.error("--motion 仅适用于提示词正文")
    if args.story_check and (args.check_skill or args.source_ranges):
        parser.error("--story-check 仅适用于提示词正文")
    if args.clip_range and (args.source_ranges or args.check_skill):
        parser.error("--clip-range 仅适用于完整提示词时间轴")
    if args.segment_stats and (args.source_ranges or args.check_skill):
        parser.error("--segment-stats 仅适用于完整提示词时间轴")

    target_path = Path(args.target).expanduser().resolve()
    if not target_path.exists():
        print(f"ERROR: 目标路径不存在: {target_path}", file=sys.stderr)
        return 2

    if args.check_skill:
        passed, result = check_skill_dir(target_path)
    else:
        passed, result = check_prompt_file(
            target_path,
            expected_duration=args.duration,
            max_chars=args.max_chars,
            max_bytes=args.max_bytes,
            clean_mode=args.clean,
            assets=tuple(args.assets) if args.assets is not None else None,
            verbatim=tuple(args.verbatim),
            require_timeline=args.require_timeline,
            source_ranges=args.source_ranges,
            segment_stats=args.segment_stats,
            clip_range=tuple(args.clip_range) if args.clip_range else None,
            check_risks=args.check_risks,
            motion=args.motion,
            flat_2d=args.flat_2d,
            story_check=args.story_check,
        )

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if passed else "FAIL"
        if passed and result.get("review_required"):
            status = "REVIEW"
        print(f"[{status}] {target_path}")
        if not args.check_skill:
            print(
                f"字符统计：总计 {result['char_count']} 字（非空白 {result['non_whitespace_char_count']} 字）"
                + (f" / 上限 {result['max_chars']} 字" if result["max_chars"] else "")
            )
            print(f"UTF-8 文件 {result['utf8_bytes']} 字节" +
                  (f" / 上限 {args.max_bytes} 字节" if args.max_bytes else ""))
            tl = result["timeline"]
            if tl["segment_count"] > 0:
                limit_label = "源片时长" if args.source_ranges else "目标"
                print(
                    f"时间轴：解析到 {tl['segment_count']} 段，范围 {tl['first_start']}s - {tl['last_end']}s"
                    + (f"（{limit_label} {result['expected_duration']}s）" if result["expected_duration"] is not None else "")
                )
                if "clip_range" in tl:
                    info = tl["clip_range"]
                    print(f"逐段独立生成假设：单次 {info['min_seconds']:g}–{info['max_seconds']:g} 秒，片内剪辑不受此限。")
                    if info["min_footage_seconds"] is not None:
                        print(f"每段各取一次至少需 {info['min_footage_seconds']:g} 秒素材，未计档位取整、重试或费用。")
                if args.segment_stats:
                    print("段落分布（含标题和音效，行数不代表动作或镜头数）")
                    for seg in tl["segments"]:
                        stat = seg["stats"]
                        cps = f" ≈ {stat['chars_per_second']:.1f}字/秒" if stat.get("chars_per_second") is not None else ""
                        print(f"  第{seg['line']}行 {seg['raw']} | {stat['seconds']:g}秒 | "
                              f"{stat['text_lines']}行 | {stat['non_whitespace_chars']}个非空白字符{cps}")
                        for beat in seg.get("beats", []):
                            print(f"    镜内 {beat['start']:g}–{beat['end']:g}秒 | "
                                  f"{beat['chars']}字 ≈ {beat['chars_per_second']:.1f}字/秒")
            else:
                print("时间轴：未检测到行首时间分段")
        else:
            print(f"Skill 名称：{result.get('skill_name')} | 已校验相对链接数：{result['checked_links_count']}")

        for w in result.get("warnings", []):
            print(f"  [WARN] {w}")
        for e in result.get("errors", []):
            print(f"  [ERR]  {e}")
        if "note" in result:
            print(f"说明：{result['note']}")

    if passed and args.fail_on_review and result.get("review_required"):
        return 3
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
