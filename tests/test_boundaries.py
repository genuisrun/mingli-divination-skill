"""针对历算、换座和占筮取读的边界复核。"""
from collections import Counter
from itertools import product

import pytest

from lib.astro_pairs import compare
from lib.charts import western, pillars
from lib.core import cast, decode
from lib.session import reading
from lib.voices import yi_passages


@pytest.mark.parametrize("ts", ["0001-01-01T00:00+14:00", "9999-12-31T23:59:59-14:00"])
@pytest.mark.parametrize("chart", [western, pillars])
def test_bad_instant_is_a_validation_error(ts, chart):
    with pytest.raises(ValueError):
        chart(ts)


def test_huge_coordinate():
    with pytest.raises(ValueError):
        pillars("2000-01-01T12:00Z", longitude=10**500)
    with pytest.raises(ValueError):
        western("2000-01-01T12:00Z", orb=10**500)


@pytest.mark.parametrize("iso,expected,limit", [
    ("1973-03-20T18:12:25Z", "双鱼座", 360),
    ("2022-12-21T21:48:13Z", "射手座", 270),
    ("2024-03-20T03:06Z", "双鱼座", 360),
])
def test_ingress_rounding(iso, expected, limit):
    record = reading("A", {"iso": iso})
    sun = record["排盘"]["bodies"]["太阳"]
    assert 29.999 <= sun["degree"] < 30 and sun["sign"] == expected
    assert limit - .001 <= sun["longitude"] < limit
    assert "30.000°" not in record["解读"] and "尚未换座" in record["解读"]


def test_axis_rounding_and_near_station():
    r = reading("A", dict(iso="2000-01-01T12:00:00Z", lat=0, lon=-10.458555843954883), "事业")
    assert r["排盘"]["ascendant"][0] < 360
    assert 269.9999 < r["排盘"]["midheaven"][0] < 270
    assert "射手座" in r["解读"] and "尚未换座" in r["解读"]
    result = compare("1992-01-01T00:00Z", "2024-05-04T19:27:05Z", "transit")
    point = result["other"]["bodies"]["冥王星"]
    assert point["motion"] == "近留"
    hit = next(q for q in result["cross"] if q["pair"] == ["金星", "冥王星"])
    assert hit["phase"] == "暂不定向"


@pytest.mark.parametrize("seq, expected", [
    ("777777", ["乾卦辞"]),
    ("778988", ["归妹九四"]),
    ("999777", ["乾卦辞", "否卦辞"]),
    ("969798", ["解九四", "解上六"]),
    ("999999", ["乾用九"]),
    ("666666", ["坤用六"]),
    ("969696", ["未济卦辞"]),
])
def test_reading_location(seq, expected):
    d = reading("Y", {"seq": seq})["排盘"]
    assert [p["name"] + p["label"] for p in d["passages"]] == expected
    assert all(p["url"].startswith("https://zh.wikisource.org/wiki/周易/") for p in d["passages"])


def test_all_passages_reachable():
    seen = set()
    for values in product(range(6, 10), repeat=6):
        result = decode(values)
        for part in yi_passages(result):
            i = part["position"]
            seen.add((part["name"], part["label"]))
            if i in range(1, 7):
                # 变卦选静爻，故所读阴阳与该位置的原始奇偶相同。
                assert ("九" if values[i-1] % 2 else "六") in part["label"]
    assert len(seen) == 64 * 7 + 2


def test_yarrow_exact_distribution(monkeypatch):
    # 穷举三次分堆的四个余数，独立逐变核验，无随机阈值。
    class Fixed:
        def __init__(self, seed):
            self.draws = iter(seed * 6)

        def randrange(self, n):
            assert n > 0 and n % 4 == 0
            return next(self.draws)

    monkeypatch.setattr("lib.core.random.Random", Fixed)
    counts = Counter()
    for seed in product(range(4), repeat=3):
        d = cast("yarrow", seed=seed)
        for trace, value in zip(d["trace"], d["values"], strict=True):
            sticks = 49
            for i, (left, right, removed) in enumerate(trace):
                assert left + right == sticks
                keep = 4 * ((left - 1) // 4 + (right - 2) // 4)
                assert sticks - keep == removed
                assert removed in ((5, 9) if i == 0 else (4, 8))
                sticks = keep
            assert sticks == value * 4
        counts[d["values"][0]] += 1
    assert counts == {6: 4, 7: 20, 8: 28, 9: 12}


def test_coin_exact_distribution(monkeypatch):
    class Fixed:
        def __init__(self, seed):
            self.coins = list(seed)

        def choices(self, values, k):
            assert tuple(values) == (2, 3) and k == 3
            return self.coins

    monkeypatch.setattr("lib.core.random.Random", Fixed)
    counts = Counter(cast("coins", seed=s)["values"][0] for s in product((2, 3), repeat=3))
    assert counts == {6: 1, 7: 3, 8: 3, 9: 1}


@pytest.mark.parametrize("mode", ["yarrow", "coins"])
def test_demo_vs_random(mode):
    case = {"mode": mode, "seed": 1234}
    first = reading("Y", case)
    assert first == reading("Y", case)
    assert "固定种子演示" in first["解读"]
    assert "固定种子" not in reading("Y", {"mode": mode})["解读"]
    lines = first["排盘"]["values"]
    copy = reading("Y", {"seq": lines})
    assert copy["排盘"]["passages"] == first["排盘"]["passages"]
    assert "trace" not in copy["排盘"]
