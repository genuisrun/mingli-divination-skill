"""合并只读知识卡，隔离原先四领域训练语料及三个迁移领域。"""
from functools import lru_cache
from urllib.parse import urlsplit
from .core import DATA, DECK, HEX, SIGNS, GRADES, read, rows
from .validate import require, safe_text

SCHOOLS = dict(B="子平八字",Z="紫微斗数",A="西洋占星",Y="周易",N="六爻纳甲",M="梅花易数",T="塔罗")
NEW = {"Z":"ziwei", "N":"najia", "M":"meihua"}
TOPICS = ("综合","学业","事业","感情","合作","家庭","创作")
TAGS = ("启动","节奏","核实","协作","边界","修复","积累","表达")
PAGES = ("乾 坤 屯 蒙 需 訟 師 比 小畜 履 泰 否 同人 大有 謙 豫 隨 蠱 臨 觀 噬嗑 賁 剝 復 无妄 大畜 頤 大過 坎 離 "
         "咸 恒 遯 大壯 晉 明夷 家人 睽 蹇 解 損 益 夬 姤 萃 升 困 井 革 鼎 震 艮 漸 歸妹 豐 旅 巽 兌 渙 節 中孚 小過 既濟 未濟").split()
YI_URLS=dict(zip(HEX,["https://zh.wikisource.org/wiki/周易/"+p for p in PAGES],strict=True))

def split_file(name,n):
    table=[]
    for raw in (DATA/(name+".psv")).read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        items=raw.split("|")
        require(len(items)==n and all(safe_text(s) for s in items),name+" 每一列均须为有效文本")
        table.append(items)
    return table

@lru_cache(maxsize=1)
def catalog():
    refs=read(DATA/"sources.json")
    sources=[read(DATA/"extra_sources.json")]
    cards=rows(DATA/"cards.jsonl")
    for code,name in NEW.items():
        section=read(DATA/(name+".json"))
        require(section["name"]==SCHOOLS[code],"专题名称不符")
        sources.append(section["sources"])
        cards.extend(section["cards"])
    for part in sources:
        require(not set(part).intersection(refs),"来源编号冲突")
        refs.update(part)
    for key,(title,url) in refs.items():
        require(safe_text(title),"标题无效")
        if key=="R" and url is None:
            continue
        address=urlsplit(url)
        require(address.scheme=="https" and address.hostname and not address.username and not address.password and not any(c in url for c in '\r\n<>"\\'),"来源链接无效")
    seen=set()
    for c in cards:
        d=c["domain"]
        require(set(c)=={"id","domain","title","rule","examples","sources"} and d in SCHOOLS and c["id"].startswith(d)
            and len(c["id"])==3 and c["id"][1:].isdigit() and c["id"] not in seen, "卡片标识冲突")
        require(safe_text(c["title"]) and safe_text(c["rule"]) and c["sources"] and set(c["sources"])<=set(refs),c["id"]+" 来源或规则错误")
        require(len(c["examples"])==2 and all(safe_text(e["text"]) and e["grade"] in GRADES for e in c["examples"]),c["id"]+" 样例错误")
        seen.add(c["id"])
    cards.sort(key=lambda c:(list(SCHOOLS).index(c["domain"]),c["id"]))
    return cards,refs


@lru_cache(maxsize=1)
def motifs():
    yi=split_file("yi_motifs",9)
    judgments=split_file("yi_judgments",2)
    require([row[0] for row in judgments]==HEX,"卦辞白话释义未按序覆盖")
    summaries=dict(judgments)
    tarot=split_file("tarot_motifs",5)
    table=split_file("actions",8)
    symbols=read(DATA/"symbols.json")
    require([r[0] for r in yi]==HEX and [r[0] for r in tarot]==DECK,"卦或牌未按序覆盖")
    require(tuple(table[0][1:])==TOPICS and tuple(a[0] for a in table[1:])==TAGS,"问题或取象缺项")
    require(all(r[1] in TAGS for r in yi+tarot),"取象类型不存在")
    require(list(symbols["星座"])==SIGNS and len(symbols["宫位"])==12 and set(symbols["取点"])==set(TOPICS),"占星词表有缺项")
    return dict(yi={n:dict(tag=t,image=img,judgment=summaries[n],lines=l,url=YI_URLS[n]) for n,t,img,*l in yi},
        tarot={n:dict(tag=t,image=img,upright=u,reverse=r) for n,t,img,u,r in tarot},
        prompts={tag:dict(zip(TOPICS,items,strict=True)) for tag,*items in table[1:]},
        symbols=symbols)

def action(topic,tag):
    return motifs()["prompts"][tag][topic]
