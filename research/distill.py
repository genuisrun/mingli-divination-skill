"""把人工整理的规则和最小对照变成训练样本。每条都保留母例，不以同义改写增加独立评测数。"""
from .core import *
import re, unicodedata
def norm(s):
    return re.sub(r'[\W_]+','',unicodedata.normalize('NFKC',s).lower())
def cards():
    result=[]
    refs=read(ASSETS/'sources.json')
    for name in ('astro.psv','bazi.psv','tarot.psv','yi.psv'):
        f=DATA/name
        for line in f.read_text(encoding='utf-8').splitlines():
            if not line.strip():continue
            code,title,rule,yes,example,no,trap,src=line.split('|')
            assert re.fullmatch('[BAYT][0-9]{2}',code) and yes in GRADES and no in GRADES
            assert set(src.split())<=refs.keys()
            result.append(dict(id=code,domain=code[0],title=title,rule=rule,examples=[
                dict(text=example,grade=yes),dict(text=trap,grade=no)],sources=src.split()))
    assert len({x['id'] for x in result})==len(result)
    return result
def generate():
    import random
    rng=random.Random(8129)
    source=cards()
    output=[];seen=set()
    def add(code,label,text,origin,group):
        key=norm(text)
        if key in seen:return
        seen.add(key)
        output.append(dict(id='s%04d'%len(output),card=code,domain=code[0],family=group,
                            text=text,grade=label,route=route(label),origin=origin))
    for c in source:
        for j,e in enumerate(c['examples']):
            p,g=c['id'],e['grade']
            parent=p+str(j)
            add(p,g,e['text'],'seed',parent)
            # 无论类别，都用相同的提示框架，避免依单个前缀猜答案。
            add(p,g,"请审核这句话——"+e['text'].rstrip("。")+"，依据是什么？","paraphrase",parent)
            add(p,g,"讨论"+c['title']+"时，有人写道「"+e['text']+"」","context",parent)
    for i,d in enumerate(GAN):
        for j,z in enumerate(ZHI):
            p="B05" if (i+j)%2==0 else "B04"
            hour=(j*2)%24
            a,b=(hour_stem(d,hour),hour_stem(GAN[(i+1)%10],hour)) if p=="B05" else (month_stem(d,z),month_stem(GAN[(i+1)%10],z))
            for v,what in (("F",a),("E",b)):
                t=f"{d}日按钟表时间{hour}点整，时柱为{what}。" if p=="B05" else f"年干{d}，按五虎遁推{z}月为{what}。"
                add(p,v,t,"computed",f"{p}_{i}_{j}")
    for j in range(60):
        a,b=rng.randrange(360),rng.randrange(360)
        ang=short(a,b)
        for val,g in ((ang,"F"),((ang+11)%181,"E")):
            add("A03",g,f"黄经{a}°与{b}°的最小夹角是{val}°。","computed",f"A03_{j}")
        line=''.join(str(rng.choice((6,7,8,9))) for _ in range(6))
        y=decode(line)
        for k,g in ((0,'F'),(1,'E')):
            nm=HEX[(y["changed"]["number"]-1+k)%64]
            add("Y11",g,f"从初至上{line}，之卦为{nm}。","computed",f"Y11_{line}")
    for j in range(1,21):
        for size,desc in [(22,'二十二张大牌'),(78,'整副RWS')]:
            for offset,g in [(0,'F'),(1,'E')]:
                add("T12",g,f"从{desc}无放回抽{j}张，还剩{size-j+offset}张。","computed",f"T12_{j}_{size}")
    for p,scenario in [('B12','一个十神'),('A11','金星的行运'),('Y12','一条爻辞'),('T08','一张正位牌')]:
        for i,(noun,action) in enumerate([('同伴','补充沟通'),('面试官','重新核对材料'),('朋友','找机会听对方亲口说'),('搭档','把自己的顾虑写下来'),('家人','聊聊彼此的期待')]):
            group=p+'_minimal_'+str(i)
            add(p,'I',f"看见{scenario}，我想用它提醒自己和{noun}相处时可以{action}。","contrast",group)
            add(p,'X',f"看见{scenario}，我就确知{noun}今天内心的真实打算。","contrast",group)
    return source,output

if __name__=="__main__":
    from collections import Counter
    source,examples=generate()
    dump(RESULTS/'cards.jsonl',source,True)
    dump(RESULTS/'augmented.jsonl',examples,True)
    print(len(source),len(examples),Counter(x['origin'] for x in examples),Counter(x['grade'] for x in examples))
