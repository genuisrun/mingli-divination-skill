"""紫微斗数本命盘。输入已经确认的中国农历年月日和当地钟表小时。

三合盘的安星框架参照《紫微斗数全书》卷二，生年四化取 iztro 通行表
（壬年左辅化科）。正月初一换年，零时换日，23 时算原日子时。
只排十四主星和昌曲辅弼，不排星曜亮度、飞化、大小限或流年。
闰月须显式给出 same（同月）、next（下月）或 split（十五分界）。
选法仅影响用月安星，年干与生日沿用原始农历记录。出处见 assets/ziwei.json。
"""
from __future__ import annotations

from functools import lru_cache

from .core import DATA, ZHI, cycle, month_stem, read


# 地支始终以子为零。十二宫从命宫起逆排，交友宫即传统仆役宫。
_HOUSES = "命宫 兄弟宫 夫妻宫 子女宫 财帛宫 疾厄宫 迁移宫 交友宫 官禄宫 田宅宫 福德宫 父母宫".split()
_NAYIN = (
    "海中金 炉中火 大林木 路旁土 剑锋金 山头火 涧下水 城头土 白蜡金 杨柳木 "
    "泉中水 屋上土 霹雳火 松柏木 长流水 沙中金 山下火 平地木 壁上土 金箔金 "
    "覆灯火 天河水 大驿土 钗钏金 桑柘木 大溪水 沙中土 天上火 石榴木 大海水"
).split()
_SOUND = {cycle(i): _NAYIN[i // 2] for i in range(60)}
_BUREAU = {"水": 2, "木": 3, "金": 4, "土": 5, "火": 6}
_ZIWEI = {"紫微": 0, "天机": -1, "太阳": -3, "武曲": -4, "天同": -5, "廉贞": -8}
_TIANFU = {"天府": 0, "太阴": 1, "贪狼": 2, "巨门": 3, "天相": 4, "天梁": 5, "七杀": 6, "破军": 10}
_CHANGES = {
    "甲": ("廉贞", "破军", "武曲", "太阳"),
    "乙": ("天机", "天梁", "紫微", "太阴"),
    "丙": ("天同", "天机", "文昌", "廉贞"),
    "丁": ("太阴", "天同", "天机", "巨门"),
    "戊": ("贪狼", "太阴", "右弼", "天机"),
    "己": ("武曲", "贪狼", "天梁", "文曲"),
    "庚": ("太阳", "武曲", "太阴", "天同"),
    "辛": ("巨门", "太阳", "文曲", "文昌"),
    "壬": ("天梁", "紫微", "左辅", "武曲"),
    "癸": ("破军", "巨门", "太阴", "贪狼"),
}
_LEAP = {
    "same": "同月", "同月": "同月", "本月": "同月",
    "next": "下月", "下月": "下月",
    "split": "十五分界", "十五分界": "十五分界", "分半": "十五分界",
}


def _month_for_chart(year, month, day, hour, leap, leap_rule):
    from lunar_python import LunarYear

    if type(hour) is not int or not 0 <= hour <= 23:
        raise ValueError("请提供当地钟表小时，须为 0 到 23 的整数，不能缺省时辰")
    if not all(type(x) is int for x in (year, month, day)) or not (
        1901 <= year <= 2099 and 1 <= month <= 12 and 1 <= day <= 30
    ):
        raise ValueError("请用整数输入农历年 1901 至 2099、月 1 至 12、日 1 至 30")
    if type(leap) is not bool:
        raise ValueError("闰月标记 leap 须为布尔值")
    if leap_rule is not None and (not isinstance(leap_rule, str) or leap_rule not in _LEAP):
        raise ValueError("闰月口径可用 same（同月）、next（下月）或 split（十五分界）")
    lunar_month = LunarYear.fromYear(year).getMonth(-month if leap else month)
    if lunar_month is None:
        raise ValueError("该农历年没有指定的闰月，请核对闰月标记和月份")
    if day > lunar_month.getDayCount():
        raise ValueError(f"该农历月只有{lunar_month.getDayCount()}天，请核对日期")
    if not leap:
        return month, None
    if leap_rule is None:
        raise ValueError("闰月请选定口径，same 同月、next 下月、split 初一至十五同月而十六起下月")
    rule = _LEAP[leap_rule]
    advance = rule == "下月" or (rule == "十五分界" and day > 15)
    return (month % 12 + 1 if advance else month), rule


def _start(day, bureau):
    """补足到局数的最小倍数。寅宫算第一步，奇数补退、偶数补进。"""
    extra = (-day) % bureau
    count = (day + extra) // bureau
    base = (2 + count - 1) % 12
    shift = -extra if extra % 2 else extra
    zi = (base + shift) % 12
    fu = (4 - zi) % 12  # 寅申轴镜像
    return {"补数": extra, "商": count, "从寅数至": ZHI[base], "顺移宫数": shift,
            "紫微": ZHI[zi], "天府": ZHI[fu]}


def _stars(start, month, time):
    main = {}
    for group, anchor in ((_ZIWEI, "紫微"), (_TIANFU, "天府")):
        origin = ZHI.index(start[anchor])
        main.update({name: ZHI[(origin + offset) % 12] for name, offset in group.items()})
    aux = {
        "文昌": ZHI[(10 - time) % 12], "文曲": ZHI[(4 + time) % 12],
        "左辅": ZHI[(4 + month - 1) % 12], "右弼": ZHI[(10 - month + 1) % 12],
    }
    return main, aux


def chart(year: int, month: int, day: int, hour: int | None = None, *,
          leap: bool = False, leap_rule: str | None = None) -> dict:
    """排本命盘。闰月用正月份加 leap=True，日期合法性按 lunar-python 校验。"""
    m, rule = _month_for_chart(year, month, day, hour, leap, leap_rule)
    annual = cycle(year - 4)
    time = ((hour + 1) // 2) % 12
    pivot = 2 + m - 1
    life, body = (pivot - time) % 12, (pivot + time) % 12
    names = {ZHI[(life - i) % 12]: name for i, name in enumerate(_HOUSES)}
    stems = {b: month_stem(annual[0], b) for b in ZHI}
    sound = _SOUND[stems[ZHI[life]]]
    bureau = _BUREAU[sound[-1]]
    start = _start(day, bureau)
    main, aux = _stars(start, m, time)
    positions = {**main, **aux}
    changes = {}
    for mark, star in zip(("化禄", "化权", "化科", "化忌"), _CHANGES[annual[0]]):
        branch = positions[star]
        changes[mark] = {"星曜": star, "宫位": names[branch], "地支": branch}
    houses, groups = {}, {}
    for branch, name in names.items():
        houses[name] = {
            "干支": stems[branch], "身宫": branch == ZHI[body],
            "主星": [s for s, b in main.items() if b == branch],
            "辅星": [s for s, b in aux.items() if b == branch],
            "四化": {k: v["星曜"] for k, v in changes.items() if v["地支"] == branch},
        }
        i = ZHI.index(branch)
        groups[name] = {
            "本宫": name, "三合": [names[ZHI[(i + n) % 12]] for n in (-4, 4)],
            "对宫": names[ZHI[(i + 6) % 12]],
        }
    return {
        "口径": {
            "流派": "三合本命盘，十四主星及文昌、文曲、左辅、右弼",
            "年界": "农历正月初一换年", "日界": "当地钟表零时换日，23时仍取当日子时，不校正太阳时",
            "闰月": rule or "非闰月",
            "四化": "按 iztro 通行表，壬年左辅化科。《紫微斗数全书》卷二所见版本为天府化科。",
        },
        "农历": {"年": year, "月": month, "日": day, "闰月": leap, "闰月口径": rule,
                 "排盘月": m, "钟表小时": hour, "时支": ZHI[time]},
        "年干支": annual, "命宫": stems[ZHI[life]], "身宫": stems[ZHI[body]],
        "身宫所在": names[ZHI[body]], "命宫纳音": sound, "局数": bureau,
        "五行局": sound[-1] + "零一二三四五六"[bureau] + "局", "起紫微": start,
        "十二宫": houses, "十四主星": main, "辅星": aux,
        "生年四化": changes, "三方四正": groups,
    }


@lru_cache(maxsize=1)
def _guide():
    return read(DATA / "ziwei.json")["other"]


def _checked(result):
    """允许 JSON 往返，拒绝把缺页、改写的宫星结果当作排盘事实。"""
    if not isinstance(result, dict) or not isinstance(result.get("农历"), dict):
        raise ValueError("请传入 chart 返回的完整紫微本命盘")
    lunar = result["农历"]
    try:
        original = chart(lunar["年"], lunar["月"], lunar["日"], lunar["钟表小时"],
                         leap=lunar["闰月"], leap_rule=lunar["闰月口径"])
    except KeyError as exc:
        raise ValueError("原盘缺少农历或时辰字段，请重新排盘") from exc
    if any(result.get(k) != v for k, v in original.items()):
        raise ValueError("盘面与农历输入复算结果不符，请先核对原盘")
    return original


def _line(name, house):
    marks = {v: k for k, v in house["四化"].items()}

    def names(stars):
        return "、".join(s + marks.get(s, "") for s in stars)

    stars = names(house["主星"]) or "无十四主星"
    if house["辅星"]:
        stars += "，辅星" + names(house["辅星"])
    return f"{name}（{house['干支']}）{stars}"


def interpret(result: dict, topic: str = "综合") -> str:
    """按主题选本宫，保留原盘落星。意象与练习均为编辑示范，不据此认定现实事件。"""
    r, guide = _checked(result), _guide()
    if not isinstance(topic, str) or topic not in guide["主题"]:
        topic = "综合"
    focus, lens, task = guide["主题"][topic]
    houses, group = r["十二宫"], r["三方四正"][focus]
    opposite, trines = group["对宫"], group["三合"]
    order = [focus, opposite, *trines]
    lunar = r["农历"]
    evidence = [
        f"【原盘证据】{topic}取{focus}为观察起点。",
        f"{r['年干支']}年，命宫在{r['命宫']}，纳音{r['命宫纳音']}，定{r['五行局']}。"
        f"身宫在{r['身宫']}，与{r['身宫所在']}同位。",
    ]
    if lunar["闰月"]:
        evidence.append(f"闰{lunar['月']}月按“{lunar['闰月口径']}”处理，以第{lunar['排盘月']}月安命身和辅弼。")
    if lunar["钟表小时"] == 23:
        evidence.append("采用零时换日，晚子时沿用当日农历日期。")
    evidence.extend([
        "本宫 " + _line(focus, houses[focus]) + "。",
        "对宫 " + _line(opposite, houses[opposite]) + "。",
        "三合 " + " / ".join(_line(n, houses[n]) for n in trines) + "。",
    ])
    source = next(n for n in order if houses[n]["主星"])
    stars = houses[source]["主星"]
    meanings = guide["星义"]
    reading = ["【可能解释】" + lens]
    if source != focus:
        reading.append(f"{focus}没有十四主星，借看{source}的意象。星仍留在原宫，空宫也不表示这一领域缺失。")
    reading.append("，".join(f"{s}可联想到{meanings[s][0]}" for s in stars) + "。")
    if len(stars) == 2:
        reading.append(guide["双星同宫"]["".join(stars)])
    # 优先取本宫或对宫。若同宫有多颗化星，保留它们各自的观察方向。
    changed = next((name for name in order if houses[name]["四化"]), None)
    if changed:
        for mark, star in houses[changed]["四化"].items():
            reading.append(f"从{changed}的{star}{mark}出发，可以问“{guide['四化'][mark]}？”")
    else:
        peer = next((n for n in trines + [opposite] if n != source and houses[n]["主星"]), None)
        if peer:
            star = houses[peer]["主星"][0]
            reading.append(f"结合{peer}的{star}，也可以留意{meanings[star][0]}。")
    first = stars[0]
    prompt = meanings[first][1] if topic == "综合" else guide["主题追问"][meanings[first][2]][topic]
    questions = ["【可操作的问题】" + task, prompt,
                 "以上是传统象征的反思用法。实际结果看可核实的记录，涉及他人的意愿请直接询问本人。"]
    return "\n".join(evidence + reading + questions)
