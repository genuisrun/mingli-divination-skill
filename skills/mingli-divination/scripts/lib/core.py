"""可复查的小计算，不把象征解释写进数值。"""
from __future__ import annotations
from pathlib import Path
import json, math, random, secrets

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "assets"
DOMAINS = dict(B="子平八字", A="西洋占星", Y="周易", T="塔罗")
GRADES = dict(F="规则相符", E="规则错误", M="条件不全", I="象征解读", X="过度推断")
ROUTES = dict(V="核对规则", M="先补条件", I="有界取象", X="撤回强断")
def route(c):
    if c not in GRADES:
        raise ValueError(c)
    return 'V' if c in ('E','F') else c

def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))
def rows(p):
    return [json.loads(s) for s in Path(p).read_text(encoding="utf-8").splitlines() if s.strip()]
def dump(path, obj, lines=False):
    path=Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    options=dict(ensure_ascii=False,allow_nan=False)
    s="".join(json.dumps(row,**options)+"\n" for row in obj) if lines else json.dumps(obj,indent=2,**options)+"\n"
    path.write_text(s, encoding="utf-8", newline="\n")
def num(x):
    if type(x) is int and x.bit_length()>1023:
        raise ValueError("数值超过支持范围")
    if type(x) not in (int,float) or not math.isfinite(x):
        raise ValueError("只接受有限实数")
    return x

GAN="甲乙丙丁戊己庚辛壬癸"
ZHI="子丑寅卯辰巳午未申酉戌亥"
CANG=("癸","己癸辛","甲丙戊","乙","戊乙癸","丙戊庚","丁己","己丁乙","庚壬戊","辛","戊辛丁","壬甲")
GODS=(("比肩","劫财"),("食神","伤官"),("偏财","正财"),("七杀","正官"),("偏印","正印"))
def idx(text,x):
    if not isinstance(x,str) or len(x)!=1 or x not in text: raise ValueError("干支需为合法单字")
    return text.index(x)
def cycle(n):
    if type(n) is not int: raise ValueError("干支序号应为整数")
    return GAN[n%10]+ZHI[n%12]
def month_stem(year_gan, branch):
    return GAN[(idx(GAN,year_gan)*2+2+(idx(ZHI,branch)-2)%12)%10]+branch
