"""六爻纳甲。自初爻向上，按《卜筮全书》装卦，动变依《增删卜易》。

传入的日干支与月支应已按使用者的历法确定。各项关系仅为盘面标记。
出处、例盘和版本说明见 assets/najia.json，未使用朱熹按爻数取辞的规则。
"""
from __future__ import annotations

from .core import GAN, ZHI, TRI, NATURE, cycle, decode


# 《纳甲歌》给出每一卦在内、在外的起干支。阳卦顺隔一支，阴卦逆隔一支。
_START = {
    "乾": ("甲子", "壬午"), "坎": ("戊寅", "戊申"),
    "艮": ("丙辰", "丙戌"), "震": ("庚子", "庚午"),
    "巽": ("辛丑", "辛未"), "离": ("己卯", "己酉"),
    "坤": ("乙未", "癸丑"), "兑": ("丁巳", "丁亥"),
}
_PALACE_ELEMENT = dict(zip("乾坎艮震巽离坤兑", "金水土木木火土金"))
_BRANCH_ELEMENT = dict(zip(ZHI, "水土木木土火火土金金土水"))
_ELEMENTS = "木火土金水"
_KIN = ("兄弟", "子孙", "妻财", "官鬼", "父母")
_SPIRITS = ("青龙", "朱雀", "勾陈", "螣蛇", "白虎", "玄武")
_SPIRIT_START = dict(zip(GAN, (0, 0, 1, 1, 2, 3, 4, 4, 5, 5)))
_DAYS = {cycle(i): i for i in range(60)}
_STAGES = ("本宫", "一世", "二世", "三世", "四世", "五世", "游魂", "归魂")
_SEATS = (6, 1, 2, 3, 4, 5, 4, 3)
_POSITIONS = ("初爻", "二爻", "三爻", "四爻", "五爻", "上爻")


def _palaces():
    # 最低位是初爻。从纯卦依次翻初至五，游魂复翻四，归魂复翻内三爻。
    result = {}
    for num, palace in enumerate(TRI):
        bits = num | (num << 3)
        for stage, flip in enumerate((0, 1, 2, 4, 8, 16, 8, 7)):
            bits ^= flip
            result[TRI[bits & 7], TRI[bits >> 3]] = palace, stage
    return result


_PALACES = _palaces()


def _describe(info):
    lower, upper = info["lower"], info["upper"]
    palace, stage = _PALACES[lower, upper]
    seat = _SEATS[stage]
    top, bottom = NATURE[TRI.index(upper)], NATURE[TRI.index(lower)]
    name = upper + "为" + top if upper == lower else top + bottom + info["name"]
    return {
        "卦名": info["name"], "全名": name, "卦序": info["number"],
        "下卦": lower, "上卦": upper, "卦宫": palace,
        "宫五行": _PALACE_ELEMENT[palace], "宫内序": stage + 1,
        "宫位": _STAGES[stage], "世爻": seat, "应爻": (seat + 2) % 6 + 1,
    }


def _assign(trigram, index):
    """index 从 0 到 5，在内取前三爻，在外取后三爻。"""
    half, offset = divmod(index, 3)
    stem, first = _START[trigram][half]
    step = 2 if trigram in "乾坎艮震" else -2
    return stem + ZHI[(ZHI.index(first) + step * offset) % 12]


def _kin(element, reference):
    # 以宫为我：同我、我生、我克、克我、生我。
    return _KIN[(_ELEMENTS.index(element) - _ELEMENTS.index(reference)) % 5]


def _relation(branch, other):
    if other is None:
        return None
    if branch == other:
        return "同支"
    i, j = ZHI.index(branch), ZHI.index(other)
    if (i + j) % 12 == 1:
        return "六合"
    if abs(i - j) == 6:
        return "六冲"
    return "无六合六冲"


def _line(gz, reference, day, month, empty):
    branch = gz[1]
    element = _BRANCH_ELEMENT[branch]
    month_relation = _relation(branch, month)
    return {
        "干支": gz, "五行": element, "六亲": _kin(element, reference),
        "逢旬空": None if empty is None else branch in empty,
        "日支关系": _relation(branch, day), "月支关系": month_relation,
        "月破": None if month is None else month_relation == "六冲",
    }


def _change(line, new):
    # 只比较同位的动爻和变爻。没有回头生克时仍单列支间合冲。
    delta = (_ELEMENTS.index(line["五行"]) - _ELEMENTS.index(new["五行"])) % 5
    return {
        "支关系": _relation(line["干支"][1], new["干支"][1]),
        "回头生克": {1: "回头生", 2: "回头克"}.get(delta),
    }


