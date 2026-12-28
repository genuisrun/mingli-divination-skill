"""梅花易数。两数法和年月日时法分别取数，共用一套互卦、变卦及体用推演。"""
from __future__ import annotations

from .core import HEX, NATURE, TRI, ZHI, decode, identify

XIANTIAN = "乾兑离震巽坎艮坤"
ELEMENT = dict(zip(XIANTIAN, "金金火木木水土土"))
SYMBOL = dict(zip(TRI, NATURE))
_GENERATES = dict(zip("木火土金水", "火土金水木"))
_CONTROLS = dict(zip("木土水火金", "土水火金木"))


def _bits(name):
    # core.TRI 的位序从初爻开始，与先天数的次序不同。
    code = TRI.index(name)
    return [(code >> i) & 1 for i in range(3)]


def _hex(info):
    upper, lower = info["upper"], info["lower"]
    number = info["number"]
    name = HEX[number - 1]
    full = (name + "为" + SYMBOL[upper] if upper == lower
            else SYMBOL[upper] + SYMBOL[lower] + name)
    return {"卦名": name, "卦序": number, "上卦": upper, "下卦": lower, "全名": full}


def _mutual(bits):
    # 二三四为下互，三四五为上互。三、四两爻各参与两次。
    return _hex(identify(bits[1:4] + bits[2:5]))


def _role(hexagram, position):
    name = hexagram[position]
    return {"位置": position, "卦名": name, "五行": ELEMENT[name], "象": SYMBOL[name]}


def _comparison(body, other, role):
    """同一生克方向分别用角色和五行表示，例如用克体、火克金。"""
    if body == other:
        return "比和", f"两卦同属{body}"
    for verb, rule in (("生", _GENERATES), ("克", _CONTROLS)):
        if rule[body] == other:
            return "体" + verb + role, body + verb + other
        if rule[other] == body:
            return role + verb + "体", other + verb + body
    raise ValueError("五行对应关系不完整")


def _remainder(value, divisor):
    rem = value % divisor
    return f"{value}除以{divisor}余{rem}" + ("" if rem else f"，取{divisor}")


def _make(method, inputs, top, bottom, total, start, note):
    up, down, moving = top % 8 or 8, bottom % 8 or 8, total % 6 or 6
    upper, lower = XIANTIAN[up - 1], XIANTIAN[down - 1]
    bits = _bits(lower) + _bits(upper)
    # 只复用六爻的编码和卦名，不把朱熹变占的判读规则混入梅花。
    seq = [7 if bit else 8 for bit in bits]
    seq[moving - 1] = 9 if bits[moving - 1] else 6
    pair = decode(seq)
    base, mutual, changed = _hex(pair["base"]), _mutual(bits), _hex(pair["changed"])
    body_pos, use_pos = ("上卦", "下卦") if moving <= 3 else ("下卦", "上卦")
    body, use = _role(base, body_pos), _role(base, use_pos)
    inner_body, inner_use = _role(mutual, body_pos), _role(mutual, use_pos)
    new_use = _role(changed, use_pos)
    comparisons = {
        role: _comparison(body["五行"], trigram["五行"], role)
        for role, trigram in (("用", use), ("体互", inner_body), ("用互", inner_use), ("变用", new_use))
    }
    relations = {key: value[0] for key, value in comparisons.items()}
    line = "九" if bits[moving - 1] else "六"
    line_name = {1: "初" + line, 6: "上" + line}.get(moving, line + "一二三四五六"[moving - 1])
    trace = [
        start,
        f"{_remainder(top, 8)}，上卦取{upper}。{_remainder(bottom, 8)}，下卦取{lower}。",
        f"{_remainder(total, 6)}，自下往上第{moving}爻动（{line_name}）。",
        f"本卦{base['全名']}。{use_pos}有动爻，以{use['卦名']}{use['五行']}为用，"
        f"{body_pos}静，以{body['卦名']}{body['五行']}为体。{comparisons['用'][1]}，故为{relations['用']}。",
        f"二三四爻取下互{mutual['下卦']}，三四五爻取上互{mutual['上卦']}，合成互卦“{mutual['全名']}”。"
        f"与体同侧的{inner_body['卦名']}{inner_body['五行']}为体互，"
        f"另一侧的{inner_use['卦名']}{inner_use['五行']}为用互。",
        f"{line_name}由{'阳变阴' if line == '九' else '阴变阳'}，{use_pos}从{use['卦名']}变成"
        f"{new_use['卦名']}，得变卦“{changed['全名']}”。变后的{new_use['卦名']}{new_use['五行']}"
        f"与原体{body['卦名']}{body['五行']}相较，{comparisons['变用'][1]}。",
    ]
    result = {
        "起法": method, "输入": inputs,
        "起数": {"上卦数": top, "下卦数": bottom, "取爻总数": total},
        "先天数": {"上卦": up, "下卦": down},
        "爻值": seq, "动爻": moving, "爻名": line_name,
        "本卦": base, "互卦": mutual, "变卦": changed,
        "体卦": body, "用卦": use, "体互": inner_body, "用互": inner_use, "变用": new_use,
        "体用关系": relations["用"], "五行关系": relations,
        "推演": trace, "取法说明": [note, "爻值自下而上，仅供复算。互卦取本卦中四爻，附卦名便于查表。"],
    }
    if base["卦名"] in ("乾", "坤"):
        # 《梅花易数》卷一另记“乾坤无互，互其变卦”，单列，避免改写默认口径。
        alternative = _mutual([int(v in (6, 7)) for v in seq])
        result["异法互卦"] = alternative
        trace.append(f"本例按本卦取互。若采用乾坤改取变卦中四爻的异法，互卦为“{alternative['全名']}”。")
    return result


