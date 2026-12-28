"""锁定学生后再读独立题。不从评测函数回写权重或配置。"""
from .learn import *
FREEZE='2334ec5a066cdb0f5e1ed52c77a4807f73d397159a561f116b966c385863f821'
def freeze_ok():
    saved=DATA/'student.json'
    require(hashlib.sha256(saved.read_bytes().replace(b'\r\n',b'\n')).hexdigest()==FREEZE,
            '与已冻结版本不同，请勿把新模型的成绩当成原实验。')
def external_files(p):
    out=[]
    for agent in 'ABC':
        path=Path(p)/f'external_{agent}.json'
        require(path.stat().st_size<60000,'异常题库大小')
        qq=json.loads(path.read_text(encoding='utf-8-sig'))
        require(len(qq)==20,'各20个独立评测题')
        for i,q in enumerate(qq,1):
            require(set(q.keys())=={'domain','grade','text','why'} and all(safe_text(x) for x in q.values()),'外测题字段越界')
            require(q['domain'] in DOMAINS and q['grade'] in GRADES,'非法分类')
            out.append(dict(id=agent+f'-{i:02d}',**q))
        require(Counter((q['domain'],q['grade']) for q in qq)==Counter((d,g) for d in DOMAINS for g in GRADES),'外测缺类型')
    return out
def check_unseen(ext,vs,bank):
    other=rows(DATA/'augmented.jsonl')+feedback(vs)+second_pool()+bank
    avoid={norm(q['text']) for q in other}
    require(len(ext)==len({norm(q['text']) for q in ext})==60,'外测内部重复')
    require(not any(norm(q['text']) in avoid for q in ext),'外测和训练原题重合')
def import_test(path):
    freeze_ok()
    items=external_files(path)
    check_unseen(items,votes(DATA),references()[0])
    dump(RESULTS/'external.jsonl',items,True)

def count_vote(vs,w,q,field):
    tally=defaultdict(float)
    pred=[v[field][q['id']] for v in vs]
    for i,val in enumerate(pred):
        tally[val]+=w[i]
    best=max(tally.values())
    tops=[k for k,v in tally.items() if abs(best-v)<1e-8]
    return dict(id=q['id'],domain=q['domain'],votes=pred,
       answer=tops[0] if len(tops)==1 else '复核',agreement=max(Counter(pred).values()),
       reference=q['answer' if field=='answers' else 'grade'])
def summarize(voted):
    return dict(n=len(voted),individual=[sum(int(q['votes'][i]==q['reference']) for q in voted) for i in range(3)],
      correct=sum(q['answer']==q['reference'] for q in voted), all_agree=sum(q['agreement']==3 for q in voted),
      unresolved=sum(q['answer']=='复核' for q in voted))
def score(m,qs,key):
    w=np.array(m['training']['mixture']);w=w/w.sum()
    vectors={k:proba(m[k],qs) for k in ['base','augmented','initial','phase1','student']}
    teacher=[proba(t,qs) for t in m['teachers']]
    vectors.update({'expert_'+str(i+1):p for i,p in enumerate(teacher)})
    vectors.update(equal_mix=np.mean(teacher,axis=0),learned_mix=weighted(m['teachers'],w,qs))
    predictions=vectors['student']
    out=[]
    for i,q in enumerate(qs):
        j=predictions[i].argmax()
        out.append(dict(id=q['id'],domain=q['domain'],text=q['text'],reference=route(q['grade']),
            baseline=CLASSES[vectors['base'][i].argmax()],predicted=CLASSES[j],
            confidence=round(float(predictions[i,j]),5),review=bool(predictions[i,j]<.7),
            explanation=q.get('note',q.get('why'))))
    domain_results={}
    for d in DOMAINS:
        sub=[q for q in out if q['domain']==d]
        domain_results[d]=dict(n=len(sub),correct=sum(q['predicted']==q['reference'] for q in sub))
    dump(RESULTS/(key+'_predictions.jsonl'),out,True)
    return dict(stages={label:metrics(p,qs) for label,p in vectors.items()},domains=domain_results,
            incorrect=[p['id'] for p in out if p['reference']!=p['predicted']],
            high_confidence_errors=[p['id'] for p in out if p['reference']!=p['predicted'] and not p['review']])
def audit(m):
    freeze_ok()
    saved=read(DATA/'student.json')
    # 允许其他BLAS实现的微量浮点差，不用新权重替代已冻结的唯一被测版本。
    require(saved['coef'].keys()==m['student']['coef'].keys() and saved['cues']==m['student']['cues'] and
      np.allclose(np.array(list(saved['coef'].values())),np.array(list(m['student']['coef'].values())),atol=1e-5) and
      np.allclose(saved['bias'],m['student']['bias'],atol=1e-5),'冻结版本复现不一致')
    m['student']=saved
    vs=votes(DATA);bank,probes=references();probe_check()
    ext=rows(DATA/'external.jsonl');check_unseen(ext,vs,bank)
    w=m['training']['vote_weights']
    q_votes=[{**count_vote(vs,w,q,'grades'),'split':q['split']} for q in bank]
    p_votes=[count_vote(vs,w,p,'answers') for p in probes]
    dump(RESULTS/'votes.jsonl',q_votes+p_votes,True)
    pieces={s:[q for q in bank if q['split']==s] for s in ['dev','audit']}
    pieces['external']=ext
    res=dict(frozen=FREEZE,agents=dict(grades=summarize(q_votes),probes=summarize(p_votes),
            audit=summarize([x for x in q_votes if x['split']=='audit'])),
            student={s:score(m,qs,s) for s,qs in pieces.items()})
    dump(RESULTS/'metrics.json',res)
    print(res['agents'])
    for s,x in res['student'].items():
        print(s,'base',x['stages']['base'],'student',x['stages']['student'],'wrong',x['incorrect'])
if __name__=='__main__':
    audit(train())