def hour_stem(day_gan, h, m=0):
    if type(h) is not int or type(m) is not int or not 0<=h<24 or not 0<=m<60: raise ValueError("无效钟表时间")
    n=((h+1)//2)%12
    return GAN[(idx(GAN,day_gan)*2+n)%10]+ZHI[n]
def god(day,other):
    a,b=idx(GAN,day),idx(GAN,other)
    return GODS[(b//2-a//2)%5][(a-b)%2]

SIGNS="白羊 金牛 双子 巨蟹 狮子 处女 天秤 天蝎 射手 摩羯 水瓶 双鱼".split()
ASPECTS={0:"合相",60:"六分相",90:"四分相",120:"三分相",180:"对冲"}
def zodiac(n):
    x=num(n)%360
    if x>=360:x=math.nextafter(360.,0.)
    return SIGNS[int(x//30)]+"座",x%30
def signed_arc(a,b):
    """最短有向角距。对跖点的方向没有唯一解。"""
    diff=(num(b)%360-num(a)%360+180)%360-180
    return None if abs(diff)==180 else diff
def short(a,b):
    arc=signed_arc(a,b)
    return 180 if arc is None else abs(arc)
def aspect(a,b,orb=3):
    if not 0<=num(orb)<15: raise ValueError("为避免两个相位重叠，本例容许度取 0 至不足 15 度")
    sep=short(a,b)
    err=min(abs(t-sep) for t in ASPECTS)
    nearest=[t for t in ASPECTS if abs(abs(t-sep)-err)<=1e-12]
    target=nearest[0] if len(nearest)==1 else None
    return dict(angle=round(sep,9),aspect=ASPECTS[target] if target is not None and err<=orb+1e-12 else None,
                nearest=target,tied_nearest=nearest if target is None else [],error=round(err,9),orb=orb)

# 卦序，行按上卦、列按下卦。三位码最低位是最下面一爻。
TRI="坤震坎兑艮离巽乾"
NATURE="地雷水泽山火风天"
HEX="乾 坤 屯 蒙 需 讼 师 比 小畜 履 泰 否 同人 大有 谦 豫 随 蛊 临 观 噬嗑 贲 剥 复 无妄 大畜 颐 大过 坎 离 咸 恒 遁 大壮 晋 明夷 家人 睽 蹇 解 损 益 夬 姤 萃 升 困 井 革 鼎 震 艮 渐 归妹 丰 旅 巽 兑 涣 节 中孚 小过 既济 未济".split()
GRID=((2,24,7,19,15,36,46,11),(16,51,40,54,62,55,32,34),
 (8,3,29,60,39,63,48,5),(45,17,47,58,31,49,28,43),
 (23,27,4,41,52,22,18,26),(35,21,64,38,56,30,50,14),
 (20,42,59,61,53,37,57,9),(12,25,6,10,33,13,44,1))
def identify(bits):
    low,high=[sum(bits[j+i]*(2**i) for i in range(3)) for j in (0,3)]
    k=GRID[high][low]
    return dict(number=k,name=HEX[k-1],upper=TRI[high],lower=TRI[low])
def decode(seq):
    if isinstance(seq,str):
        if len(seq)!=6 or any(t not in '6789' for t in seq): raise ValueError("初爻在前，输入六个6到9的数字")
        seq=list(map(int,seq))
    if not isinstance(seq,(list,tuple)) or len(seq)!=6 or any(type(v)!=int or v not in (6,7,8,9) for v in seq):
        raise ValueError("初爻在前，需要六个6至9的整数")
    changes=[i+1 for i,x in enumerate(seq) if x in (6,9)]
    stay=[i+1 for i,x in enumerate(seq) if x in (7,8)]
    base=identify([v%2 for v in seq])
    after=identify([int(v in (6,7)) for v in seq])
    k=len(changes)
    if k==0: rule="取本卦卦辞"
    elif k==1: rule=f"读本卦第{changes[0]}爻"
    elif k==2: rule=f"读本卦两动爻，主第{max(changes)}爻"
    elif k==3: rule="合读本卦和之卦卦辞"
    elif k==4: rule=f"读之卦两静爻，主第{min(stay)}爻"
    elif k==5: rule=f"读之卦第{stay[0]}爻"
    else: rule={1:"乾卦用九",2:"坤卦用六"}.get(base['number'],"取之卦卦辞")
    return dict(values=list(seq),base=base,changed=after,moving=changes,guide=rule)
def cast(mode,seed=None):
    # 离散余数等权的大衍模拟，保留每变左右和移除总数。
    if mode not in ('yarrow','coins'): raise ValueError(mode)
    rng=random.Random(seed) if seed is not None else secrets.SystemRandom()
    out,trace=[],[]
    for _ in range(6):
        if mode=='coins':
            coins=rng.choices((2,3),k=3)
            out.append(sum(coins));trace.append(coins)
        else:
            n,steps=49,[]
            for _ in range(3):
                left=5+rng.randrange(4*((n-9)//4))
                right=n-left
                removed=1+(left%4 or 4)+((right-1)%4 or 4)
                steps.append([left,right,removed])
                n-=removed
            out.append(n//4);trace.append(steps)
    return dict(method=mode,demonstration=seed is not None,trace=trace,**decode(out))
MAJORS="愚人 魔术师 女祭司 皇后 皇帝 教皇 恋人 战车 力量 隐者 命运之轮 正义 倒吊人 死神 节制 恶魔 高塔 星星 月亮 太阳 审判 世界".split()
SUITS="权杖 圣杯 宝剑 星币".split()
RANKS="王牌 二 三 四 五 六 七 八 九 十 侍从 骑士 王后 国王".split()
DECK=MAJORS+[s+r for s in SUITS for r in RANKS]
def draw(count=3,reverse=False,seed=None,majors=False):
    if type(reverse) is not bool or type(majors) is not bool:
        raise ValueError("逆位和仅大牌选项须为布尔值")
    deck=MAJORS if majors else DECK
    if type(count) is not int or not 1<=count<=len(deck): raise ValueError("张数超过单副范围或为零")
    rng=random.Random(seed) if seed is not None else secrets.SystemRandom()
    result=rng.sample(deck,count)
    return dict(deck="RWS",majors_only=majors,demonstration=seed is not None,reversals=reverse,
                spread=[{"card":c,"reversed":reverse and bool(rng.randrange(2))} for c in result])