def chart(a, b):
    """两个正整数分别定上下卦。动爻取两个原数之和，不加时。"""
    if any(type(value) is not int or value < 1 for value in (a, b)):
        raise ValueError("报数须给出两个正整数")
    return _make(
        "两数报数法", {"第一数": a, "第二数": b}, a, b, a + b,
        f"报数{a}、{b}，取爻用原数之和{a}＋{b}＝{a + b}，不加时数。",
        "本法约定前数取上、后数取下。另有加时取爻的算法，不可混算。",
    )


def calendar(year_zhi, month, day, hour_zhi, *, leap=False):
    """普通农历月，年支和时支用单个汉字。仅凭年支不能核验具体年历。"""
    if leap is not False or type(month) is not int or not 1 <= month <= 12:
        raise ValueError("只收农历普通月1至12，闰月取数有异，不自动折算")
    if type(day) is not int or not 1 <= day <= 30:
        raise ValueError("农历日须为1至30的整数，请另核实大小月")
    for label, branch in (("年支", year_zhi), ("时支", hour_zhi)):
        if not isinstance(branch, str) or len(branch) != 1 or branch not in ZHI:
            raise ValueError(f"{label}须为子至亥的单个地支")
    year, hour = ZHI.index(year_zhi) + 1, ZHI.index(hour_zhi) + 1
    subtotal = year + month + day
    total = subtotal + hour
    return _make(
        "年月日时法", {"年支": year_zhi, "月": month, "日": day, "时支": hour_zhi},
        subtotal, total, total,
        f"农历{year_zhi}年取{year}，加{month}月、{day}日得{subtotal}。"
        f"{hour_zhi}时取{hour}，合计{total}，此数同时定下卦和动爻。",
        "只收农历普通月，闰月不自动折算。请先核实年支、大小月和跨日口径。",
    )