def chart(seq, day_gz=None, month_zhi=None):
    """输入如 '979676'，日干支如 '甲子'，月支如 '寅'。未知历法项留空。

    之卦同位列展示完整纳甲。仅动爻的同位项称为变爻，六亲均以本卦宫为准。
    伏神候选仅供检索本宫首卦，不自动选定用神或判断伏神是否得出。
    """
    parsed = decode(seq)
    if day_gz is not None and (not isinstance(day_gz, str) or day_gz not in _DAYS):
        raise ValueError("日干支须为六十甲子中的一对，如甲子。不详时传入 None。")
    if month_zhi is not None and (
        not isinstance(month_zhi, str) or len(month_zhi) != 1 or month_zhi not in ZHI
    ):
        raise ValueError("月支须为一个地支，如寅。不详时传入 None。")

    base, after = _describe(parsed["base"]), _describe(parsed["changed"])
    reference = base["宫五行"]
    day = first = empty = start = None
    if day_gz is not None:
        day = day_gz[1]
        n = _DAYS[day_gz] // 10 * 10
        first = cycle(n)
        empty = cycle(n + 10)[1] + cycle(n + 11)[1]
        start = _SPIRIT_START[day_gz[0]]

    lines = []
    seats = {base["世爻"]: "世", base["应爻"]: "应"}
    for i, value in enumerate(parsed["values"]):
        side = "下卦" if i < 3 else "上卦"
        before = _line(_assign(base[side], i), reference, day, month_zhi, empty)
        new = _line(_assign(after[side], i), reference, day, month_zhi, empty)
        new["阴阳"] = "阳" if value in (6, 7) else "阴"
        moving = i + 1 in parsed["moving"]
        lines.append({
            "爻位": i + 1, "爻数": value, "阴阳": "阳" if value % 2 else "阴",
            "世应": seats.get(i + 1), "动": moving, **before,
            "六神": None if start is None else _SPIRITS[(start + i) % 6],
            "之卦同位": new, "动变": _change(before, new) if moving else None,
        })

    visible = {line["六亲"] for line in lines}
    for i, line in enumerate(lines):
        hidden = _line(_assign(base["卦宫"], i), reference, day, month_zhi, empty)
        line["伏神候选"] = hidden if hidden["六亲"] not in visible else None
    return {
        "爻序": "".join(map(str, parsed["values"])), "本卦": base, "之卦": after,
        "动爻": parsed["moving"], "日干支": day_gz, "月支": month_zhi,
        "旬首": first, "旬空": empty, "六爻": lines,
        "口径": "初爻在前。世应以本卦为主，之卦宫位单列供查。"
                "两栏六亲均依本卦宫五行，只有动爻取同位变爻。"
                "伏神候选只按本卦缺项查本宫首卦。日月仅标合冲与空破，不推旺衰、吉凶或应期。",
    }


# 关键词仅选择一种现代反思角度，不据此指定传统用神。
_LENSES = (
    (("家庭", "家务", "家人"), "父母",
     "借父母爻的庇护之象，看看家里的照料由谁承担。爻名不指定现实中的某位家人。",
     "选一件常被忽略的家务，问问平时操心的人，哪一步最希望有人接手？"),
    (("感情", "关系", "恋爱", "婚姻", "沟通"), None,
     "把世、应看作自己与对方的两个位置。",
     "先写下自己的需求，再把对方尚未说过的话改成一个可以直接问的问题。"),
    (("学业", "考试", "学习", "文书", "合同"), "父母",
     "借父母爻的文书之象核对依据。",
     "找出一条原文要求，标出已经满足的部分和仍需补齐的材料。"),
    (("工作", "事业", "求职", "职业"), "官鬼",
     "借官鬼爻看职责和约束。",
     "列出一项明确的验收要求，再问负责人哪一项工作可以暂缓。"),
    (("钱", "预算", "财", "资源"), "妻财",
     "借妻财爻盘点可用资源。",
     "把已确认的数额和预估数额分列，找出一笔还需要凭据的项目。"),
    (("合作", "团队", "同事"), "兄弟",
     "借兄弟爻看看同伴间的分工。",
     "挑一项容易重复的任务，约定谁主办、谁复核。"),
    (("创作", "休息", "减压"), "子孙",
     "借子孙爻的舒展之象看可调整的余地。",
     "先留一段不赶进度的时间，试完再记录感受。"),
)
_FOCUS = {"兄弟": "协作分工", "子孙": "放松与表达", "妻财": "可用资源",
          "官鬼": "责任与约束", "父母": "支持与凭据"}


