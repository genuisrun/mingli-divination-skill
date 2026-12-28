"""独立传本对照、全卦型遍历及六爻接口边界。"""
import json
from collections import Counter
from itertools import product
from urllib.parse import urlparse

import pytest

from lib.core import DATA, GRADES, HEX, ZHI, cycle, read
from lib.najia import chart, interpret


# 《卜筮全书·六十四卦名》手录。实现用阴阳爻翻转归宫，测试用名字查表。
_ORDERS = {
    "乾": "乾 姤 遁 否 观 剥 晋 大有",
    "坎": "坎 节 屯 既济 革 丰 明夷 师",
    "艮": "艮 贲 大畜 损 睽 履 中孚 渐",
    "震": "震 豫 解 恒 升 井 大过 随",
    "巽": "巽 小畜 家人 益 无妄 噬嗑 颐 蛊",
    "离": "离 旅 鼎 未济 蒙 涣 讼 同人",
    "坤": "坤 复 临 泰 大壮 夬 需 比",
    "兑": "兑 困 萃 咸 蹇 谦 小过 归妹",
}
_NAJIA = {
    "乾": "甲子 甲寅 甲辰 壬午 壬申 壬戌",
    "坎": "戊寅 戊辰 戊午 戊申 戊戌 戊子",
    "艮": "丙辰 丙午 丙申 丙戌 丙子 丙寅",
    "震": "庚子 庚寅 庚辰 庚午 庚申 庚戌",
    "巽": "辛丑 辛亥 辛酉 辛未 辛巳 辛卯",
    "离": "己卯 己丑 己亥 己酉 己未 己巳",
    "坤": "乙未 乙巳 乙卯 癸丑 癸亥 癸酉",
    "兑": "丁巳 丁卯 丁丑 丁亥 丁酉 丁未",
}
# 按宫直接抄录兄、子、财、官、父对应五行，独立于实现里的循环相生公式。
_KIN = {"金": "金水木火土", "水": "水木火土金", "土": "土金水木火",
        "木": "木火土金水", "火": "火土金水木"}
_KIND = "兄弟 子孙 妻财 官鬼 父母".split()
_ELEMENTS = {"水": "子亥", "木": "寅卯", "火": "巳午", "金": "申酉", "土": "辰戌丑未"}


def _check_column(line, info, i, reference):
    trigram = info["下卦"] if i < 3 else info["上卦"]
    expected = _NAJIA[trigram].split()[i]
    element = next(x for x, branches in _ELEMENTS.items() if expected[1] in branches)
    assert line["干支"] == expected
    assert line["五行"] == element
    assert line["六亲"] == _KIND[_KIN[reference].index(element)]


def test_all_palaces_and_base_lines():
    seen = set()
    for digits in product("78", repeat=6):
        r = chart("".join(digits))
        base = r["本卦"]
        assert r["动爻"] == [] and r["之卦"] == base
        palace = base["卦宫"]
        n = _ORDERS[palace].split().index(base["卦名"])
        assert base["宫内序"] == n + 1
        assert base["宫位"] == "本宫 一世 二世 三世 四世 五世 游魂 归魂".split()[n]
        assert base["宫五行"] == dict(zip("乾兑震巽坎离艮坤", "金金木木水火土土"))[palace]
        assert base["世爻"] == (6, 1, 2, 3, 4, 5, 4, 3)[n]
        assert base["应爻"] == (3, 4, 5, 6, 1, 2, 1, 6)[n]
        assert base["卦名"] == HEX[base["卦序"] - 1]
        seen.add(base["卦名"])
        visible = {line["六亲"] for line in r["六爻"]}
        hidden = set()
        for i, line in enumerate(r["六爻"]):
            assert line["爻位"] == i + 1
            assert line["世应"] == {base["世爻"]: "世", base["应爻"]: "应"}.get(i + 1)
            assert line["动变"] is None and not line["动"]
            assert all(line[key] is None for key in ("逢旬空", "六神", "月破", "日支关系", "月支关系"))
            _check_column(line, base, i, base["宫五行"])
            if line["伏神候选"]:
                candidate = line["伏神候选"]
                assert candidate["干支"] == _NAJIA[palace].split()[i]
                hidden.add(candidate["六亲"])
        assert hidden == set(_KIND) - visible
    assert seen == set(HEX)


