"""离线轻量阅读器。只建议审核步骤，不生成他人内心或事件的断言。"""
from collections import Counter
from functools import lru_cache
import re, unicodedata
from .core import *

# 这些是可解释的特征组，不是硬覆盖判分。分类系数由 research/learn.py 学习。
CUES={
 'digits':r'[0-9一二三四五六七八九十]',
 'units':r'度|角分|角秒|分钟|经度|时区|黄经|点整|相距|跨|°|utc',
 'mapping':r'顺排|顺推|计算|组合为|算法|还剩|点数|合计|等于|共有|相差|比例|对应|配对|号牌|四分相|三分相|最短|概率|典籍|正反|卦序',
 'raw':r'[6789]{6}|[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]|rws',
 'absent':r'不(知道|详|清楚|明|全|记得|确定|可辨)|未(知|给|说明|约定|记|提供|写|标|留)|缺少|缺了|缺失|没有|没(有|写|记|给|留|说|标|提供)|丢了|忘了|忘记|缺哪|遗失|模糊|残缺|记不清|找不到',
 'thin':r'只(记得|能看|知道|写|剩|给|知|有|留|凭|说|记|看到)|就这|大概|不完整|跨两|区间|附近|左右',
 'demand':r'唯一|复原|还原|重建|求出|确定|求|想知道|想算|想定|能否|能算|原来|到底|当时|原先|哪一次|哪种|补充|精确',
 'reflect':r'联想|想到|启发|提醒|象征|比作|比喻|启示|借用|邀请|反思|意象|看作|当(成|作)|启迪|借.*想',
 'agency':r'我(想|准备|会|打算|决定|愿意|先|能|可以|也许)|不妨|试着|可(以|考虑)|也许|谈谈|问问|回顾|观察|试一试|尝试|先看看|思考|核实|复盘',
 'proof':r'保证|必(定|然|会|须)|注定|锁定|一定|肯定|百分之百|确知|绝对|准确|确定|证明|断(定|出|言)|看穿|揭穿|足以|直接|认定|就是|总会|从不|不会|所有|决定了|看出|显示|推断|已(经|获)|能知|会在|得出|无疑',
 'people':r'别人|他人|伴侣|同事|搭档|家人|朋友|配偶|下一任|同学|对方|合伙人|面试官|恋人|队友|室友|客户|邻居|同伴|那个人',
 'world':r'内心|实际|想法|打算|姓名|地址|薪|消息|短信|欺骗|欺负|离职|公司|考试|面试|比赛|名次|决定|身份|复合|合格|得分|奖金|录取|冠军|通过|身高|确切|恋爱|联系|晚点|婚|分开|收入|一定会|明天|下周|事实|谎|失效|中奖',
 'external':r'他(已经|肯定|爱|会|想|在)|她(已经|肯定|爱|会|想|在)|对方.*(爱|想|在|会|已经)|这个人|第三者|未来|昨天|如今|昨[晚天]|明[早天晚]|下(星期|周|月|年)|当天',
 'formula':r'本卦|上卦|下卦|之卦|卦辞|原始|动爻|小牌|大牌|花色|不放回|主读|变爻|月干|日干|十神|阴阳|日主|阳爻|阴爻|时柱|交节|切换|宫制|上升|入相|校正|时支|星座|相位'
}
def clean(text):
    if not isinstance(text,str) or not text.strip() or len(text)>600:raise ValueError("请给出1至600字的一条陈述")
    return unicodedata.normalize('NFKC',text).lower()

def features(text,mode,groups=CUES):
    raw=clean(text)
    s=re.sub('[^a-z0-9\u3400-\u9fff]','',raw)
    if not s:raise ValueError("请提供可读陈述")
    out={}
    for k in mode['widths']:
        for j in range(len(s)-k+1):
            out[s[j:j+k]]=1.
    for name,rx in groups.items():
        if re.search(rx,raw):out['#'+name]=mode['cue']
    if mode.get('pairs'):
        active=sorted(k[1:] for k in out if k.startswith('#'))
        for j,key in enumerate(active):
            for n in active[j+1:]:out['+'+key+':'+n]=mode['cue']*.67
    return out

def predict(model,text):
    f=features(text,model['mode'],model['cues'])
    pairs=[(v,model['coef'][k]) for k,v in f.items() if k in model['coef']]
    mag=math.sqrt(sum(a*a for a,_ in pairs)) or 1
    z=[b+sum(a*w[j] for a,w in pairs)/mag for j,b in enumerate(model['bias'])]
    exp=[math.exp(t-max(z)) for t in z]
    return {c:a/sum(exp) for c,a in zip(model['classes'],exp)}
@lru_cache(maxsize=1)
def _model():
    return read(DATA/'release.json')


def suggest(text,model=None):
    model=model or _model()
    probs=predict(model,text)
    label=max(probs,key=probs.get)
    return dict(route=label,action=ROUTES[label],scores={k:round(v,4) for k,v in probs.items()},review=probs[label]<.7)


def related(text,cards,limit=3,*,domain=None,route_hint=None):
    """以全部卡片统计字词稀有度，再在指定体系中检索。反例只帮助定位规则。"""
    def grams(value):
        compact=re.sub(r"[^a-z0-9\u3400-\u9fff]","",unicodedata.normalize("NFKC",value).lower())
        return set(compact) | {compact[i:i+2] for i in range(len(compact)-1)}

    query=grams(clean(text))
    indexed=[]
    freq=Counter()
    for c in cards:
        title,body=grams(c["title"]),grams(c["rule"])
        samples=[grams(e["text"]) for e in c["examples"]]
        freq.update(title.union(body,*samples))
        indexed.append((c,title,body,samples))
    weights={t:(1 if len(t)==1 else 4)*math.log(1+len(cards)/freq[t])
             for t in query if freq[t]}

    def similarity(tokens):
        return sum(weights[t] for t in sorted(query & tokens))/math.sqrt(12+len(tokens))

    ranked=[]
    for c,title,body,samples in indexed:
        if domain is not None and domain!=c["domain"]:
            continue
        score=similarity(body)+.7*similarity(title)+.75*max(map(similarity,samples))
        if score<=0:
            continue
        if route_hint in ("X","M","I") and any(e["grade"]==route_hint for e in c["examples"]):
            score*=1.5
        ranked.append((score,c))
    ranked.sort(key=lambda pair:(-pair[0],pair[1]["id"]))
    return [c for score,c in ranked[:limit]]
