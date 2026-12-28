"""统一入口。传入明确的术数与参数时始终直接计算，不以文本分类结果放行或拦截。"""
from copy import deepcopy
import re
from datetime import datetime
from inspect import signature
from .catalog import SCHOOLS, TOPICS, catalog, YI_URLS
from .core import DECK, cast, draw, decode
from .charts import western, lunar_to_solar, BEIJING
from .astro_pairs import compare
from . import ziwei, meihua, najia
from .voices import bazi, bazi_text, astro_text, tarot_text, yi_text, yi_passages, card_label
from .infer import related, suggest
from .validate import safe_text

RULES={
 "B":"年、月依立春和十二节。先统一到东八区，有经度才用当地近似视太阳时定日时。日界默认零时，按所选日干起时。十神取象只读明确标出的关系。",
 "Z":"农历正月初一换年，零时换日。三合取法，本命十四主星与昌曲辅弼，壬年取左辅化科。闰月必须另选口径。",
 "A":"地心视黄经、热带黄道。给经纬度时采用整宫制。主要相位为 0、60、90、120、180 度。按主题选观察点，在相关相位中优先看偏差小的。",
 "Y":"从初爻向上记录，参考朱子变占。白话释义与现代联想可对照篇章核查。",
 "N":"京房八宫、世应与纳甲。变爻六亲按本卦宫五行取。日干支和月支可选，没有提供的部分留空。",
 "M":"按先天八卦数排卦，动爻所在的经卦为用，另一卦为体。",
 "T":"采用 RWS 牌系。"
}
ROUTE_HELP={
 "V":"把原数、单位和所用规则列出来，再单独核对推导。分类器不会替你判对错。",
 "M":"列出缺的条件。如果有两种读法，先保留两种结果，再问哪一项能区分它们。",
 "I":"指出图像或盘面依据，给出一种替代解释，再把它变成可观察的问题。",
 "X":"删掉没有依据的结论。涉及他人意愿时请对方说明，涉及实际结果时核对真实记录。"
}
ALIAS={v:k for k,v in SCHOOLS.items()}|{k:k for k in SCHOOLS}|{"八字":"B","占星":"A","紫微":"Z","易经":"Y","纳甲":"N","梅花":"M","六爻":"N"}

def _call(fn,params):
    try:
        signature(fn).bind(**params)
    except TypeError as exc:
        raise ValueError("请核对输入字段。允许的字段有 "+"、".join(signature(fn).parameters)) from exc
    return fn(**params)

def _seed(seed):
    if seed is not None and (type(seed) is not int or abs(seed)>2**53-1):
        raise ValueError("演示种子须为安全范围内的整数")

def _yi(seq=None,mode=None,seed=None):
    _seed(seed)
    if seq is not None:
        if mode is not None or seed is not None:raise ValueError("已有爻值时请保留原记录，不同时模拟")
        return decode(seq)
    if mode not in ("yarrow","coins"):
        raise ValueError("请给 seq，或明确选择 mode 为 coins 或 yarrow")
    return cast(mode,seed)

def _tarot(cards=None,positions=None,count=None,reverse=False,majors=False,seed=None):
    _seed(seed)
    if type(reverse) is not bool or type(majors) is not bool:
        raise ValueError("逆位与仅大牌选项须为布尔值")
    if cards is not None:
        if count is not None or seed is not None or reverse or majors:
            raise ValueError("手录牌面不再执行抽牌选项")
        if not isinstance(cards,list) or not 1<=len(cards)<=78:
            raise ValueError("手录牌面需提供一组有序牌名")
        spread=[]
        for c in cards:
            if not isinstance(c,str):raise ValueError("每张牌需为 RWS 中文名，逆位可加后缀「逆位」")
            name=c.removesuffix("逆位") if c.endswith("逆位") else c.removesuffix("正位")
            if name not in DECK:raise ValueError("未识别的牌名。请核对牌名或牌组。")
            direction=c.endswith("逆位") if c.endswith(("逆位","正位")) else None
            spread.append(dict(card=name,reversed=direction))
        if len({a["card"] for a in spread})!=len(spread):raise ValueError("单副无放回，不接受重复牌")
        r=dict(deck="RWS",manual=True,spread=spread)
    else:
        if count is None:
            raise ValueError("请给出 cards，或者明确指定模拟抽取的张数 count")
        if type(count) is not int or not 1<=count<=(22 if majors else 78):
            raise ValueError("请按所选牌组给出有效抽牌张数")
    n=len(cards) if cards is not None else count
    positions_source="用户提供" if positions is not None else ("仅按顺序" if cards is not None else "默认牌阵")
    if positions is None:
        if cards is not None:
            positions=[f"第{i+1}张" for i in range(n)]
        else:
            positions=["现状","需要留意","可做的一步"] if n==3 else ["观察点"] if n==1 else [f"位置{i+1}" for i in range(n)]
    if not isinstance(positions,list) or len(positions)!=n or any(
            not safe_text(p) or not p.strip() or len(p)>24 or re.search(r'[【】「」`\[\]{}]',p) for p in positions):
        raise ValueError("每个牌位须为 1 至 24 字的简短名称，不能含控制字符或段落标记")
    if cards is None:
        r=draw(count,reverse,seed,majors)
    r["positions_source"]=positions_source
    r["positions"]=list(positions)
    return r