def test_all_4096_records():
    # 照八卦爻象自下而上登记，不依赖实现的位编码。
    trigrams = {"阳阳阳": "乾", "阳阳阴": "兑", "阳阴阳": "离", "阳阴阴": "震",
                "阴阳阳": "巽", "阴阳阴": "坎", "阴阴阳": "艮", "阴阴阴": "坤"}
    pairs = set()
    yin_yang = {"6": "阴阳", "7": "阳阳", "8": "阴阴", "9": "阳阴"}
    for digits in product("6789", repeat=6):
        r = chart("".join(digits))
        base, after = r["本卦"], r["之卦"]
        pairs.add((base["卦序"], after["卦序"]))
        assert r["动爻"] == [n for n, v in enumerate(digits, 1) if v in "69"]
        for k, info in enumerate((base, after)):
            symbols = "".join(yin_yang[v][k] for v in digits)
            assert info["下卦"] == trigrams[symbols[:3]]
            assert info["上卦"] == trigrams[symbols[3:]]
        for i, line in enumerate(r["六爻"]):
            new = line["之卦同位"]
            assert line["阴阳"] + new["阴阳"] == yin_yang[digits[i]]
            assert line["动"] == (digits[i] in "69") == (line["动变"] is not None)
            _check_column(new, after, i, base["宫五行"])
    assert len(pairs) == 64 * 64


def test_xu_to_song_source_example():
    # 《增删卜易·动变章》需之讼。日月仅在别的测试中添加，原例没有给日月。
    r = chart("979676")
    assert r["本卦"]["全名"] == "水天需" and r["本卦"]["卦宫"] == "坤"
    assert r["之卦"]["全名"] == "天水讼" and r["之卦"]["卦宫"] == "离"
    assert r["动爻"] == [1, 3, 4, 6]
    lines = r["六爻"]
    assert [x["世应"] for x in lines] == ["应", None, None, "世", None, None]
    assert [x["六亲"] + x["干支"][1] for x in lines] == "妻财子 官鬼寅 兄弟辰 子孙申 兄弟戌 妻财子".split()
    new = [x["之卦同位"] for x in lines]
    assert [x["六亲"] + x["干支"][1] for x in new] == "官鬼寅 兄弟辰 父母午 父母午 子孙申 兄弟戌".split()
    assert lines[1]["动变"] is None and lines[1]["干支"] != new[1]["干支"]
    assert lines[2]["动变"]["回头生克"] == "回头生"
    assert lines[3]["动变"]["回头生克"] == "回头克"


def test_gou_source_examples():
    # 《浑天甲子章》《飞伏神章》《六合章》分别举姤卦装支、缺财、初爻动化合。
    r = chart("677777")
    assert r["本卦"]["全名"] == "天风姤"
    assert r["之卦"]["全名"] == "乾为天"
    assert [x["干支"] for x in r["六爻"]] == "辛丑 辛亥 辛酉 壬午 壬申 壬戌".split()
    assert r["六爻"][0]["动变"]["支关系"] == "六合"
    hidden = r["六爻"][1]["伏神候选"]
    assert hidden["干支"] == "甲寅" and hidden["六亲"] == "妻财"


