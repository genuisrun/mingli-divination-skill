"""独立按爻画和文王卦序核对梅花排盘，另与通用解码接口做交叉验证。"""
import json
from itertools import product
from lib.core import DATA

import pytest

from lib.core import decode
from lib.meihua import calendar, chart, interpret


# 以下按卷一八卦象例及《周易本义》卦歌另列，不从实现中的位码和卦表取值。
ORDER = "乾兑离震巽坎艮坤"
LINES = dict(zip(ORDER, "111 110 101 100 011 010 001 000".split()))
TRIGRAM = {bits: name for name, bits in LINES.items()}
ELEMENT = dict(zip(ORDER, "金金火木木水土土"))
PAIRS = """
乾乾乾 坤坤坤 坎震屯 艮坎蒙 坎乾需 乾坎讼 坤坎师 坎坤比
巽乾小畜 乾兑履 坤乾泰 乾坤否 乾离同人 离乾大有 坤艮谦 震坤豫
兑震随 艮巽蛊 坤兑临 巽坤观 离震噬嗑 艮离贲 艮坤剥 坤震复
乾震无妄 艮乾大畜 艮震颐 兑巽大过 坎坎坎 离离离 兑艮咸 震巽恒
乾艮遁 震乾大壮 离坤晋 坤离明夷 巽离家人 离兑睽 坎艮蹇 震坎解
艮兑损 巽震益 兑乾夬 乾巽姤 兑坤萃 坤巽升 兑坎困 坎巽井
兑离革 离巽鼎 震震震 艮艮艮 巽艮渐 震兑归妹 震离丰 离艮旅
巽巽巽 兑兑兑 巽坎涣 坎兑节 巽兑中孚 震艮小过 坎离既济 离坎未济
""".split()
ORACLE = {entry[:2]: (i, entry[2:]) for i, entry in enumerate(PAIRS, 1)}


def _check_hex(actual, lines):
    upper, lower = TRIGRAM[lines[3:]], TRIGRAM[lines[:3]]
    assert (actual["上卦"], actual["下卦"]) == (upper, lower)
    assert (actual["卦序"], actual["卦名"]) == ORACLE[upper + lower]


def _check_roles(result, moving):
    steady, active = ("下卦", "上卦") if moving > 3 else ("上卦", "下卦")
    roles = {"体卦": ("本卦", steady), "用卦": ("本卦", active), "体互": ("互卦", steady),
             "用互": ("互卦", active), "变用": ("变卦", active)}
    for key, (source, pos) in roles.items():
        tri = result[source][pos]
        assert (result[key]["位置"], result[key]["卦名"], result[key]["五行"]) == (pos, tri, ELEMENT[tri])
    # 按相生环上的距离独立求方向，前进两位为克，后退两位为被克。
    ring = "金水木火土"
    body = ring.index(result["体卦"]["五行"])
    for other in ("用", "体互", "用互", "变用"):
        key = "用卦" if other == "用" else other
        step = (ring.index(result[key]["五行"]) - body) % 5
        expected = ("比和", "体生" + other, "体克" + other, other + "克体", other + "生体")[step]
        assert result["五行关系"][other] == expected
    assert result["体用关系"] == result["五行关系"]["用"]


def test_two_numbers_full_residue_cycle():
    # 同时对八和六取余，每个输入的完整周期为二十四。
    seen, relationships, changes = set(), set(), set()
    for a, b in product(range(1, 25), repeat=2):
        r = chart(a, b)
        top, low = ORDER[(a - 1) % 8], ORDER[(b - 1) % 8]
        lines = LINES[low] + LINES[top]
        i = (a + b - 1) % 6
        after = lines[:i] + ("1" if lines[i] == "0" else "0") + lines[i + 1:]
        mutual = "".join(lines[j] for j in (1, 2, 3, 2, 3, 4))
        assert r["动爻"] == i + 1
        assert r["先天数"] == {"上卦": ORDER.index(top) + 1, "下卦": ORDER.index(low) + 1}
        _check_hex(r["本卦"], lines)
        _check_hex(r["互卦"], mutual)
        _check_hex(r["变卦"], after)
        _check_roles(r, i + 1)
        if lines in ("111111", "000000"):
            _check_hex(r["异法互卦"], after[1:4] + after[2:5])
        else:
            assert "异法互卦" not in r
        cross = decode(r["爻值"])
        assert cross["moving"] == [i + 1]
        assert cross["base"]["name"] == r["本卦"]["卦名"]
        assert cross["changed"]["name"] == r["变卦"]["卦名"]
        seen.add(r["本卦"]["卦序"])
        relationships.add(r["体用关系"])
        changes.add(r["动爻"])
    assert seen == set(range(1, 65))
    assert changes == set(range(1, 7))
    assert relationships == {"比和", "用生体", "体生用", "体克用", "用克体"}


def test_time_method_all_numeric_inputs():
    # 只穷举计算域。实际某年某月有无第三十日须另查日历。
    branches = list(enumerate("子丑寅卯辰巳午未申酉戌亥", 1))
    for (y, year), month, day, (h, hour) in product(branches, range(1, 13), range(1, 31), branches):
        r = calendar(year, month, day, hour)
        sub = y + month + day
        assert r["起数"] == {"上卦数": sub, "下卦数": sub + h, "取爻总数": sub + h}
        assert r["本卦"]["上卦"] == ORDER[(sub - 1) % 8]
        assert r["本卦"]["下卦"] == ORDER[(sub + h - 1) % 8]
        assert r["动爻"] == (sub + h - 1) % 6 + 1