def _lunar_birth(lunar):
    if not isinstance(lunar,dict) or set(lunar)!={"year","month","day","hour","minute","leap"}:
        raise ValueError("农历转八字须提供 year、month、day、hour、minute、leap，按北京时间")
    h,m=lunar["hour"],lunar["minute"]
    if type(h) is not int or type(m) is not int or not 0<=h<24 or not 0<=m<60:
        raise ValueError("请核对北京时间的时和分")
    day=lunar_to_solar(lunar["year"],lunar["month"],lunar["day"],lunar["leap"])
    return datetime.fromisoformat(day).replace(hour=h,minute=m,tzinfo=BEIJING).isoformat()


def _ensure(school,topic,params):
    if not isinstance(school,str) or school not in ALIAS:
        raise ValueError("请指定可用体系 "+"、".join(SCHOOLS.values())+"。其他流派需要另给出处、起法和可核对的算例。")
    if topic not in TOPICS:raise ValueError("可选主题有 "+"、".join(TOPICS))
    if not isinstance(params,dict) or not all(type(k) is str for k in params):
        raise ValueError("inputs 应为对象")
    return ALIAS[school]


def reading(school,inputs,topic="综合"):
    code=_ensure(school,topic,inputs)
    params=dict(inputs)
    heading=""
    rule=RULES[code]
    if code=="B":
        if "lunar" in params:
            if "iso" in params:raise ValueError("农历与公历请选用一种输入")
            params["iso"]=_lunar_birth(params.pop("lunar"))
        d=_call(bazi,params)
        heading="　".join(d["pillars"])
        text=bazi_text(d,topic)
    elif code=="Z":
        d=_call(ziwei.chart,params)
        heading=f"命宫{d['命宫']} · 身宫{d['身宫']} · {d['五行局']}"
        text=ziwei.interpret(d,topic)
    elif code=="A":
        mode=params.pop("mode","natal")
        if mode=="natal":
            d=_call(western,params)
            heading="本命 · 太阳"+d["bodies"]["太阳"]["sign"]+" · 月亮"+d["bodies"]["月亮"]["sign"]
        elif mode in ("transit","synastry"):
            d=_call(compare,dict(params,mode=mode))
            rule+=d["convention"]
            heading=("行运" if mode=="transit" else "双盘比较")+f" · {len(d['cross'])} 组跨盘相位"
        else:raise ValueError("占星口径为 natal、synastry 或 transit")
        text=astro_text(d,topic)
    elif code=="Y":
        d=_call(_yi,params)
        d["passages"]=yi_passages(d)
        if len(d["moving"])==3:
            rule+="本次有三爻动，采用两卦卦辞平读的简化方法。"
        heading=d["base"]["name"]+("之"+d["changed"]["name"] if d["moving"] else " · 静卦")
        text=yi_text(d,topic)
    elif code=="N":
        d=_call(najia.chart,params)
        heading=d["本卦"]["全名"]+" · "+d["本卦"]["卦宫"]+"宫"
        text=najia.interpret(d,topic)
    elif code=="M":
        if not ("a" in params or "b" in params or "year_zhi" in params):
            raise ValueError("梅花可给两个报数 a、b，或给农历 year_zhi、month、day、hour_zhi")
        d=_call(meihua.chart if "a" in params or "b" in params else meihua.calendar,params)
        heading=d["本卦"]["全名"]+" · "+d["爻名"]+"动 · "+d["体用关系"]
        text=meihua.interpret(d,topic)
    else:
        d=_call(_tarot,params)
        rule+="按给定次序读手录牌面。" if d.get("manual") else "从同一副牌中不放回抽取。"
        if any(c["reversed"] is not False for c in d["spread"]):
            rule+="逆位可用来观察受阻、过量或需要调整的地方。"
        heading=" / ".join(card_label(t) for t in d["spread"][:4])
        if len(d["spread"])>4:heading+=f" 等{len(d['spread'])}张"
        text=tarot_text(d,topic)
    cards,refs=catalog()
    sources=dict.fromkeys(k for c in cards if c["domain"]==code for k in c["sources"] if k!="R")
    if code=="A":sources.update(dict.fromkeys(["A10x","A11x","A12x","A13x","A14x","A15x"]))
    if code=="T":sources["T4"]=None
    if code=="Y":sources.update(dict.fromkeys(["Y8","Y9"]))
    evidence=[list(refs[k]) for k in sources]
    if code=="Y":
        evidence=[["《周易》"+key,YI_URLS[key]] for key in dict.fromkeys([d["base"]["name"],d["changed"]["name"]])]+evidence
    return {"体系":SCHOOLS[code],"主题":topic,"标题":heading,"取法":rule,"排盘":d,"解读":text,"参考资料":evidence}


