"""Check explicit shot-by-shot continuity states (need/change/once/target).

Standard library only. Read-only: never modifies prompt files or makes network calls.
"""
from __future__ import annotations

import json
import sys
from decimal import Decimal, InvalidOperation


def _positive_number(value) -> Decimal:
    if type(value) not in (int, float, str, Decimal):
        raise ValueError("秒数必须为数字")
    n = Decimal(str(value))
    if not n.is_finite() or n <= 0:
        raise ValueError("秒数必须大于零")
    return n


def _facts(val) -> dict[str, str]:
    if not isinstance(val, dict) or not all(
        isinstance(k, str) and k.strip() and isinstance(v, str) and v.strip()
        for k, v in val.items()
    ):
        raise ValueError("状态应为非空文字键与非空文字值组成的对象")
    return val


def _compare(required: dict[str, str], current: dict[str, str], label: str, errors: list[str]) -> None:
    for key, expected in required.items():
        if key not in current:
            errors.append(f"{label}未交代「{key}」，需要 {expected}")
        elif expected != current[key]:
            errors.append(f"{label}「{key}」应接 {current[key]}，本处写 {expected}")


def check(data: dict) -> dict:
    if not isinstance(data, dict):
        raise ValueError("顶层须为对象")
    unknown_top = set(data) - {"first", "count", "seconds", "initial", "shots", "target"}
    if unknown_top:
        raise ValueError(f"顶层含未定义的字段：{', '.join(sorted(unknown_top))}")

    rows = data.get("shots")
    if not isinstance(rows, list) or not rows:
        raise ValueError("需要非空的镜头列表 shots")

    state = _facts(data.get("initial", {})).copy()
    start = data.get("first", 1)
    count = data.get("count", len(rows))
    if any(type(n) is not int or n < 1 for n in (start, count)):
        raise ValueError("first 和 count 必须是正整数")

    errors: list[str] = []
    history: dict[str, int] = {}
    if count != len(rows):
        errors.append(f"要求 {count} 镜，实际 {len(rows)} 镜")

    timed = "seconds" in data or any(isinstance(r, dict) and "dur" in r for r in rows)
    total = Decimal(0)

    for expected_no, row in enumerate(rows, start):
        if not isinstance(row, dict) or set(row) - {"n", "dur", "need", "change", "once"}:
            raise ValueError(f"第 {expected_no} 镜结构或字段名有误")
        if type(row.get("n")) is not int or row["n"] != expected_no:
            errors.append(f"此处应为镜头 {expected_no}，实际编号 {row.get('n')}")
        if timed:
            if "dur" not in row:
                raise ValueError(f"第 {expected_no} 镜缺少 dur")
            total += _positive_number(row["dur"])

        _compare(_facts(row.get("need", {})), state, f"镜头 {expected_no} 入点", errors)

        cues = row.get("once", [])
        if not isinstance(cues, list) or any(not isinstance(c, str) or not c.strip() for c in cues):
            raise ValueError(f"镜头 {expected_no} 的 once 应是非空事件名列表")
        for cue in cues:
            if cue in history:
                errors.append(f"镜头 {expected_no} 重复镜头 {history[cue]} 的「{cue}」")
            else:
                history[cue] = expected_no

        state.update(_facts(row.get("change", {})))

    if "seconds" in data and _positive_number(data["seconds"]) != total:
        errors.append(f"要求 {data['seconds']} 秒，实计 {total} 秒")

    _compare(_facts(data.get("target", {})), state, "尾帧", errors)

    return {
        "issues": errors,
        "count": len(rows),
        "seconds": str(total) if timed else None,
        "end": state,
    }


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    try:
        if len(args) > 1:
            raise ValueError("仅接受标准输入或单个 JSON 文件路径")
        if len(args) == 1:
            with open(args[0], encoding="utf-8-sig") as stream:
                source = stream.read()
        else:
            source = sys.stdin.read()
        report = check(json.loads(source, parse_float=Decimal))
    except (ValueError, InvalidOperation, OSError) as exc:
        print(f"输入有误：{exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if report["issues"] else 0


if __name__ == "__main__":
    sys.exit(main())
