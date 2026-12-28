"""在 research/results 重建训练记录，分别复核运算、原领域和跨领域测试。"""
import argparse
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "skills/mingli-divination/scripts"), str(ROOT)]

from research.checks import all_checks
from research.core import ASSETS, DATA, RESULTS, dump, rows
from research.distill import generate
from research.validate import require


def replay():
    from research.learn import save, train
    from research.evaluate import audit
    from research.transfer import save_v2
    from research.final import final_score
    from research.far import evaluate
    from research.retrieval import evaluate_retrieval

    cards, examples = generate()
    require(cards == rows(ASSETS / "cards.jsonl"), "原四领域规则与打包资料不一致")
    require(examples == rows(DATA / "augmented.jsonl"), "无法复现数据增强")
    artifacts = train()
    save(artifacts)
    audit(artifacts)
    candidate = save_v2(artifacts)
    locked = final_score(artifacts, candidate)
    far = evaluate(artifacts)
    scores = {
        "original": locked["scores"],
        "new": far["independent"]["scores"],
        "new_cards": far["card_examples"]["scores"],
    }
    summary = {"examples": dict(Counter(q["origin"] for q in examples)),
               "sets": {k: {m: row[m] for m in ("base", "release")} for k, row in scores.items()}}
    dump(RESULTS / "summary.json", summary)
    print("规则检索（开发题）", evaluate_retrieval())
    for key, comparison in summary["sets"].items():
        before, after = comparison["base"], comparison["release"]
        print(f"{key}  {before['correct']} → {after['correct']} / {after['n']}  "
              f"过度推断漏检 {after['x_missed']} / {after['x_count']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checks-only", action="store_true", help="只重算规则与盘面，不重放训练")
    args = parser.parse_args()
    checks = all_checks()
    print(f"已检查 {checks['hex']['pairs']} 组卦变，{checks['topics']['total']} 次主题切换，"
          f"{checks['tarot']} 个塔罗方向。")
    if not args.checks_only:
        replay()
