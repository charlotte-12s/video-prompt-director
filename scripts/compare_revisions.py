"""Align two timed drafts by user-defined events. Report evidence, never score aesthetics."""
import argparse
import json
from pathlib import Path

from check_prompt import check_prompt_file, GLOBAL_SECTION, AUDIO_SECTION


def read_draft(path):
    ok, report = check_prompt_file(path, None, None, False, require_timeline=True)
    if not ok:
        raise ValueError(f"{path}: " + " / ".join(report["errors"]))
    rows = report["timeline"]["segments"]
    lines = path.read_text(encoding="utf-8").splitlines()
    for pos, row in enumerate(rows):
        stop = rows[pos + 1]["line"] - 1 if pos + 1 < len(rows) else len(lines)
        body = []
        for line in lines[row["line"] - 1:stop]:
            if GLOBAL_SECTION.match(line.strip()) or AUDIO_SECTION.match(line.strip()):
                break
            body.append(line)
        row["body"] = "\n".join(body)
    return rows


def matches(rows, phrases):
    return [i for i, row in enumerate(rows, 1)
            if any(p in row["body"] for p in phrases)]


def compare(before, after, events):
    if not isinstance(events, list) or not events:
        raise ValueError("对照表须为非空数组")
    drafts = {"before": before, "after": after}
    used = {k: set() for k in drafts}
    results = []
    for n, spec in enumerate(events, 1):
        if (not isinstance(spec, dict) or not isinstance(spec.get("event"), str)
                or not spec["event"].strip() or set(spec) - {"event", "before", "after", "watch"}):
            raise ValueError(f"第 {n} 组名称或字段不合法")
        name = spec["event"]
        item = {"event": name, "notes": [], "watch": []}
        for side, rows in drafts.items():
            ids = spec.get(side)
            if not isinstance(ids, list) or any(type(i) is not int or not 1 <= i <= len(rows) for i in ids):
                raise ValueError(f"{name} {side} 需要有效段号数组（1–{len(rows)}）")
            if ids != sorted(set(ids)) or used[side].intersection(ids):
                raise ValueError(f"{name} {side} 段号必须递增，不能重复计时")
            used[side].update(ids)
            seconds = sum(rows[i-1]["end"] - rows[i-1]["start"] for i in ids)
            item[side] = {"ids": ids, "seconds": round(seconds, 6),
                          "ranges": [[rows[i-1]["start"], rows[i-1]["end"]] for i in ids]}
        if not spec["before"] and not spec["after"]:
            raise ValueError(f"{name} 两侧不能同时为空")
        delta = round(item["after"]["seconds"] - item["before"]["seconds"], 6)
        item["delta"] = delta
        if not spec["after"]:
            item["notes"].append("新版无对应段")
        elif not spec["before"]:
            item["notes"].append("新增段")
        elif delta < 0:
            item["notes"].append("时长缩短，复查原有看点")
        elif delta > 0:
            item["notes"].append("时长增加，核对时间来源")
        elif item["before"]["ranges"][0][0] != item["after"]["ranges"][0][0]:
            item["notes"].append("等长移位，核对前后交接")
        watch = spec.get("watch", {})
        if not isinstance(watch, dict):
            raise ValueError(f"{name} watch 应为对象")
        for label, phrases in watch.items():
            if (not label.strip() or not isinstance(phrases, list) or not phrases or
                    any(not isinstance(p, str) or not p.strip() for p in phrases)):
                raise ValueError(f"{name} 每项需有名称及非空短语数组")
            cue = {"label": label}
            for side, rows in drafts.items():
                hits = matches(rows, phrases)
                cue[side] = [i for i in hits if i in spec[side]]
                if not cue[side]:
                    where = "原稿" if side == "before" else "新稿"
                    msg = f"仅在其他段 {hits} 出现" if hits else "未匹配，查换写或缺失"
                    item["notes"].append(f"{label} · {where}{msg}")
            item["watch"].append(cue)
        results.append(item)
    return {"events": results,
            "total": {k: rows[-1]["end"] for k, rows in drafts.items()},
            "unmapped": {k: sorted(set(range(1, len(rows)+1)) - used[k]) for k, rows in drafts.items()},
            "note": "仅按指定事件核算时长和短语位置。未覆盖段、等效改写、否定句和实际画面须另行核对。"}


def spans(side):
    return "、".join(f"{start:g}–{end:g}" for start, end in side["ranges"]) or "无"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("before", "after", "events"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        report = compare(read_draft(args.before), read_draft(args.after),
                         json.loads(args.events.read_text(encoding="utf-8")))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    print("全片 {before:g} 秒 → {after:g} 秒".format(**report["total"]))
    for row in report["events"]:
        a, b = row["before"], row["after"]
        print(f'{row["event"]}　{a["ids"]} {a["seconds"]:g} 秒 → {b["ids"]} '
              f'{b["seconds"]:g} 秒（{row["delta"]:+g} 秒）')
        print(f"  时码（秒）　{spans(a)} → {spans(b)}")
        for cue in row["watch"]:
            print(f'  {cue["label"]}　原稿 {cue["before"]} → 新稿 {cue["after"]}')
        for msg in row["notes"]:
            print("  请复核　" + msg)
    print("未覆盖段　原稿 {before}　新稿 {after}".format(**report["unmapped"]))
    print(report["note"])


if __name__ == "__main__":
    main()