def test_original_plum_blossom_example():
    r = calendar("辰", 12, 17, "申")
    assert r["起数"] == {"上卦数": 34, "下卦数": 43, "取爻总数": 43}
    assert [r[k]["全名"] for k in ("本卦", "互卦", "变卦")] == ["泽火革", "天风姤", "泽山咸"]
    assert r["爻名"] == "初九" and r["爻值"] == [9, 8, 7, 7, 7, 8]
    assert r["体卦"]["卦名"] == "兑" and r["用卦"]["卦名"] == "离"
    assert r["五行关系"] == {"用": "用克体", "体互": "比和", "用互": "体克用互", "变用": "变用生体"}
    assert r["爻值"] == chart(18, 19)["爻值"]
    assert r["动爻"] != chart(34, 43)["动爻"]


def test_original_peony_example():
    r = calendar("巳", 3, 16, "卯")
    assert r["爻名"] == "九五"
    assert [r[k]["全名"] for k in ("本卦", "互卦", "变卦")] == ["天风姤", "乾为天", "火风鼎"]
    assert r["体卦"]["卦名"] == "巽" and r["体用关系"] == "用克体"
    assert r["体互"]["位置"] == "下卦" and r["五行关系"]["变用"] == "体生变用"


def test_zero_remainders_and_method_variations():
    r = chart(8, 16)
    assert (r["本卦"]["卦名"], r["动爻"], r["爻名"], r["变卦"]["卦名"]) == ("坤", 6, "上六", "剥")
    assert chart(1, 1)["异法互卦"]["卦名"] == "姤"
    assert chart(8, 8)["异法互卦"]["卦名"] == "蹇"
    at_zero = calendar("卯", 5, 3, "亥")  # 年月日合十二，时数十二，下卦与动爻同时整除。
    assert at_zero["爻名"] == "上六" and at_zero["本卦"]["全名"] == "雷地豫"
    assert chart(2, 3)["动爻"] == 5 and chart(10, 3)["动爻"] == 1
    assert chart(10, 11)["本卦"]["卦名"] == "革" and chart(11, 10)["本卦"]["卦名"] == "睽"
    assert chart(10**180 + 2, 3)["动爻"] == (10**180 + 4) % 6 + 1


@pytest.mark.parametrize("bad", [0, -1, True, None, "3", 2.0, [], float("inf")])
def test_bad_numbers(bad):
    with pytest.raises(ValueError, match="正整数"):
        chart(1, bad)
    with pytest.raises(ValueError, match="正整数"):
        chart(bad, 2)


@pytest.mark.parametrize("args", [
    ("辰年", 1, 1, "巳"), ("辰", 1, 1, "未时"), ("", 1, 1, "子"), (1, 1, 1, "子"),
    ("辰", 13, 1, "巳"), ("辰", 0, 1, "巳"), ("辰", "闰六", 1, "巳"), ("辰", -6, 1, "巳"),
    ("辰", 2, 0, "子"), ("辰", 2, 31, "子"), ("辰", 2, True, "子"), ("辰", 2.0, 5, "子")
])
def test_bad_calendar(args):
    with pytest.raises(ValueError):
        calendar(*args)


def test_leap_month_requires_separate_convention():
    with pytest.raises(ValueError, match="闰月"):
        calendar("巳", 6, 5, "卯", leap=True)


def test_interpretation_topics_round_trip_and_boundaries():
    cases = {}
    for a, b in product(range(1, 9), repeat=2):
        r = chart(a, b)
        cases[r["体用关系"]] = r
    assert len(cases) == 5
    questions = set()
    for r in cases.values():
        loaded = json.loads(json.dumps(r, ensure_ascii=False, allow_nan=False))
        for topic in ("综合", "学业", "事业", "感情", "合作", "家庭", "创作"):
            line = interpret(loaded, topic)
            assert topic in line and "反思" in line and r["爻名"] in line and r["体用关系"] in line
            assert all(r[k]["全名"] in line for k in ("本卦", "互卦", "变卦"))
            question = line.splitlines()[-2]
            assert question.endswith("？")
            questions.add(question)
    assert len(questions) == 35
    plum = calendar("辰", 12, 17, "申")
    assert interpret(plum, "陌生主题") == interpret(plum)
    assert "火克金" in interpret(plum) and "土生金" in interpret(plum)
    plum["变卦"]["卦名"] = "缺失"
    with pytest.raises(ValueError, match="不符"):
        interpret(plum)
    with pytest.raises(ValueError):
        interpret({})


def test_cards_have_examples_and_resolvable_local_source_ids():
    data = json.loads((DATA / "meihua.json").read_text(encoding="utf-8"))
    assert data["name"] == "梅花易数" and len(data["cards"]) >= 12
    examples = set()
    for number, card in enumerate(data["cards"], 1):
        assert card["id"] == f"M{number:02d}" and card["domain"] == "M"
        assert card["title"] and card["rule"]
        assert card["sources"] and set(card["sources"]) <= data["sources"].keys()
        yes, no = card["examples"]
        assert yes["grade"] in ("F", "I") and no["grade"] in ("E", "M", "X")
        for example in (yes, no):
            assert example["text"] and example["text"] not in examples
            examples.add(example["text"])
    for title, url in data["sources"].values():
        assert title and url.startswith("https://")