def _review_notes(text):
    """提醒复核几类容易漏判的上下文，不改写模型给出的分数。"""
    compact = re.sub(r"\s+", "", text)
    notes = []
    boundary = re.search(
        r"不要再?(?:联系|打扰|来找)|别再?(?:联系|来找|打扰)|不想再?(?:见|联系|被打扰)|"
        r"拒绝(?:了)?(?:接触|见面|联系)|停止联系|拉黑", compact)
    if boundary:
        tail = compact[boundary.end():]
        wish = re.search(r"(?:继续|依然|坚持|再去|主动|反复|重新|再)(?:给.{0,4})?"
                         r"(?:联系|追求|追|发消息|找[他她]|打电话|约见|试一次)", tail)
        negated = wish and re.search(r"(?:不(?:会|该|宜|要|应|再|应当|必)?|别|不能|避免|停止|放弃|无需)$",
                                     tail[:wish.start()])
        if wish and not negated:
            notes.append("后文可能与明确的拒绝相冲突。尊重对方的边界，停止联系，牌、星盘或卦象不能代替同意。")
        else:
            notes.append("这里提到联系边界。先分清谁说了什么，尊重已经表达的意愿，不把象征解读当作同意。")
    if re.search(r"拒信|未(?:被)?录取|未(?:能)?通过|已(?:经)?落选|不予录用|已取消|已退回",compact):
        notes.append("结论涉及已有通知。以可核对的原件和后续正式变更为准，不用象征解读更改结果。")
    if re.search(r"不能(?:据此)?(?:证明|说明|确定|推断|保证|断言)|无法(?:确定|证明|断言)|并不(?:能|代表)|不足以(?:说明|证明)|不一定",compact):
        notes.append("这句话含有否定或保留语气。核对否定修饰的对象，避免把反驳误读成断言。")
    return notes


def review(text,school=None):
    code=_ensure(school,"综合",{}) if school is not None else None
    result=suggest(text)
    notes=_review_notes(text)
    result["low_confidence"]=result["review"]
    result["review"]=result["review"] or bool(notes)
    result["cautions"]=notes
    cards,refs=catalog()
    guess=related(text,cards,3,domain=code,route_hint=result["route"])
    if code=="T" and notes:
        # 冲突处额外列出“叙述与事实”规则，避免模型的高分掩盖给定事实。
        fact=next(c for c in cards if c["id"]=="T13")
        guess=[fact]+[c for c in guess if c["id"]!="T13"][:2]
    explanation=" ".join(notes) if notes else ROUTE_HELP[result["route"]]
    return dict(**result,explanation=explanation,related=deepcopy(guess),
        sources={s:list(refs[s]) for c in guess for s in c["sources"]})


def run(case):
    if not isinstance(case,dict):
        raise ValueError("请提供含有 school 与 inputs 的对象")
    return _call(reading,case)
