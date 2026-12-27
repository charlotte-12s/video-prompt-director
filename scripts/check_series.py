#!/usr/bin/env python3
"""Read-only comparison of curated series notes, never inferred from video."""
import argparse
import json
from pathlib import Path


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _records(rows, group):
    if not isinstance(rows, list) or (group == "current" and not rows):
        raise ValueError(group + " 应为数组，current 至少需要一项")
    seen = set()
    for i, item in enumerate(rows, 1):
        label = "{}[{}]".format(group, i)
        if (not isinstance(item, dict) or set(item) - {"work", "subject", "signature", "choices", "intent"}
                or not all(_text(item.get(k)) for k in ("work", "subject"))
                or ("intent" in item and not _text(item["intent"]))):
            raise ValueError(label + " 需要 work、subject 和有效字段")
        key = (item["work"], item["subject"])
        if key in seen:
            raise ValueError(label + " 作品与对象重复，分场请用不同 work")
        seen.add(key)
        if "signature" not in item and "choices" not in item:
            raise ValueError(label + " 缺少 signature 或 choices")
        for field in ("signature", "choices"):
            if field not in item:
                continue
            info = item[field]
            if not isinstance(info, dict) or not info or not all(
                    _text(k) and _text(v) for k, v in info.items()):
                raise ValueError(label + " 的 " + field + " 应为非空短语映射")
        yield item


def compare(data):
    if not isinstance(data, dict) or set(data) != {"history", "current"}:
        raise ValueError("需要 history 和 current 两个数组")
    history = list(_records(data["history"], "history"))
    current = list(_records(data["current"], "current"))
    findings = []
    for new in current:
        locked = {}
        for old in history:
            if old["subject"] == new["subject"]:
                for field, value in old.get("signature", {}).items():
                    locked[field] = (old["work"], value)
        for field, value in new.get("signature", {}).items():
            if field in locked and locked[field][1] != value:
                work, before = locked[field]
                findings.append(dict(kind="固定项变化", previous=work, current=new["work"],
                                     subject=new["subject"], field=field, before=before,
                                     after=value, intent=new.get("intent")))
        # Only compare concrete directorial choices. Shared brand marks never count.
        for old in history:
            same = [k for k, v in new.get("choices", {}).items()
                    if old.get("choices", {}).get(k) == v]
            if len(same) >= 3:
                findings.append(dict(kind="多项安排重复", previous=old["work"],
                                     previous_subject=old["subject"], current=new["work"],
                                     subject=new["subject"], same=same, intent=new.get("intent")))
    return dict(history=len(history), current=len(current), findings=findings,
                note="只比较已填短语。按实际画面复核有意呼应和允许的变化，空结果不能证明无重复。")


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("file", type=Path)
    try:
        report = compare(json.loads(args.parse_args().file.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError) as exc:
        args.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