# 以下是现代类比和反思问题，按题意、体用方向与变后的卦象选用。
_LENS = {
    "用生体": "留意已有的支持", "体生用": "衡量自己要投入多少",
    "体克用": "辨认能调整的部分", "用克体": "核实眼前的限制", "比和": "检验看似一致的地方",
}
_IMAGES = {
    "乾": "天空开阔，不妨多列一个备选方案", "兑": "泽能汇水，不妨听听不同的说法",
    "离": "火能照明，不妨把模糊之处写清楚", "震": "雷声唤人行动，不妨先试一小步",
    "巽": "风能穿过细隙，不妨分几次调整", "坎": "水流会遇到阻碍，不妨先找出难处",
    "艮": "山让人想到界限，不妨先定个暂停条件", "坤": "大地承载万物，不妨盘点可用的时间和人手",
}
_TOPICS = {
    "综合": ("自己能安排的精力", "正在考虑的事", {
        "用生体": "哪项现成条件能省下一步？今天可以怎样核实它确实可用？",
        "体生用": "如果再投入一小时，哪件原定的事要往后挪？",
        "体克用": "把范围缩小一半，最值得保留的那一步是什么？",
        "用克体": "把最担心的限制写下来，哪条已有证据，哪条还需要核实？",
        "比和": "把预期和实际做法各写一句，两者在哪个细节上还没对齐？",
    }),
    "学业": ("已掌握的知识", "下一轮练习", {
        "用生体": "最近哪道例题最有帮助？合上讲义还能独立复述关键一步吗？",
        "体生用": "下一次练习愿意用多长时间？到点时怎样判断是否值得再练？",
        "体克用": "能否把难题拆开，先独立完成其中最有把握的小问？",
        "用克体": "最近三道错题最先卡在哪一步？哪一处可以带去问老师？",
        "比和": "换一道同型题，不看答案时还能独立走完哪几步？",
    }),
    "事业": ("可调动的经验和时间", "眼前的工作要求", {
        "用生体": "项目中哪份现成材料能节省工时？谁可以确认它仍然适用？",
        "体生用": "若接下这项工作，本周哪项交付需要重新约定时间？",
        "体克用": "哪项要求还可以协商？带一版缩小范围的方案去谈是否可行？",
        "用克体": "截止日期、预算和人手中，哪项限制已确认，哪项还能争取？",
        "比和": "你和负责人说的“完成”是否指同一件事？能否拿样稿逐条核对？",
    }),
    "感情": ("自己的感受和边界", "双方的互动", {
        "用生体": "对方哪次具体举动让你感到被照顾？愿意说出那件小事吗？",
        "体生用": "最近一次主动付出时，哪些是你愿意做的，哪些期待还没说出口？",
        "体克用": "你可以怎样表达一项需要，同时给对方保留拒绝的空间？",
        "用克体": "哪句话是对方原话，哪部分是你的猜测？能否先问对方是否愿意聊？",
        "比和": "你们说的“多见面”各指什么频率？愿意各说一个舒服的安排吗？",
    }),
    "合作": ("自己承诺的部分", "团队的协作安排", {
        "用生体": "哪位伙伴已经明确答应提供帮助？交接时间和方式确认了吗？",
        "体生用": "你正在额外承担哪项任务？能否把所需工时告诉伙伴再商量分工？",
        "体克用": "下次交接前，你能先做一份什么样的样例供双方核对？",
        "用克体": "卡住交接的是材料、权限还是时间？哪位伙伴能确认下一步？",
        "比和": "各写一句验收标准再交换，哪些词看起来相同却有不同理解？",
    }),
    "家庭": ("自己的生活节奏", "家里的共同安排", {
        "用生体": "家里哪项安排确实减轻了你的负担？想怎样说声谢谢？",
        "体生用": "这周哪项家务最占时间？愿意请家人一起商量轮换吗？",
        "体克用": "有没有一件家务可以先调整做法，试一周后再问家人的感受？",
        "用克体": "哪项家庭安排挤占了休息时间？可以提出一个什么替代时段？",
        "比和": "大家说的“周末有空”分别是哪几个小时？能把日程放在一起看吗？",
    }),
    "创作": ("想表达的内容", "手上的作品", {
        "用生体": "翻看旧稿时，哪一段最能帮你找回这次想表达的感觉？",
        "体生用": "再改一轮最想解决哪个问题？到什么程度可以先停笔？",
        "体克用": "复制一份草稿删去旁枝，核心意思会不会更清楚？",
        "用克体": "篇幅、工具和时间里，哪一项最妨碍表达？能否先试一个小样？",
        "比和": "把草稿给一位读者看，读者记住的细节和你的用意一致吗？",
    }),
}


def _verify(result):
    """允许 JSON 往返和附加展示字段，但只解读能从输入复算的内容。"""
    if not isinstance(result, dict) or not isinstance(result.get("输入"), dict):
        raise ValueError("请传入完整的梅花易数起卦结果")
    inputs = result["输入"]
    if result.get("起法") == "两数报数法":
        expected = chart(inputs.get("第一数"), inputs.get("第二数"))
    elif result.get("起法") == "年月日时法":
        expected = calendar(inputs.get("年支"), inputs.get("月"), inputs.get("日"), inputs.get("时支"))
    else:
        raise ValueError("无法辨识起卦方法")
    if any(result.get(key) != value for key, value in expected.items()):
        raise ValueError("起卦结果与原始输入不符，请重新起卦")
    return expected


def interpret(result, topic="综合"):
    """先展示可复算的步骤，再按主题给出可选择、可核实的类比。"""
    data = _verify(result)
    if not isinstance(topic, str) or topic not in _TOPICS:
        topic = "综合"
    body, use, questions = _TOPICS[topic]
    relation = data["体用关系"]
    changed = data["变用"]["卦名"]
    context = "综合来看" if topic == "综合" else f"谈{topic}时"
    trace = data["推演"]
    return "\n".join([
        "【原盘证据】"+"".join(trace[:3]), *trace[3:],
        f"【可能解释】{context}，可以把体比作{body}，把用比作{use}。借“{relation}”{_LENS[relation]}。"
        f"再看变后的{changed}象，{_IMAGES[changed]}。",
        "【可操作的问题】"+questions[relation],
        "以上取象只供反思，实际情况要靠记录、观察或当事人的回答来确认。",
    ])
