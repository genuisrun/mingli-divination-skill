"""解释由本次计算中可定位的条目生成。取点顺序是本册的教学选择。"""
from itertools import combinations
from .catalog import action, motifs
from .core import CANG, ZHI, GAN, god, cycle
from .charts import pillars

COLS="年月日时"
ELEMENTS="木火土金水"


def bazi(iso,longitude=None,roll=0,gender=None,as_of=None):
    data=pillars(iso,longitude,roll,gender)
    ps=data["pillars"]
    ids=[ZHI.index(p[1]) for p in ps]
    data["contacts"]=[]
    for i,j in combinations(range(4),2):
        if (ids[i]-ids[j])%12==6:kind="六冲"
        elif (ids[i]+ids[j])%12==1:kind="六合"
        else:continue
        data["contacts"].append(dict(positions=COLS[i]+COLS[j],pair=ps[i][1]+ps[j][1],kind=kind))
    day=next(i for i in range(60) if cycle(i)==ps[2])
    data["day_void"]="".join(cycle((day//10)*10+i)[1] for i in (10,11))
    if as_of is not None:
        other=pillars(as_of)
        y,m=other["pillars"][:2]
        boundary=["对照时刻"+note for note in other["notes"] if "节令" in note]
        data["period"]=dict(standard_time=other["standard_time"],year=y,month=m,notes=boundary,
          roles=[god(data["day_master"],s[0]) for s in (y,m)])
    return data


def bazi_text(d,topic):
    names=motifs()["symbols"]["十神"]
    ps=d["pillars"]
    master=d["day_master"]
    ele=ELEMENTS[GAN.index(master)//2]
    j,why={"感情":(2,"日常亲密相处"),"家庭":(0,"早年环境与家人"),"创作":(3,"后续产出"),
        "学业":(1,"学习环境"),"事业":(1,"工作环境"),"合作":(1,"共同做事的环境"),"综合":(1,"月令环境")}[topic]
    main=CANG[ZHI.index(ps[j][1])][0]
    hidden=d["hidden"][j][main]
    tag,idea=names[hidden]
    sky=d["stem_roles"][1]
    lines=["【原盘证据】年、月、日、时依次为"+"　".join(ps)+"。"
       +f"日主{master}{ele}。月干{ps[1][0]}对日主为{sky}。"
       +f"{COLS[j]}支{ps[j][1]}所藏的本气是{main}，对日主为{hidden}。"]
    links=[f"{s['positions']}两支{s['pair']}{s['kind']}" for s in d["contacts"]]
    if links:lines.append("，".join(links)+"。这里只标位置，不推定合化或事件。")
    if "luck" in d:
        x=d["luck"]
        lines.append(f"大运{x['direction']}排，约从{x['start'][:10]}起，前两步为"+"、".join(x["pillars"][:2])+"。")
    if "period" in d:
        x=d["period"]
        lines.append(f"对照时刻所在的年柱{x['year']}、月柱{x['month']}，两干分别为{x['roles'][0]}、{x['roles'][1]}。")
    lines.extend(d["notes"])
    if "period" in d:lines.extend(d["period"]["notes"])
    text=f"【可能解释】本次借{COLS[j]}支观察{why}。把{hidden}翻成日常话，可以留意“{idea}”。"
    if "period" in d:
        year=d["period"]["roles"][0]
        text+=f"再把对照年干的{year}放进来，另一个观察点是“{names[year][1]}”。" if year!=hidden else "对照年干与该处十神相同，可以用两个时期的真实记录看看这个主题有没有变化。"
    elif sky!=hidden:
        text+=f"月干{sky}又带出“{names[sky][1]}”。可以对比外界希望你怎么做，以及你愿意怎么做。"
    else:
        text+="相同十神又在月干出现。可以看看自己公开的做法和私下的选择是否一致。"
    lines.extend([text,"【可操作的问题】"+action(topic,tag)])
    return "\n".join(lines)


def yi_focus(d):
    """给出本次主读文本，三动并读时两卦平列。"""
    moves=d["moving"]
    still=[i for i in range(1,7) if i not in moves]
    n=len(moves)
    a,b=d["base"]["name"],d["changed"]["name"]
    if n==0:return [(a,0)]
    if n in (1,2):return [(a,i) for i in reversed(moves)]
    if n==3:return [(a,0),(b,0)]
    if n in (4,5):return [(b,i) for i in still]
    if a in ("乾","坤"):return [(a,7)]
    return [(b,0)]


_TOPIC_LENS = {
    "综合": "眼前能先核实的一件事",
    "学业": "下一轮学习和检验的方法",
    "事业": "工作中的职责和推进条件",
    "感情": "彼此说过的期待与各自的选择",
    "家庭": "家人之间的分工与照料",
    "合作": "双方承诺的范围和交付日期",
    "创作": "作品下一次值得尝试的修改",
}


def yi_passages(d):
    """从所读卦自身取爻名。四、五动时取的是之卦的静爻。"""
    sections = []
    for name, pos in yi_focus(d):
        if pos == 0:
            label = "卦辞"
        elif pos == 7:
            label = "用九" if name == "乾" else "用六"
        else:
            value = d["values"][pos - 1]
            yang = value in (7, 9) if name == d["base"]["name"] else value in (6, 7)
            line = "九" if yang else "六"
            label = {1: "初"+line, 6: "上"+line}.get(pos, line+"一二三四五六"[pos-1])
        sections.append({"name":name,"position":pos,"label":label,"url":motifs()["yi"][name]["url"]})
    return sections


def yi_text(d,topic):
    a,b=d["base"],d["changed"]
    sections=d.get("passages") or yi_passages(d)
    meaning=motifs()["yi"]
    raw="".join(str(x) for x in d["values"])
    move="、".join(str(x) for x in d["moving"])
    desc=f"第{move}爻动，之卦为{b['name']}" if move else "六爻都静"
    method={"coins":"三钱法模拟","yarrow":"大衍筮法模拟"}.get(d.get("method"),"按给定爻值")
    if d.get("demonstration"):
        method+="（固定种子演示）"
    output=[f"【原盘证据】{method}，从初到上 {raw}。上{a['upper']}下{a['lower']}，本卦第{a['number']}卦{a['name']}。{desc}。{d['guide']}。"]
    output.append("【取读位置】"+"、".join(p["name"]+"卦"+("的" if p["label"]=="卦辞" else "")+p["label"] for p in sections)+"。")
    output.append(f"【可能解释】结合{_TOPIC_LENS[topic]}，以下是白话解读。")
    for part in sections:
        name,k,label=part["name"],part["position"],part["label"]
        item=meaning[name]
        if k==0:
            line=f"{name}卦的卦辞可理解为{item['judgment']}。借卦象再看，{item['image']}。"
        elif k==7:
            line="乾卦用九，可以借群体各自发挥、无需人人争先来理解。" if name=="乾" else "坤卦用六，可以借长期守住一件值得做的事来理解。"
        else:
            line=f"{name}卦{label}（第{k}爻），{item['lines'][k-1]}。"
        output.append(line)
    tags=list(dict.fromkeys(meaning[p["name"]]["tag"] for p in sections))
    questions=[action(topic,tag) for tag in tags]
    if len(d["moving"])==3 and len(tags)==1:
        questions.append("从本卦到之卦，哪项条件已经改变，哪项仍需等待？")
    output.append("【可操作的问题】"+" ".join(questions))
    return "\n".join(output)


def card_label(card):
    suffix={None:"（方向未记）", True:"逆位", False:"正位"}[card["reversed"]]
    return card["card"]+suffix


def tarot_text(d,topic):
    lookup=motifs()["tarot"]
    pairs=list(zip(d["positions"],d["spread"],strict=True))
    if d.get("manual"):
        src="按手录牌面"
    else:
        src="固定种子演示" if d["demonstration"] else "本次模拟抽牌"
        src+=("，仅大牌" if d["majors_only"] else "，全副 78 张")+("，含正逆位" if d["reversals"] else "，只用正位")
    src+="，"+{"用户提供":"牌位按给定名称","仅按顺序":"未记牌位，仅按顺序","默认牌阵":"采用默认牌阵"}[d["positions_source"]]
    record="，".join(f"「{k}」是{card_label(v)}" for k,v in pairs)
    output=[f"【原盘证据】{src}。{record}。"]
    output.append(f"【可能解释】先把牌面与{_TOPIC_LENS[topic]}联系起来。")
    for pos,item in pairs:
        info=lookup[item["card"]]
        if item["reversed"] is None:
            word=f"方向未记，若正位可想想“{info['upright']}”，若逆位可想想“{info['reverse']}”"
        else:
            word=info["reverse" if item["reversed"] else "upright"]
        output.append(f"「{pos}」· {item['card']}的画面里有{info['image']}。{word}。")
    if len(pairs)>1:
        first=lookup[pairs[0][1]["card"]]["tag"]
        last=lookup[pairs[-1][1]["card"]]["tag"]
        if first==last:output.append(f"首尾都落在“{first}”，可以比较同一件事在两个位置上需要什么不同做法。")
        else:output.append(f"把首尾连起来想，从“{first}”转向“{last}”时，最需要改变哪一步？")
    # 优先读显式行动位；若没有，则把最后一张作为可选的反思起点。
    selected=next(((p,c) for p,c in pairs if any(k in p for k in ("行动","建议","下一步","可做"))),None)
    pos,card=selected or pairs[-1]
    focus=lookup[card["card"]]
    prefix=f"从「{pos}」的{card['card']}出发，"
    if card["reversed"] is True:
        prefix+=f"先想想“{focus['reverse']}”这条提醒。"
    elif card["reversed"] is None:
        prefix+="先不预设方向。"
    else:
        prefix+=f"留意这条提示——{focus['upright']}。"
    output.append("【可操作的问题】"+prefix+action(topic,focus["tag"]))
    return "\n".join(output)


def _point(chart,p):
    if p in chart["bodies"]:
        b=chart["bodies"][p]
        return b["sign"],b["degree"],b.get("house")
    value,sign=chart["ascendant" if p=="上升点" else "midheaven"]
    return sign, value%30, None


def _degree_text(degree):
    if round(degree, 3) == 30:
        return "接近 30°（尚未换座）"
    return f"{degree:.3f}°"


def astro_text(d,topic):
    vocab=motifs()["symbols"]
    points=vocab["星体"]
    order=vocab["取点"][topic]
    kind=d.get("mode","natal")
    dual=kind!="natal"
    base=d["base"] if dual else d
    other=d["other"] if dual else d
    lead,follow={"natal":("",""),"transit":("本命","行运"),"synastry":("甲盘","乙盘")}[kind]
    target=next(p for p in order if p in base["bodies"] or "ascendant" in base)
    sign,degree,h=_point(base,target)
    desc=f"{lead}{target}落{sign} {_degree_text(degree)}"+(f"，在第{h}宫" if h else "")+"。"
    output=["【原盘证据】"+desc]
    tag,idea=points[target]
    text=f"【可能解释】谈{topic}时先看{target}，把它读作“{idea}”。{sign}提供的角度是“{vocab['星座'][sign[:-1]]}”。"
    if h:text+=f"第{h}宫把话题带到{vocab['宫位'][h-1]}。"
    if "ascendant" not in base:output.append(f"{lead}没有地理位置，略去上升点、天顶和宫位。")
    if kind=="synastry" and "ascendant" not in other:output.append("乙盘未给地点，不能排乙方的角点或甲星落入乙盘的宫位。")
    def priority(hit):
        x,y=hit["pair"]
        relevant=x==target or (not dual and y==target)
        return (not relevant,not (x in order or y in order),hit["error"],x,y)
    hits=d["cross"] if dual else d["aspects"]
    if hits:
        hit=min(hits,key=priority)
        x,y=hit["pair"]
        kind_name=hit["aspect"]
        more=f"，此刻{hit['phase']}" if "phase" in hit else ""
        output.append(f"{lead}{x}与{follow}{y}成{kind_name}，夹角{hit['angle']:.4f}°，偏差{hit['error']:.4f}°{more}。")
        if dual and d["other_in_base"] is not None:
            h2=d["other_in_base"][y]
            output.append(f"{follow}{y}落在{lead}第{h2}宫。")
            text+=f"两盘相接时也能从{vocab['宫位'][h2-1]}的场景入手。"
        tag,way=vocab["相位"][kind_name]
        if x==y:
            aux=("两人如何看待" if kind=="synastry" else "不同阶段如何看待")+points[x][1]
            text+=f"同一颗星或角点相接，可以比较{aux}。{kind_name}把两个位置联系起来，提示它们{way}。"
        else:
            text+=f"从{kind_name}看，“{points[x][1]}”和“{points[y][1]}”{way}。"
    else:
        output.append(f"在{d['orb']}°容许度内没有所列的{'跨盘' if dual else ''}主要相位。")
        if dual:
            use=next(p for p in order if p in other["bodies"])
            sign2,deg2,_=_point(other,use)
            output.append(f"{follow}{use}落{sign2} {_degree_text(deg2)}。")
            text+=f"可以另外看看“{vocab['星座'][sign2[:-1]]}”这个角度。"
    output.extend([text,"【可操作的问题】"+action(topic,tag)])
    return "\n".join(output)
