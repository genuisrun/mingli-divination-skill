"""三个学习器分别从独立批注学习。用独立校准集拟合非负混合系数，蒸馏至一个四路 softmax 学生。"""
import os
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[key]='1'
from .validate import *
from lib.infer import features, CUES, predict
import numpy as np
from collections import defaultdict
from .repair import CUES2, pool as second_pool

CLASSES=list(ROUTES)
MODES=[dict(widths=[1,2],cue=1.5,pairs=False),
       dict(widths=[2,3],cue=2.7,pairs=False),
       dict(widths=[1],cue=3.1,pairs=True)]
STUDENT=dict(widths=[1,2],cue=3.2,pairs=True)
def one(c):
    return np.eye(len(CLASSES))[CLASSES.index(c)]
def gold(qs):
    return np.array([CLASSES.index(route(q['grade'])) for q in qs],dtype=int)
def softmax(z):
    a=np.exp(z-z.max(axis=1,keepdims=True))
    return a/a.sum(axis=1,keepdims=True)
def fit(items,mode=STUDENT,iterations=100,cues=CUES):
    feats=[features(q[0],mode,cues) for q in items]
    freq=Counter(k for f in feats for k in f)
    index={s:j for j,s in enumerate(sorted(k for k,n in freq.items() if n>=2 or k.startswith('#')))}
    x=np.zeros((len(items),len(index)+1))
    y=np.array([t[1] for t in items])
    w=np.array([t[2] for t in items])
    require(np.allclose(y.sum(axis=1),1) and np.all(w>0) and np.all(y>=0),'非法软标签')
    for i,f in enumerate(feats):
        for k,a in f.items():
            if k in index:x[i,index[k]]=a
    x/=np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1)
    x[:,-1]=.4
    weights=w/((y*w[:,None]).sum(axis=0)[y.argmax(axis=1)]**.8)
    weights/=weights.sum()
    coef=np.zeros((x.shape[1],y.shape[1]))
    # 有上界步长的全批次梯度下降。类别平衡只在训练中使用。
    for step in range(iterations):
        probs=softmax(x@coef)
        grad=x.T@((probs-y)*weights[:,None])+.00038*coef
        coef-=18/(1+step/90)*grad
    return dict(classes=CLASSES,mode=mode,cues=cues,
                bias=np.round(coef[-1]*.4,8).tolist(),
                coef={k:row for k,row in zip(index,np.round(coef[:-1],8).tolist())})
def proba(m,qs):
    return np.array([list(predict(m,q['text']).values()) for q in qs])
def metrics(probs,qs):
    y=gold(qs);p=probs.argmax(axis=1)
    actual=np.clip(probs[np.arange(len(y)),y],1e-9,1)
    return dict(n=len(qs),correct=int((p==y).sum()),accuracy=round(float((p==y).mean()),5),
                x_missed=int(((y==CLASSES.index('X'))&(p!=y)).sum()),
                x_count=int((y==CLASSES.index('X')).sum()),
                loss=round(-float(np.log(actual).mean()),6),
                review=int((probs.max(axis=1)<.7).sum()))
def coefficients(teachers,calib):
    # 固定三个专家，最小化校准集混合分布负对数似然，加入轻微等权正则。
    allp=np.stack([proba(m,calib) for m in teachers],axis=2)
    a=allp[np.arange(len(calib)),gold(calib)]
    w=np.ones(len(teachers))/len(teachers)
    for _ in range(450):
        grad=-(a/np.clip((a@w)[:,None],1e-8,None)).mean(axis=0)+.09*(w-1/len(w))
        w*=np.exp(-.3*grad)
        w/=w.sum()
    return w
def weighted(teachers,w,qs):
    return np.stack([proba(m,qs) for m in teachers],axis=2)@w
def vote_weights(vs,calib):
    # 对答卷的命中率加一平滑。若答卷同质，明确保留并列。
    est=np.array([(1+sum(v['grades'][q['id']]==q['grade'] for q in calib))/(len(calib)+2) for v in vs])
    return est/est.sum()
def vote_dist(vs,weights,k):
    return sum(w*one(route(v['grades'][k])) for w,v in zip(weights,vs))
def check_pool(vs):
    # 三份提议已逐题检查。相同推理结构只留一份，原始文件均保留供追溯。
    skip={'B4':'A3','C3':'A3','C5':'A6','C7':'A7'}
    proposals=[]
    for v in vs:
        for i,p in enumerate(v['proposals']):
            key=v['id']+str(i+1)
            if key not in skip:
                proposals.append(dict(id=key,domain=p['domain'],text=p['text'],grade=p['grade'],why=p['why'],rule=p['rule']))
    return proposals
def feedback(vs):
    pool=check_pool(vs)
    for n,line in enumerate((DATA/'review.psv').read_text(encoding='utf-8').splitlines()):
        if not line:continue
        code,g,s=line.split('|')
        pool.append(dict(id='R%03d'%n,domain=code[0],card=code,text=s,grade=g))
    require(len({norm(q['text']) for q in pool})==len(pool),'改进池重复')
    return pool
def template(s):
    return "来访者补充，「"+s.rstrip("。")+"」。请核对这一句。"
