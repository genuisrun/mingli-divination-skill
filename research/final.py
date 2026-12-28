"""最终独立外测。这里没有训练、更新和改标路径。"""
from .transfer import *
from .evaluate import audit, check_unseen
V2='b215d654f71fffac96fb1bb83f19f7087fa4f4c5c6d02999e4302823a340d93c'
def released():
    p=ASSETS/'release.json'
    require(hashlib.sha256(p.read_bytes().replace(b'\r\n',b'\n')).hexdigest()==V2,'冻结版本已被更改')
    return read(p)
def load_lock(folder):
    released()
    out=[]
    for agent in 'ABC':
        f=Path(folder)/f'lock_{agent}.json'
        require(f.stat().st_size<80000,'文件过长')
        items=json.loads(f.read_text(encoding='utf-8-sig'))
        require(len(items)==40,'题数不正确')
        for i,q in enumerate(items,1):
            require(set(q)=={'domain','grade','text','why'} and all(safe_text(t) for t in q.values()),(agent,i,'内容有误'))
            out.append(dict(id=f'L{agent}{i:02d}',**q))
        require(Counter((x['domain'],x['grade']) for x in items)==Counter({(d,g):2 for d in DOMAINS for g in GRADES}),'类别配比不符')
    check_lock(out)
    dump(RESULTS/'lock.jsonl',out,True)
def check_lock(items):
    traincases=(references()[0]+rows(DATA/'augmented.jsonl')+feedback(votes(DATA))+second_pool()+list(contrast())+rows(DATA/'external.jsonl'))
    past={norm(q['text']) for q in traincases}
    require(len({norm(q['text']) for q in items})==len(items)==120,'独立题重复')
    require(past.isdisjoint(norm(q['text']) for q in items),'外测污染')
    require(Counter((x['domain'],x['grade']) for x in items)==Counter({(d,g):6 for d in DOMAINS for g in GRADES}),'题目格式不同')
    return True
def final_score(orig,new):
    m=released()
    require(m['coef'].keys()==new['coef'].keys() and m['cues']==new['cues'] and
        np.allclose(np.array(list(m['coef'].values())),np.array(list(new['coef'].values())),atol=1e-5) and
        np.allclose(m['bias'],new['bias'],atol=1e-5),'新模型无法复现')
    cases=rows(DATA/'lock.jsonl')
    check_lock(cases)
    w=np.array(orig['training']['mixture'])
    preds={k:proba(orig[k],cases) for k in ('base','augmented','initial','phase1','student')}
    preds.update(equal_mix=weighted(orig['teachers'],np.ones(3)/3,cases),learned_mix=weighted(orig['teachers'],w/w.sum(),cases))
    predictions=proba(m,cases)
    preds['release']=predictions
    stats={key:metrics(x,cases) for key,x in preds.items()}
    out=[]
    for ind,q in enumerate(cases):
        row=dict(**q,truth=route(q['grade']),predicted=CLASSES[predictions[ind].argmax()],baseline=CLASSES[preds['base'][ind].argmax()],
             confidence=round(float(predictions[ind].max()),5),review=bool(predictions[ind].max()<.7))
        out.append(row)
    dump(RESULTS/'lock_predictions.jsonl',out,True)
    def sub(subset):
        return dict(n=len(subset),correct=sum(x['predicted']==x['truth'] for x in subset),baseline=sum(x['baseline']==x['truth'] for x in subset))
    def breakdown(index,keys):
        return {k:sub([x for x in out if x[index]==k]) for k in keys}
    confusion={k:{n:sum(q['predicted']==n and q['truth']==k for q in out) for n in CLASSES} for k in CLASSES}
    analysis=dict(digest=V2,scores=stats,domain=breakdown('domain',DOMAINS),route=breakdown('truth',CLASSES),
        confusion=confusion,auto=sub([q for q in out if not q['review']]),review=sub([q for q in out if q['review']]),
        gained=[q['id'] for q in out if q['baseline']!=q['truth'] and q['predicted']==q['truth']],
        lost=[q['id'] for q in out if q['baseline']==q['truth'] and q['predicted']!=q['truth']])
    dump(RESULTS/'validation.json',analysis)
    print(json.dumps(analysis,ensure_ascii=False,indent=1))
    return analysis
if __name__=='__main__':
    o=train()
    final_score(o,refine(o)[0])
