"""Verify a planned local image manifest. Does not inspect images or contact a provider."""
import hashlib
import json
from pathlib import Path
import re
import sys


def verify(path):
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    root = path.resolve().parent

    def local(name):
        p = (root / name).resolve()
        if Path(name).is_absolute() or root not in p.parents:
            raise ValueError("文件应在清单目录内 " + name)
        return p

    def require(ok, message):
        if not ok:
            raise ValueError(message)

    lib, cards = data["images"], data["cards"]
    require(isinstance(lib, dict) and isinstance(cards, dict) and data["shots"], "清单为空")
    result = []
    for shot in data["shots"]:
        tag = shot["id"] + " "
        draft = local(shot["prompt"]).read_text(encoding="utf-8-sig")
        lines = re.findall(r'^\s*@图片([0-9]+)[ \t]*(.*)$', draft, re.M)
        order = shot["order"]
        require(order and [n for n, _ in lines] == [str(i+1) for i in range(len(order))],
                tag + "每图单独一行并按图号排列")
        require(set(re.findall(r"@图片([0-9]+)",draft)) == {n for n,_ in lines},tag+"额外图号")
        active = shot["active"]
        seen, claims = set(), set()
        for key, (_, line) in zip(order, lines):
            img = lib[key]
            owner, field = img["card"], img["field"]
            label = tag + key + " "
            require(img["usage"] == "input", label+"只可对照")
            require(owner in active, label+"形态或场次不符")
            require(field and (owner,field) not in claims, label+"同一属性多个主图")
            claims.add((owner,field))
            require(img["cue"] and img["cue"] in line, label+"该行缺少分工标识")
            digest = hashlib.sha256(local(img["file"]).read_bytes()).hexdigest()
            require(digest == img["sha256"],label+"文件内容变化")
            require(digest not in seen,label+"重复图")
            seen.add(digest)
        for owner in active:
            card = cards[owner]
            for field in card.get("required_fields",[]):
                require((owner,field) in claims,tag+owner+" 缺图 "+field)
            for word in card["fixed"]:
                require(word and word in draft,tag+owner+" 缺少 "+word)
            for word in card.get("exclude",[]):
                require(word not in draft,tag+owner+" 冲突 "+word)
        result.append(tag+"→".join(order))
    require(result,"无待检段")
    return result


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("python3 scripts/check_assets.py manifest.json")
    try:
        for row in verify(sys.argv[1]):
            print("[PASS]",row)
    except (KeyError, TypeError, ValueError, OSError, AttributeError) as err:
        sys.exit("[FAIL] "+str(err))