def advance(items,student,teachers,weights,candidates):
    probs=proba(student,candidates)
    agreement=weighted(teachers,weights,candidates)
    y=gold(candidates)
    # 优先低真类分数，分层防止一类包揽所有改进样本。标签走人工核定，不把错误滚入下一轮。
    rank=np.argsort(probs[np.arange(len(candidates)),y],kind="stable")
    chosen=[]
    for j in range(len(CLASSES)):
        chosen.extend([i for i in rank if y[i]==j][:4])
    new=list(items);log=[]
    for i in chosen:
        q=candidates[i];target=one(route(q['grade']))
        confidence=probs[i,y[i]]
        target=.90*target+.07*agreement[i]+.03*probs[i]
        w=1.8+4.5*(1-confidence)
        new.extend([(q['text'],target,w),(template(q['text']),target,w*.45)])
        log.append(dict(id=q['id'],truth=CLASSES[y[i]],before=CLASSES[probs[i].argmax()],true_score=round(float(confidence),4)))
    return new,[q for i,q in enumerate(candidates) if i not in chosen],log

def train():
    bank,_=references()
    sets={s:[q for q in bank if q['split']==s] for s in ('adapt','weight','dev')}
    vs=votes(DATA)
    source=rows(DATA/'augmented.jsonl')
    base_w={'seed':1.,'computed':.12,'context':.38,'paraphrase':.32,'contrast':.7}
    items=[(q['text'],one(q['route']),base_w[q['origin']]) for q in source]
    base=fit([it for it,q in zip(items,source) if q['origin']=='seed'])
    aug=fit(items)
    a,calib,dev=sets['adapt'],sets['weight'],sets['dev']
    vw=vote_weights(vs,calib)
    teachers=[]
    for v,mode in zip(vs,MODES):
        extra=[(q['text'],one(route(v['grades'][q['id']])),3.) for q in a]
        teachers.append(fit(items+extra,mode))
    w=coefficients(teachers,calib)
    source_p=weighted(teachers,w,source)
    guides=weighted(teachers,w,a)
    mixed=[(text,.8*gt+.2*source_p[i],mass) for i,(text,gt,mass) in enumerate(items)]
    for i,q in enumerate(a):
        mixed.append((q['text'],.75*vote_dist(vs,vw,q['id'])+.25*guides[i],3.0))
    first=fit(mixed)
    current=first
    previous=metrics(proba(current,dev),dev)
    pool=feedback(vs)
    require(set(norm(e['text']) for e in pool).isdisjoint(norm(q['text']) for q in bank),'错误池污染')
    rounds=[];n_reject=0
    for r in range(1,7):
        if not pool:break
        sample,pool,ledger=advance(mixed,current,teachers,w,pool)
        candidate=fit(sample)
        after=metrics(proba(candidate,dev),dev)
        # 闭环验收：正确数不得下降、越界漏检不得增加，对数损失必须有实质下降。
        accepted=after['correct']>=previous['correct'] and after['x_missed']<=previous['x_missed'] and after['loss']<previous['loss']-.0005
        rounds.append(dict(round=r,prior=previous,proposed=after,accepted=accepted,samples=ledger))
        if accepted:
            current,previous,mixed=candidate,after,sample
            n_reject=0
        else:n_reject+=1
        if n_reject>=2:break
    phase1=current
    pool=second_pool()
    require({norm(e['text']) for e in pool}.isdisjoint(norm(q['text']) for q in bank),'迁移池污染')
    n_reject=0
    for r in range(7,13):
        if not pool:break
        sample,pool,ledger=advance(mixed,current,teachers,w,pool)
        candidate=fit(sample,cues=CUES2)
        after=metrics(proba(candidate,dev),dev)
        accepted=after['correct']>=previous['correct'] and after['x_missed']<=previous['x_missed'] and after['loss']<previous['loss']-.0005
        rounds.append(dict(round=r,prior=previous,proposed=after,accepted=accepted,samples=ledger))
        if accepted:
            current,previous,mixed=candidate,after,sample
            n_reject=0
        else:n_reject+=1
        if n_reject>=2:break
    summary=dict(calibration_ids=[q['id'] for q in calib],adapt_ids=[q['id'] for q in a],dev_ids=[q['id'] for q in dev],
         teacher_order=['A','B','C'],vote_weights=vw.round(8).tolist(),mixture=w.round(8).tolist(),models=[m['mode'] for m in teachers],
         baseline=metrics(proba(base,dev),dev),augmented=metrics(proba(aug,dev),dev),
         initial=metrics(proba(first,dev),dev),accepted=previous,iterations=rounds,
         accepted_count=sum(s['accepted'] for s in rounds),final_examples=len(mixed),features=len(current['coef']))
    return dict(base=base,augmented=aug,teachers=teachers,initial=first,phase1=phase1,student=current,training=summary)
def save(artifacts):
    for k in ['student','training']:dump(RESULTS/(k+'.json'),artifacts[k])
    dump(RESULTS/'challenges_reviewed.jsonl',check_pool(votes(DATA)),True)
    dump(RESULTS/'repair_pool.jsonl',second_pool(),True)
    print(json.dumps({k:v for k,v in artifacts['training'].items() if not k.endswith('_ids') and k!='models' and k!='iterations'},ensure_ascii=False,indent=2))
    for it in artifacts['training']['iterations']:print('Round',it['round'],it['proposed'],'keep' if it['accepted'] else 'reject')
if __name__=="__main__":save(train())
