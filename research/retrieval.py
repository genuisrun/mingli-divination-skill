"""用原四领域题库自带的规则编号，对比改版前后检索。已见题，仅供开发诊断。"""
from collections import Counter
import math
import re
import unicodedata

from lib.catalog import catalog
from lib.session import review
from .core import DATA, RESULTS, rows, dump


def _baseline(text, cards):
    """原实现只对规则名与正文做单字和双字匹配。"""
    def grams(s):
        v = re.sub(r"[^a-z0-9\u3400-\u9fff]", "", unicodedata.normalize("NFKC", s).lower())
        return set(v) | {v[j:j+2] for j in range(len(v)-1)}

    query = grams(text)

    def score(c):
        base = grams(c["title"] + c["rule"])
        return sum(1 if len(a) == 1 else 6 for a in base & query) / math.sqrt(1 + len(base))

    return [c for c in sorted(cards, key=score, reverse=True)[:3] if score(c) > 0]


def evaluate_retrieval():
    bank = rows(DATA / "challenges.jsonl")
    cards, _ = catalog()
    report = {}
    evidence = []
    for scope in ("specified", "all"):
        summary = Counter()
        for q in bank:
            domain = q["domain"] if scope == "specified" else None
            selected = [c for c in cards if not domain or c["domain"] == domain]
            found = {
                "baseline": _baseline(q["text"], selected),
                "current": review(q["text"], domain)["related"],
            }
            ids = {method: [c["id"] for c in group] for method, group in found.items()}
            for method, ranking in ids.items():
                for k in (1, 3):
                    summary[f"{method}@{k}"] += int(q["card"] in ranking[:k])
            evidence.append({"scope":scope, "id":q["id"], "expected":q["card"], **ids})
        report[scope] = {"n":len(bank), **summary}
    dump(RESULTS / "retrieval.json", report)
    dump(RESULTS / "retrieval_predictions.jsonl", evidence, True)
    return report
