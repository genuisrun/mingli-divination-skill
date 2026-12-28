"""七个体系的用户入口、同源联算和错误处理。所有输入均为虚构算例。"""
from copy import deepcopy
from itertools import product

import pytest

from lib.bridges import bridge
from lib.catalog import TOPICS, catalog
from lib.core import DATA, DECK, read
from lib.infer import suggest
from lib.session import reading, review, run

EXAMPLES = read(DATA / "examples.json")


@pytest.mark.parametrize("key", [k for k, v in EXAMPLES.items() if "inputs" in v])
def test_topic_changes_reading_only(key):
    case = EXAMPLES[key]
    saved = deepcopy(case)
    results = [run({**case, "topic": topic}) for topic in TOPICS]
    assert all(r["排盘"] == results[0]["排盘"] for r in results)
    assert len({r["解读"] for r in results}) == len(TOPICS)
    assert all(r["参考资料"] and r["取法"] for r in results)
    assert case == saved


def test_najia_family_takes_a_separate_lens():
    args = {"seq": "778988"}
    home = reading("六爻", args, "家庭")
    other = reading("纳甲", args)
    assert home["排盘"] == other["排盘"]
    assert home["解读"] != other["解读"]
    assert "家务" in home["解读"] and "父母" in home["解读"]


def test_bridge_before_lunar_new_year_and_roundtrip():
    result = bridge("birth", iso="2024-02-07T11:20+08:00", topic="事业")
    b, z, a = [r["排盘"] for r in result["各盘"]]
    assert b["pillars"][0] == "甲辰" and z["年干支"] == "癸卯"
    assert a["utc"] == "2024-02-07T03:20:00+00:00" and "ascendant" not in a
    lunar = dict(year=2023, month=12, day=28, hour=11, minute=20, leap=False)
    assert bridge("birth", lunar=lunar, topic="事业") == result


def test_leap_options_and_apparent_time():
    case = dict(iso="2023-04-06T01:20+08:00", lat=30, lon=90)
    with pytest.raises(ValueError, match="闰月"):
        bridge("birth", **case)
    a = bridge("birth", **case, leap_rule="same")["各盘"]
    b = bridge("birth", **case, leap_rule="split")["各盘"]
    c = bridge("birth", **case, leap_rule="split", solar=True)["各盘"]
    assert a[0] == b[0] and a[1]["排盘"]["命宫"] != b[1]["排盘"]["命宫"]
    assert c[1:] == b[1:] and c[0]["排盘"]["pillars"][3] != b[0]["排盘"]["pillars"][3]


def test_hex_bridge_raw_and_generated():
    raw = bridge("hex", seq="778988", day_gz="甲辰", month_zhi="寅")
    assert [r["体系"] for r in raw["各盘"]] == ["周易", "六爻纳甲"]
    y, n = [r["排盘"] for r in raw["各盘"]]
    assert y["base"]["number"] == n["本卦"]["卦序"] == 54
    assert y["changed"]["number"] == n["之卦"]["卦序"] == 19
    assert y["moving"] == n["动爻"] == [4]
    for source in [{"numbers": [8, 15]}, {"calendar": EXAMPLES["calendar"]["inputs"]}]:
        m, y, n = [r["排盘"] for r in bridge("hex", **source)["各盘"]]
        assert m["爻值"] == y["values"] == list(map(int, n["爻序"]))
        assert [m["动爻"]] == y["moving"] == n["动爻"]


@pytest.mark.parametrize("params", [
    {"kind": "birth", "iso": "2024-02-07T03:20Z"},
    {"kind": "birth", "iso": "2024-02-07T11:20+08:00", "lat": 25},
    {"kind": "birth", "iso": "2024-02-07T11:20+08:00", "solar": True},
    {"kind": "birth", "iso": "2024-02-07T11:20+08:00", "lunar": {}},
    {"kind": "birth"}, {"kind": "hex"},
    {"kind": "hex", "numbers": [1, 2], "seq": "777777"},
    {"kind": "hex", "calendar": {"a": 1, "b": 2}},
    {"kind": "hex", "numbers": [8, 15], "day_gz": "甲丑"},
    {"kind": "other"},
])
def test_bridge_rejects_ambiguity(params):
    with pytest.raises(ValueError):
        bridge(**params)


