#!/usr/bin/env python3
"""从标准输入接收一份 UTF-8 JSON。本地计算，不保存来访者的记录。"""
import argparse
from copy import deepcopy
import json
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True

from lib.bridges import bridge
from lib.catalog import catalog, motifs, SCHOOLS, TOPICS
from lib.core import DATA, GRADES, read
from lib.session import review, run


MAX_BYTES = 65536


def _distinct(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("输入中出现了重复字段，请只保留一个值")
        result[key] = value
    return result


def _finite(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("数值需要在有限范围内")
    return number


def parse_input(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("单次输入超过 64 KiB，请只保留排盘需要的字段")
    try:
        text = raw.decode("utf-8-sig")
        obj = json.loads(text, object_pairs_hook=_distinct,
                         parse_constant=_finite, parse_float=_finite)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("需要一份有效的 UTF-8 JSON 对象，可先用 --example hex 查看示范") from exc
    if not isinstance(obj, dict):
        raise ValueError("每次只接收一个对象")
    return obj


def dispatch(case):
    if not isinstance(case, dict):
        raise ValueError("请求应为 JSON 对象")
    if "card" in case:
        if set(case) != {"card"} or not isinstance(case["card"], str):
            raise ValueError("查规则时只传入 card 编号")
        cards, refs = catalog()
        item = next((c for c in cards if c["id"] == case["card"]), None)
        if item is None:
            raise ValueError("未知规则编号，请用 --list 查看可用范围")
        return {"card": deepcopy(item), "sources": {k: list(refs[k]) for k in item["sources"]}}
    if "review" in case:
        if set(case) - {"review", "school"}:
            raise ValueError("语句复核只接受 review 和可选的 school")
        return review(case["review"], case.get("school"))
    if "kind" in case:
        return bridge(**case)
    return run(case)


def inventory():
    cards, _ = catalog()
    words = motifs()
    groups = {}
    for key, name in SCHOOLS.items():
        ids = [c["id"] for c in cards if c["domain"] == key]
        groups[key] = f"{name}  {ids[0]}–{ids[-1]}"
    return {"体系与规则编号": groups, "主题": list(TOPICS),
            "卦数": len(words["yi"]), "牌数": len(words["tarot"]),
            "示例": list(read(DATA / "examples.json"))}


def _section(record):
    return "\n".join([f"{record['体系']} · {record['主题']}  {record['标题']}",
                       record["取法"], record["解读"]])


def _links(sources):
    return [f"{name}  {url}" if url else name for name, url in sources]


def render(result):
    if "各盘" in result:
        out = [result["核对"], result["共用输入"]]
        out.extend(_section(r) for r in result["各盘"])
        out.append(result["合读"])
        records = result["各盘"]
    elif "排盘" in result:
        out = [_section(result)]
        records = [result]
    elif "route" in result:
        action = result["action"]
        out = [f"建议人工复核（分类器初判为{action}）" if result["review"] else f"分类器初判为{action}",
               result["explanation"]]
        out.extend(f"{c['id']}  {c['title']}  {c['rule']}" for c in result["related"])
        return "\n".join(out)
    elif "card" in result:
        c = result["card"]
        out = [f"{c['id']}  {c['title']}", c["rule"]]
        out.extend(f"示例（{GRADES[e['grade']]}）  {e['text']}" for e in c["examples"])
        return "\n".join(out + _links(result["sources"].values()))
    else:
        return json.dumps(result, ensure_ascii=False, indent=2)
    # 文本只附少量查阅入口，JSON 保留每个体系的完整来源。
    links = []
    for record in records:
        sources = record["参考资料"]
        count = len({p["name"] for p in record["排盘"].get("passages", [])}) or 1
        if record["体系"] == "周易":
            sources = [["《周易》"+p["name"], p["url"]] for p in record["排盘"]["passages"]]
        elif record["体系"] == "塔罗":
            sources = [source for source in sources if "Pictorial Key" in source[0]] or sources
        links.extend(_links(sources[:count]))
    out.append("参考资料选读\n" + "\n".join(dict.fromkeys(links)))
    return "\n\n".join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--example", metavar="NAME", help="执行本地虚构示例，如 Y、birth、hex")
    source.add_argument("--file", type=Path, help="从指定的本地 JSON 文件读取")
    source.add_argument("--list", action="store_true", help="列出体系、主题、规则编号和示例")
    parser.add_argument("--format", choices=("text", "json"), default="text",
                        help="text 为白话摘要，json 含完整排盘和来源")
    args = parser.parse_args()
    try:
        if args.list:
            result = inventory()
        else:
            if args.example is not None:
                samples = read(DATA / "examples.json")
                if args.example not in samples:
                    raise ValueError("示例名无效，请用 --list 查看可用名称")
                case = samples[args.example]
            elif args.file is not None:
                if not args.file.is_file():
                    raise ValueError("需要一个本地 JSON 文件")
                with args.file.open("rb") as f:
                    case = parse_input(f.read(MAX_BYTES + 1))
            elif sys.stdin.isatty():
                parser.print_help()
                return 0
            else:
                case = parse_input(sys.stdin.buffer.read(MAX_BYTES + 1))
            result = dispatch(case)
        content = (render(result) if args.format == "text"
                   else json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        print(content)
        return 0
    except ModuleNotFoundError as exc:
        message = f"缺少依赖 {exc.name}。请用同一 Python 环境安装 Skill 目录中的 requirements.txt。"
    except OSError:
        message = "本地文件读取失败，请检查输入文件权限和 Skill 资源是否完整。"
    except (ValueError, OverflowError) as exc:
        message = str(exc)
    print(json.dumps({"error": message}, ensure_ascii=False) if args.format == "json"
          else "无法计算 · " + message, file=sys.stderr)
    return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    raise SystemExit(main())
