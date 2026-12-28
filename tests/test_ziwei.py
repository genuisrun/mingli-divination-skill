"""紫微本命盘回归。公开算例均与本模块的年界、日界和闰月口径对齐。

原典与算法出处见 data/ziwei.json 中 Zs1、Zs7 至 Zs11。
现代样例见 https://github.com/SylarLong/iztro/blob/main/src/__tests__/astro/astro.test.ts#L812-L1034
"""
import json

import pytest
from lunar_python.util import LunarUtil

from lib.core import DATA, ZHI, read
from lib.ziwei import _start, chart, interpret


def test_quanshu_first_day_first_month():
    # 《紫微斗数全书》卷二“安身命例”，甲年正月初一子时。
    r = chart(2024, 1, 1, 0)
    assert (r["年干支"], r["命宫"], r["身宫"]) == ("甲辰", "丙寅", "丙寅")
    assert (r["命宫纳音"], r["五行局"]) == ("炉中火", "火六局")
    assert r["十四主星"] == {
        "紫微": "酉", "天机": "申", "太阳": "午", "武曲": "巳", "天同": "辰", "廉贞": "丑",
        "天府": "未", "太阴": "申", "贪狼": "酉", "巨门": "戌", "天相": "亥",
        "天梁": "子", "七杀": "丑", "破军": "巳",
    }
    assert r["十二宫"]["田宅宫"]["四化"] == {"化权": "破军", "化科": "武曲"}
    assert r["三方四正"]["命宫"] == {"本宫": "命宫", "三合": ["财帛宫", "官禄宫"], "对宫": "迁移宫"}
    assert r["三方四正"]["官禄宫"]["对宫"] == "夫妻宫"


@pytest.mark.parametrize("date,year,life,body,bureau", [
    ((1979, 12, 28, 0), "己未", "丑", "丑", "水二局"),
    ((1999, 12, 29, 4), "己卯", "亥", "卯", "火六局"),
    ((1987, 8, 1, 0), "丁卯", "酉", "酉", "土五局"),
    ((1987, 8, 1, 23), "丁卯", "酉", "酉", "土五局"),
])
def test_iztro_normal_year_and_current_day(date, year, life, body, bureau):
    r = chart(*date)
    assert (r["年干支"], r["命宫"][1], r["身宫"][1], r["五行局"]) == (year, life, body, bureau)
    if year == "丁卯":
        assert r["十二宫"]["命宫"]["主星"] == []
        assert r["十二宫"]["迁移宫"]["主星"] == ["太阳", "天梁"]
        assert "右弼" in r["十二宫"]["迁移宫"]["辅星"]


@pytest.mark.parametrize("rule,life,body,bureau,house", [
    ("same", "亥", "未", "水二局", "命宫"),
    ("split", "子", "申", "金四局", "迁移宫"),
])
def test_iztro_leap_february_2023(rule, life, body, bureau, house):
    r = chart(2023, 2, 20, 8, leap=True, leap_rule=rule)
    assert (r["命宫"][1], r["身宫"][1], r["五行局"]) == (life, body, bureau)
    assert "紫微" in r["十二宫"][house]["主星"]


def test_five_bureaus_all_150_starting_cells():
    # 另用《全书》卷二五局图的首轮落宫作查表基准，每过一整局同列顺移一宫。
    for n, first in {2: "丑寅", 3: "辰丑寅", 4: "亥辰丑寅", 5: "午亥辰丑寅", 6: "酉午亥辰丑寅"}.items():
        for d in range(1, 31):
            turns, column = divmod(d - 1, n)
            zi = ZHI[(ZHI.index(first[column]) + turns) % 12]
            start = _start(d, n)
            assert start["紫微"] == zi, (d, n)
            assert start["天府"] == "辰卯寅丑子亥戌酉申未午巳"[ZHI.index(zi)], (d, n)
            assert start["商"] * n == d + start["补数"]