def _label(line):
    return line["干支"] + line["五行"] + "（" + line["六亲"] + "）"


def _seat(line):
    marks = [line["六神"]]
    if line["逢旬空"]:
        marks.append("旬空")
    if line["月破"]:
        marks.append("月破")
    suffix = "".join("、" + mark for mark in marks if mark)
    return f"{line['世应']}在{_POSITIONS[line['爻位']-1]}{_label(line)}{suffix}"


def _reflection(topic, lines, seat, other):
    for keywords, kin, image, action in _LENSES:
        if any(key in topic for key in keywords):
            if kin is None:
                return image, action
            places = [_POSITIONS[i] for i, line in enumerate(lines) if line["六亲"] == kin]
            if places:
                context = f"本卦的{kin}见于{'、'.join(places)}。"
            else:
                hidden = [_POSITIONS[i] + x["干支"] for i, line in enumerate(lines)
                          if (x := line["伏神候选"]) and x["六亲"] == kin]
                context = (f"本卦未明现{kin}，查本宫首卦，{'、'.join(hidden)}可列为伏神候选。"
                           "卦中未见不代表现实中缺少相应事物。")
            return context + image, action
    own, outside = _FOCUS[seat["六亲"]], _FOCUS[other["六亲"]]
    if own == outside:
        return (f"世应同为{seat['六亲']}，可借“{own}”做一次对照。",
                "分别写下双方实际说过的要求，找出一处需要澄清的差异。")
    return (f"可借世爻想想自己的{own}，再借应爻看看外部的{outside}。",
            "各列一条已有依据的事实，挑一个仍不确定的条件先去核实。")


def interpret(result, topic="综合"):
    """凭当前排盘举证，随后给出一个可选的取象角度，不回显自由输入。"""
    if not isinstance(result, dict) or not isinstance(topic, str) or not topic.strip():
        raise ValueError("需要完整的六爻排盘和非空主题。")
    # 对可能从 JSON 恢复的盘重新验算，避免把未经核实的外部字符串写入解读。
    expected = chart(result.get("爻序"), result.get("日干支"), result.get("月支"))
    if any(key not in result or result[key] != value for key, value in expected.items()):
        raise ValueError("盘面缺项或与爻序、日月不符，请重新排盘。")
    base, after, lines = expected["本卦"], expected["之卦"], expected["六爻"]
    seat, other = lines[base["世爻"] - 1], lines[base["应爻"] - 1]
    header = f"【原盘证据】{base['全名']}属{base['卦宫']}宫（{base['宫五行']}），位次为{base['宫位']}。"
    parts = [header + _seat(seat) + "，" + _seat(other) + "。"]
    if expected["动爻"]:
        changes = []
        for position in expected["动爻"]:
            line = lines[position - 1]
            changed = line["之卦同位"]
            entry = f"{_POSITIONS[position - 1]}{_label(line)}化{_label(changed)}"
            effect = line["动变"]["回头生克"]
            if effect:
                entry += f"，{changed['五行']}{effect[-1]}{line['五行']}，称{effect}"
            changes.append(entry)
        parts.append(f"变为{after['全名']}，变爻六亲仍按{base['卦宫']}宫{base['宫五行']}排。"
                     + "。".join(changes) + "。")
    else:
        parts.append("六爻皆静，之卦与本卦相同，没有单独的变爻。")
    if expected["日干支"]:
        parts.append(f"{expected['日干支']}日属{expected['旬首']}旬，{expected['旬空']}空。")
    else:
        parts.append("未给日干支，六神、旬空和日支关系留空。")
    if expected["月支"]:
        broken = [p for p, line in zip(_POSITIONS, lines) if line["月破"]]
        parts.append(f"月支为{expected['月支']}，" +
                     (f"本卦{'、'.join(broken)}与月支相冲。" if broken else "本卦无爻与月支相冲。"))
    else:
        parts.append("未给月支，不判月破。")
    image, action = _reflection(topic, lines, seat, other)
    parts.extend(("【可能解释】" + image, "【可操作的问题】" + action))
    parts.append("以上取象仅供反思，不能据此认定他人心意或断定事件结果。")
    return "\n".join(parts)