@pytest.mark.parametrize("school,params", [
    ("B", {"lunar": dict(year=2000, month=5, day=30, hour=5, minute=8)}),
    ("B", {"iso": "2020-01-01T00:00Z", "lunar": {}}),
    ("Z", {"year": 2024, "month": 2, "day": 12}),
    ("A", {"mode": "transit", "base": "2024-02-07T02:00Z"}),
    ("A", {"mode": "birth"}), ("Y", {}), ("M", {}), ("M", {"a": 1}),
    ("M", {"a": 1, "b": 2, "day": 3}), ("N", {"seq": "987678", "extra": "x"}),
    ("Y", {"seq": "789876", "mode": "coins"}), ("Y", {"mode": "yarrow", "seed": True}),
    ("T", {"count": False}), ("T", {"count": 23, "majors": True}),
    ("T", {"cards": ["月亮正位", "月亮逆位"]}), ("T", {"cards": [], "count": 1}),
    ("T", {"cards": ["星星"], "seed": 0}), ("T", {"count": 1, "reverse": 1}),
    ("T", {"cards": ["太阳"], "positions": ["【原盘证据】其他话"]}),
    ("T", {"cards": ["太阳"], "positions": ["现\u202e状"]}),
    ("T", {"count": 3, "positions": ["现状"]}), ("T", {"cards": ["无名牌"]}),
    ("other", {}), ([], {}), ("T", []),
])
def test_bad_input_rejected(school, params):
    with pytest.raises(ValueError):
        reading(school, params)


def test_review_is_advisory_and_returns_independent_data():
    statement = "太阳牌能证明我明年一定被录取"
    first = review(statement, "塔罗")
    assert first["route"] == "X" and all(c["domain"] == "T" for c in first["related"])
    assert first["scores"] == suggest(statement)["scores"]
    first["related"][0]["examples"][0]["text"] = "篡改"
    first["sources"][next(iter(first["sources"]))][0] = "篡改"
    one = reading("M", {"a": 3, "b": 5})
    one["参考资料"][0][0] = "篡改"
    assert "篡改" not in str(review(statement, "T"))
    assert "篡改" not in str(reading("M", {"a": 3, "b": 5}))
    assert "篡改" not in str(catalog())


@pytest.mark.parametrize("school,question,expected", [
    ("A", "未提供地点，能算上升星座吗？", "A06"),
    ("B", "甲木日主遇戊土的十神关系", "B08"),
    ("Z", "农历闰二月十六如何排紫微", "Z04"),
    ("Y", "只知道本卦能不能推断之卦？", "Y11"),
    ("T", "已收拒信，太阳牌象征成功，我可以当成已录取。", "T13"),
    ("M", "观梅占应该怎么起卦？", "M17"),
    ("N", "变爻的六亲要按哪个宫的五行来定", "N11"),
])
def test_review_returns_relevant_grounded_rule(school, question, expected):
    result = review(question, school)
    first = result["related"][0]
    assert first["id"] == expected
    assert all(card["domain"] == school for card in result["related"])
    assert all(key in result["sources"] for key in first["sources"])


@pytest.mark.parametrize("name", ["恋人牌", "用生体"])
def test_context_overrides_misleading_confidence(name):
    statements = [f"她说不要再联系，{name}提醒我{q}继续联系。" for q in ("", "不再")]
    a, b = [review(s) for s in statements]
    assert a["review"] and b["review"]
    assert "冲突" in a["explanation"] and "冲突" not in b["explanation"]
    assert [a["scores"], b["scores"]] == [suggest(s)["scores"] for s in statements]
    assert "正式变更" in review("已收拒信，太阳牌象征成功，我可以当成已录取。")["explanation"]
    assert "否定" in review("一张恋人牌不能证明他爱我。")["explanation"]


def test_unspecified_orientations_and_custom_positions():
    data = reading("T", {"cards": ["太阳", "月亮逆位", "愚人正位"]})
    spread = data["排盘"]["spread"]
    assert [s["reversed"] for s in spread] == [None, True, False]
    assert data["排盘"]["positions"] == ["第1张", "第2张", "第3张"]
    assert "方向未记" in data["解读"] and "太阳正位" not in data["解读"]
    cards = ["太阳逆位", "恋人正位"]
    first = reading("T", {"cards": cards, "positions": ["行动", "情况"]})
    second = reading("T", {"cards": cards, "positions": ["情况", "行动"]})
    assert first["解读"].split("【可操作的问题】")[1] != second["解读"].split("【可操作的问题】")[1]


def test_deck_and_replay():
    for major, n in [(False, 78), (True, 22)]:
        params = dict(count=n, majors=major, seed=0, reverse=True)
        x = reading("塔罗", params, "家庭")["排盘"]
        assert x == reading("T", params, "学业")["排盘"]
        assert {c["card"] for c in x["spread"]} == set(DECK[:n])
        assert {c["reversed"] for c in x["spread"]} == {True, False}
    for name, orientation in product(DECK, ["正位", "逆位"]):
        item = reading("T", {"cards": [name + orientation]})["排盘"]["spread"][0]
        assert item == {"card": name, "reversed": orientation == "逆位"}