def test_ten_stems_twelve_months_twelve_hours():
    # 十天干、十二月和十二时支组合。纳音另查 lunar-python 的六十甲子表。
    seen = set()
    for year in range(2020, 2030):
        for month in range(1, 13):
            for hour in range(0, 24, 2):
                r = chart(year, month, 1, hour)
                houses = r["十二宫"]
                seen.add(r["命宫"])
                assert len(houses) == 12
                assert {h["干支"][1] for h in houses.values()} == set(ZHI)
                assert all(h["干支"] in LunarUtil.NAYIN for h in houses.values())
                assert r["命宫纳音"] == LunarUtil.NAYIN[r["命宫"]]
                assert [k for k, h in houses.items() if h["身宫"]] == [r["身宫所在"]]
                assert (r["命宫"] == r["身宫"]) == (hour in (0, 12))
                assert houses[r["身宫所在"]]["干支"] == r["身宫"]
                for group, field, count in (("十四主星", "主星", 14), ("辅星", "辅星", 4)):
                    actual = [s for h in houses.values() for s in h[field]]
                    assert len(actual) == len(set(actual)) == count
                    assert {s: h["干支"][1] for h in houses.values() for s in h[field]} == r[group]
                for name, group in r["三方四正"].items():
                    assert group["本宫"] == name
                    assert r["三方四正"][group["对宫"]]["对宫"] == name
                    origin = ZHI.index(houses[name]["干支"][1])
                    assert {(ZHI.index(houses[k]["干支"][1]) - origin) % 12 for k in group["三合"]} == {4, 8}
                    assert (ZHI.index(houses[group["对宫"]]["干支"][1]) - origin) % 12 == 6
    assert seen == set(LunarUtil.NAYIN)


def test_transformations_by_birth_year():
    # 顺序为化禄、化权、化科、化忌。壬年明确采用现代左辅化科版。
    expected = [
        "廉贞 破军 武曲 太阳", "天机 天梁 紫微 太阴", "天同 天机 文昌 廉贞",
        "太阴 天同 天机 巨门", "贪狼 太阴 右弼 天机", "武曲 贪狼 天梁 文曲",
        "太阳 武曲 太阴 天同", "巨门 太阳 文曲 文昌", "天梁 紫微 左辅 武曲",
        "破军 巨门 太阴 贪狼",
    ]
    for year, stars in enumerate(expected, 1984):
        r = chart(year, 4, 10, 6)
        assert r["辅星"] == {"文昌": "未", "文曲": "未", "左辅": "未", "右弼": "未"}
        for mark, star in zip(("化禄", "化权", "化科", "化忌"), stars.split()):
            change = r["生年四化"][mark]
            house = r["十二宫"][change["宫位"]]
            assert change["星曜"] == star == house["四化"][mark]
            assert change["地支"] == house["干支"][1]
            assert star in house["主星"] + house["辅星"]


def test_hour_edges_and_year_end():
    hours = [chart(2024, 12, 29, h) for h in range(24)]
    assert "".join(r["农历"]["时支"] for r in hours) == "子丑丑寅寅卯卯辰辰巳巳午午未未申申酉酉戌戌亥亥子"
    assert hours[0]["十二宫"] == hours[23]["十二宫"]
    assert hours[23]["年干支"] == "甲辰"
    assert chart(2025, 1, 1, 0)["年干支"] == "乙巳"


@pytest.mark.parametrize("date", [(1901, 1, 1, 0), (2099, 12, 30, 23), (1995, 2, 30, 3)])
def test_supported_calendar(date):
    assert chart(*date)["农历"]["日"] == date[2]


@pytest.mark.parametrize("day,rule,expected", [
    (15, "split", 2), (16, "十五分界", 3), (29, "同月", 2), (1, "next", 3)
])
def test_leap_rules_only_change_month_inputs(day, rule, expected):
    actual = chart(2023, 2, day, 9, leap=True, leap_rule=rule)
    normal = chart(2023, expected, day, 9)
    assert actual["农历"]["排盘月"] == expected
    assert actual["十二宫"] == normal["十二宫"]
    assert actual["农历"]["月"] == 2 and actual["农历"]["闰月"]
    assert actual["农历"]["日"] == day