def test_calendar_and_spirits():
    starts = dict(zip("甲乙丙丁戊己庚辛壬癸", "青龙 青龙 朱雀 朱雀 勾陈 螣蛇 白虎 白虎 玄武 玄武".split()))
    sequence = "青龙 朱雀 勾陈 螣蛇 白虎 玄武".split()
    for i in range(60):
        gz = cycle(i)
        r = chart("777777", gz)
        assert r["旬空"] == "戌亥 申酉 午未 辰巳 寅卯 子丑".split()[i // 10]
        assert r["旬首"] == "甲子 甲戌 甲申 甲午 甲辰 甲寅".split()[i // 10]
        start = sequence.index(starts[gz[0]])
        assert [x["六神"] for x in r["六爻"]] == (sequence * 2)[start:start + 6]
        for x in r["六爻"]:
            assert x["逢旬空"] == (x["干支"][1] in r["旬空"])
            assert x["月破"] is None and x["月支关系"] is None
    r = chart("777777", "甲子", "寅")
    assert r["六爻"][3]["日支关系"] == "六冲"
    assert r["六爻"][4]["月破"] is True
    assert r["六爻"][5]["逢旬空"] is True


def test_branch_pairs_and_independent_month():
    pairs = set()
    for month in ZHI:
        for digits in ("777777", "888888"):
            r = chart(digits, month_zhi=month)
            assert r["旬首"] is None and r["旬空"] is None
            for x in r["六爻"]:
                assert x["六神"] is None and x["日支关系"] is None
                branch = x["干支"][1]
                pairs.add((branch, month))
                if branch == month:
                    expected = "同支"
                elif any(branch in p and month in p for p in "子丑 寅亥 卯戌 辰酉 巳申 午未".split()):
                    expected = "六合"
                elif any(branch in p and month in p for p in "子午 丑未 寅申 卯酉 辰戌 巳亥".split()):
                    expected = "六冲"
                else:
                    expected = "无六合六冲"
                assert x["月支关系"] == expected
                assert x["月破"] == (expected == "六冲")
    assert len(pairs) == 144


@pytest.mark.parametrize("seq", ["", "77777", "7777777", "７７７７７７", "777775", 777777, None, [True] * 6])
def test_bad_seq(seq):
    with pytest.raises(ValueError):
        chart(seq)


@pytest.mark.parametrize("day", ["", "甲", "甲丑", "癸子", "庚庚", "甲子日", 12, [], False])
def test_bad_day(day):
    with pytest.raises(ValueError, match="日干支"):
        chart("777777", day)


@pytest.mark.parametrize("month", ["", "子丑", "寅月", "甲", 0, {}, True])
def test_bad_month(month):
    with pytest.raises(ValueError, match="月支"):
        chart("777777", month_zhi=month)


def test_reading_and_json_integrity():
    r = json.loads(json.dumps(chart("979676", "甲子", "寅"), ensure_ascii=False))
    text = interpret(r, "预算")
    assert all(s in text for s in ("水天需", "天水讼", "世在四爻", "壬午火（父母）", "回头克", "甲子旬", "寅", "凭据", "反思"))
    assert "未明现父母" in interpret(r, "文书")
    assert "二爻乙巳可列为伏神候选" in interpret(r, "文书")
    assert "六爻皆静" in interpret(chart("877777"))
    assert "未给日干支" in interpret(chart("777777"))
    assert "询问人的姓名" not in interpret(r, "询问人的姓名")
    with pytest.raises(ValueError):
        interpret(r, " ")
    with pytest.raises(ValueError):
        interpret({})
    with pytest.raises(ValueError):
        interpret(dict(r, 旬空="子丑"))
    r["六爻"][3]["六亲"] = "外部输入"
    with pytest.raises(ValueError, match="盘面"):
        interpret(r)


def test_reading_lenses():
    for seq, topic in product(("999999", "666666", "877777", "979676", "787878"),
                              ("综合", "合作", "事业", "学习", "财务", "关系", "创作")):
        r = chart(seq, "己巳", "申")
        text = interpret(r, topic)
        assert all(s in text for s in ("【原盘证据】", "【可能解释】", "【可操作的问题】", r["本卦"]["全名"]))
        assert "，可列为" not in text


def test_distilled_cards():
    bank = read(DATA / "najia.json")
    cards, sources = bank["cards"], bank["sources"]
    sample = bank["other"]["原例"]
    r = chart(sample["爻序"])
    assert r["动爻"] == sample["动爻"]
    assert (r["本卦"]["全名"], r["之卦"]["全名"]) == (sample["本卦"], sample["之卦"])
    assert bank["name"] == "六爻纳甲" and len(cards) >= 12
    grades = Counter()
    for n, card in enumerate(cards, 1):
        assert card["id"] == f"N{n:02}" and card["domain"] == "N"
        assert card["title"] and card["rule"] and card["sources"]
        for key in card["sources"]:
            title, url = sources[key]
            assert title and key.startswith("Ns")
            assert urlparse(url).scheme == "https" and urlparse(url).hostname
        good, bad = card["examples"]
        assert good["grade"] in ("F", "I") and bad["grade"] in ("E", "M", "X")
        assert good["text"] and bad["text"]
        grades.update([good["grade"], bad["grade"]])
    assert set(grades) == set(GRADES)
    assert {s for card in cards for s in card["sources"]} == set(sources)
