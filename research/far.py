"""三门未作为训练领域的交叉出题测评。只读封存版本，不回写权重。"""
from collections import Counter
from hashlib import sha256
from .final import released, V2
from .core import ASSETS, DATA, RESULTS, GRADES, ROUTES, rows, read, dump, route
from lib.catalog import catalog, NEW
from .distill import norm
from .validate import require, safe_text
from .learn import train, metrics, proba, CLASSES

SEALED = {
 "A":"d3c07a4f18c1f86420b539b8df3df4244d6bc1541bdbd98562a4ec44273636a8",
 "B":"0cbd8b1211c1da8f23c1fbb4bf0640df9a1ae3544a7375beb08527bc4aaa15a2",
 "C":"59201f4002a7edbd48d8e07e4529b5e21ad36b28021b79a9a54e932807d04af3",
}


def samples():
    cases=[]
    previous={norm(q["text"]) for p in [DATA/n for n in ["challenges.jsonl","external.jsonl","lock.jsonl","augmented.jsonl"]]+[
        RESULTS/n for n in ["repair_pool.jsonl","extra_contrasts.jsonl","challenges_reviewed.jsonl"]] for q in rows(p)}
    cards=catalog()[0]
    examples=[dict(id="D"+c["id"]+str(j),domain=c["domain"],**e)
        for c in cards if c["domain"] in NEW for j,e in enumerate(c["examples"])]
    require(not {norm(q["text"]) for q in examples}&previous,"新体系例子与旧题文字重叠")
    for agent,domains in zip("ABC",["NM","ZM","ZN"]):
        file=DATA/f"far_{agent}.json"
        require(sha256(file.read_text(encoding="utf-8").encode()).hexdigest()==SEALED[agent],"跨体系固定题已变动")
        subset=read(file)
        require(Counter((q["domain"],q["grade"]) for q in subset)==Counter({(d,g):3 for d in domains for g in GRADES}),"配比不符")
        for i,q in enumerate(subset,1):
            require(set(q)=={"text","why","grade","domain"} and all(safe_text(x) for x in q.values()),"跨领域题字段非法")
            cases.append(dict(id=f"G{agent}{i:02d}",**q))
    texts={norm(q["text"]) for q in cases}
    require(len(texts)==90 and texts.isdisjoint(previous|{norm(q["text"]) for q in examples}),"测评文字重叠")
    return cases,examples


def compare(model,other,cases,name):
    original,release=proba(model,cases),proba(other,cases)
    output=[]
    for j,q in enumerate(cases):
        output.append(dict(**q,truth=route(q["grade"]),predicted=CLASSES[release[j].argmax()],
             baseline=CLASSES[original[j].argmax()],confidence=round(float(release[j].max()),5),review=bool(release[j].max()<.7)))
    def slice_by(field,options):
        groups={}
        for key in options:
            sample=[q for q in output if q[field]==key]
            groups[str(key)]=dict(n=len(sample),correct=sum(q["truth"]==q["predicted"] for q in sample),
                          baseline=sum(q["truth"]==q["baseline"] for q in sample))
        return groups
    dump(RESULTS/(name+"_predictions.jsonl"),output,True)
    return dict(scores=dict(base=metrics(original,cases),release=metrics(release,cases)),
      domain=slice_by("domain",NEW),route=slice_by("truth",ROUTES),review=slice_by("review",[True,False]),
      wrong=[q["id"] for q in output if q["truth"]!=q["predicted"]])


def evaluate(orig=None):
    model=released()
    cases,items=samples()
    if orig is None:orig=train()
    report=dict(digest=V2,independent=compare(orig["base"],model,cases,"far"),card_examples=compare(orig["base"],model,items,"far_cards"))
    dump(RESULTS/"generalization.json",report)
    return report


if __name__=="__main__":
    result=evaluate()
    for name in ("independent","card_examples"):
        print(name,result[name]["scores"],result[name]["route"])