@pytest.mark.parametrize("date,options", [
    ((2023, 1, 1), {}), ((2023, 1, 1, None), {}), ((2023, 1, 1, True), {}),
    ((2023, 1, 1, -1), {}), ((2023, 1, 1, 24), {}), ((2023, 1, 1, 8.5), {}),
    ((1900, 1, 1, 0), {}), ((2100, 1, 1, 0), {}), ((2024, 1, 30, 0), {}),
    ((2024, 0, 1, 1), {}), ((2024, -2, 1, 1), {}), ((2024, 1, False, 0), {}),
    ((2023, 2, 30, 10), {"leap": True, "leap_rule": "same"}),
    ((2023, 2, 4, 10), {"leap": True}), ((2023, 2, 4, 10), {"leap": 1}),
    ((2024, 2, 4, 10), {"leap": True, "leap_rule": "next"}),
    ((2023, 2, 4, 10), {"leap": True, "leap_rule": "自动"}),
])
def test_reject_missing_or_bad_inputs(date, options):
    with pytest.raises(ValueError):
        chart(*date, **options)


def test_readings_use_only_confirmed_positions():
    r = chart(2024, 1, 1, 0)
    clone = json.loads(json.dumps(r, ensure_ascii=False, allow_nan=False))
    for topic in ("综合", "学业", "事业", "感情", "家庭", "合作", "创作"):
        s = interpret(clone, topic)
        assert topic in s and "【原盘证据】" in s and "【可能解释】" in s and "【可操作的问题】" in s
        assert "？" in s
    assert interpret(r, "随意") == interpret(r)
    assert "借看迁移宫" in interpret(r) and "太阳化忌" in interpret(r)
    assert "武曲" in interpret(r, "家庭") and "破军" in interpret(r, "家庭")
    assert clone == r
    clone["十二宫"]["命宫"]["主星"] = ["紫微"]
    with pytest.raises(ValueError, match="复算"):
        interpret(clone)


def test_every_major_star_pair_and_topic_has_an_interpretation():
    guide = read(DATA / "ziwei.json")["other"]
    pairs, anchors = set(), set()
    # 2024 年农历二月为大月，日、时交叉覆盖紫微十二种落点。
    for hour in range(0, 24, 2):
        for day in range(1, 31):
            r = chart(2024, 2, day, hour)
            anchors.add(r["十四主星"]["紫微"])
            for h in r["十二宫"].values():
                if len(h["主星"]) == 2:
                    pairs.add("".join(h["主星"]))
            for topic, (focus, _, ask) in guide["主题"].items():
                text = interpret(r, topic)
                assert ask in text
                stars = r["十二宫"][focus]["主星"]
                if len(stars) == 2:
                    assert guide["双星同宫"]["".join(stars)] in text
    assert len(pairs) == 24 and pairs == set(guide["双星同宫"])
    assert anchors == set(ZHI)


def test_reading_identifies_conventions_and_coincident_transformations():
    reading = interpret(chart(2023, 2, 20, 23, leap=True, leap_rule="split"), "合作")
    assert "十五分界" in reading and "晚子时" in reading
    reading = interpret(chart(2024, 1, 1, 0), "家庭")
    assert "田宅宫的破军化权" in reading and "田宅宫的武曲化科" in reading


def test_distilled_cards_are_self_contained():
    data = read(DATA / "ziwei.json")
    assert data["name"] == "紫微斗数" and len(data["cards"]) >= 12
    for index, card in enumerate(data["cards"], 1):
        assert card["id"] == f"Z{index:02d}" and card["domain"] == "Z"
        assert card["rule"] and card["title"] and card["sources"]
        assert all(data["sources"][ref][1].startswith("https://") for ref in card["sources"])
        good, bad = card["examples"]
        assert good["grade"] in {"F", "I"} and bad["grade"] in {"E", "M", "X"}
        assert good["text"] and bad["text"]
    assert set(data["other"]["星义"]) == set(chart(2024, 1, 1, 0)["十四主星"])
