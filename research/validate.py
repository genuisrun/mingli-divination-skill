"""分开校准、开发和封存题。所有外部答卷只作为文本和有限值字段处理。"""
import re, hashlib
from fractions import Fraction
from collections import Counter
from .distill import norm, cards
from .core import *
KEYS={'challenges.jsonl':'eacb914210909fcdda1c870df88cd74a521cad20062a3a8c873bec04000550e4',
      'calculations.jsonl':'97f77147d505d8848133cfa557280554b532ac950625cc9f4b33c01e62970bd8'}
def require(condition, reason):
    if not condition:raise ValueError(reason)
def references():
    for file,digest in KEYS.items():
        raw=(DATA/file).read_bytes().replace(b'\r\n',b'\n')
        require(hashlib.sha256(raw).hexdigest()==digest, '固定题库已更改 '+file)
    bank=rows(DATA/'challenges.jsonl')
    probes=rows(DATA/'calculations.jsonl')
    index={x['id'] for x in cards()}
    require(len({x['id'] for x in bank})==len({norm(x['text']) for x in bank})==160,"重复的盲题")
    require(len(probes)==len({p['id'] for p in probes})==24,"计算题不完整")
    for q in bank:
        require(q['card'] in index and q['domain']==q['card'][0] and q['grade'] in GRADES,'题库格式')
    counts=Counter((q['split'],q['domain'],q['grade']) for q in bank)
    for s in ['adapt','weight','dev','audit']:
        for domain in DOMAINS:
            for grade in GRADES:require(counts[(s,domain,grade)]==2,'题库配比变动')
    training={norm(x['text']) for x in rows(DATA/'augmented.jsonl')}
    require(not any(norm(q['text']) in training for q in bank),'训练与盲题文字重合')
    return bank,probes
def safe_text(x):
    return type(x) is str and 1<=len(x)<=350 and not re.search(r'[\x00-\x1f<>]|https?://',x,re.I)
def votes(p):
    bank,probes=references()
    known={q['id'] for q in bank}
    out=[]
    for code in 'ABC':
        place=Path(p)/f'vote_{code}.json'
        require(place.stat().st_size<80000,'超长答卷')
        entry=json.loads(place.read_text(encoding='utf-8-sig'))
        require(set(entry)=={'id','grades','answers','notes','proposals'} and entry['id']==code,'答卷标识')
        require(set(entry['grades'])==known and all(x in GRADES for x in entry['grades'].values()),'缺答或有越界分类')
        require(set(entry['answers'])=={x['id'] for x in probes} and all(re.fullmatch(r'[\dA-Za-z\u4e00-\u9fff. /:-]{1,24}',x) for x in entry['answers'].values()),'短答字段')
        require(set(entry['notes'])<=known and all(safe_text(x) for x in entry['notes'].values()),'注释字段')
        require(Counter(x['domain'] for x in entry['proposals'])==Counter({d:2 for d in DOMAINS}),'补充题数量')
        for x in entry['proposals']:
            require(set(x)=={'domain','risk','rule','text','grade','why'} and x['grade'] in GRADES and all(safe_text(t) for t in x.values()),'建议字段')
            require(norm(x['text']) not in {norm(y['text']) for y in bank},'新增题和题库重叠')
        out.append(entry)
    return out
def probe_check():
    # 与手编答案独立的重新计算，任何一项不合即停止。
    from datetime import datetime, timedelta
    _,probes=references()
    a=[month_stem('甲','亥'),hour_stem('辛',15),god('戊','乙')]
    start=next(i for i in range(60) if cycle(i)=="丁酉")//10*10
    a+=[cycle(start+10)[1]+cycle(start+11)[1],cycle(next(i for i in range(60) if cycle(i)=='壬辰')+1),
        (datetime(2024,6,1,12,2)+timedelta(minutes=4*(114-120)-11)).strftime('%H:%M')]
    a+=[str(short(60.25,337.75)),zodiac(181.375)[0],str((4-10)%12+1),str(round((359.4-.8+180)%360-180,1)),
        str(aspect(0,123.5)['error']),(datetime(2024,3,1,0,20)-timedelta(hours=5,minutes=45)).strftime('%Y-%m-%d %H:%M')]
    for seq in ['979786','689968','998679']:
        y=decode(seq)
        a.append(f"{y['base']['number']}/{y['changed']['number']}")
    def bits(no):
        top,bot=next((i,j) for i in range(8) for j in range(8) if GRID[i][j]==no)
        return [(t>>k)&1 for t in (bot,top) for k in range(3)]
    a.append(''.join({(0,1):'6',(1,1):'7',(0,0):'8',(1,0):'9'}[pair] for pair in zip(bits(17),bits(35))))
    yy=decode('669796')
    a.extend([str(6*Fraction(1,4)*Fraction(3,4)**5),str(yy['changed']['number'])+'/'+str(next(i for i in range(1,7) if i not in yy['moving']))])
    a+=list(map(str,[MAJORS.index('月亮'),Fraction(22*56,math.comb(78,2)),math.perm(78,3),4*4-3,Fraction(13,55),math.comb(22,2)*4]))
    for q,calc in zip(probes,a):
        require(calc==q['answer'],(q['id'],calc,q['answer']))
    return a
