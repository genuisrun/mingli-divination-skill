"""独立历表示例、同刻不变性、换日、投影和角距。来源见 data/extra_sources.json。"""
import math
import numpy as np
import pytest
from lib.charts import western, ephemeris, pillars, lunar_to_solar, instant
from lib.astro_pairs import phase, compare
from lib.core import short


def test_solar_terms_hko():
    early=pillars("2024-02-04T16:26+08:00")
    late=pillars("2024-02-04T08:28Z")
    assert early["pillars"][:2]==["癸卯","乙丑"]
    assert late["pillars"][:2]==["甲辰","丙寅"]
    assert early["next_jie"][0]==late["previous_jie"][0]=="立春"
    assert early["notes"] and late["notes"]
    assert early["lunar_year"]==late["lunar_year"]==2023
    assert early["pillars"][2:]==late["pillars"][2:]


def test_hko_leap_month():
    assert lunar_to_solar(2023,2,1,True)=="2023-03-22"
    assert lunar_to_solar(2023,2,1,False)=="2023-02-20"
    s=pillars("2023-03-22T12:00+08:00")
    assert s["leap_month"] and s["lunar_day"]==1 and s["lunar_month"]==2
    assert s["pillars"][2:] == ["己卯","庚午"]
    with pytest.raises(ValueError):
        lunar_to_solar(2024,2,1,True)
    with pytest.raises(ValueError):
        lunar_to_solar(2023,2,30,True)


@pytest.mark.parametrize("value",["2022-01-01T00:00", "2020-10-15T08:00+14:01","2020-02-30T00:00Z",None])
def test_unknown_offset(value):
    with pytest.raises(ValueError):
        instant(value)


def test_hour_rolls_and_true_time():
    late="1999-12-31T23:35+08:00"
    assert pillars(late)["pillars"][2:]==["丁巳","庚子"]
    assert pillars(late,roll=23)["pillars"][2:]==["戊午","壬子"]
    assert pillars(late,longitude=105)["pillars"][3].endswith("亥")
    assert pillars(late,longitude=105)["pillars"][:2]==pillars(late)["pillars"][:2]
    assert len(pillars(late,gender="女")["luck"]["pillars"])==8
    assert pillars(late,gender="女")["luck"]["direction"]!=pillars(late,gender="男")["luck"]["direction"]
    for bad in [{"roll":False},{"longitude":True},{"gender":"?"}]:
        with pytest.raises(ValueError):pillars(late,**bad)


@pytest.mark.parametrize("day,angle",[("03-20T03:06Z",0),("06-20T20:51Z",90),("09-22T12:44Z",180),("12-21T09:20Z",270)])
def test_usno_2024_seasons(day,angle):
    sun=western("2024-"+day)["bodies"]["太阳"]["longitude"]
    assert short(sun,angle)<.001


def test_swiss_table_j2000_midnight():
    # 2000 年 1 月 1 日 0 时 UT，星历表取到分，允许一角分。
    degrees={"太阳":279+51/60+33/3600,"月亮":217+18/60,"水星":271+7/60,"金星":240+58/60,"火星":327+35/60,
          "木星":25+14/60,"土星":40+24/60,"天王星":314+47/60,"海王星":303+11/60,"冥王星":251+26/60}
    chart=western("2000-01-01T00:00Z")
    assert set(chart["bodies"])==set(degrees)
    for name,expected in degrees.items():
        assert short(chart["bodies"][name]["longitude"],expected)<1/60,name
    assert "ascendant" not in chart and all("house" not in b for b in chart["bodies"].values())


@pytest.mark.parametrize("lat,lon",[(51.48,0),(-25,151),(25,113),(77,40),(-79,-90)])
def test_asc_mc_physical_plane(lat,lon):
    # 独立向量路径。将黄道位置转回地平坐标，确认地平高度和东西方向。
    from skyfield.api import wgs84
    from skyfield.framelib import ecliptic_frame
    d="2000-01-01T12:00Z"
    c=western(d,lat,lon)
    t=ephemeris()[1].from_datetime(instant(d))
    matrix=wgs84.latlon(lat,lon).rotation_at(t) @ ecliptic_frame.rotation_at(t).T
    def horizon(point):
        angle=math.radians(c[point][0])
        return matrix @ np.array([math.cos(angle),math.sin(angle),0])
    north,east,up=horizon("ascendant")
    assert abs(up)<2e-8 and east>0
    assert abs(horizon("midheaven")[1])<2e-8
    assert all(1<=x["house"]<=12 for x in c["bodies"].values())


def test_location_and_timezone():
    assert western("2021-12-31T21:00Z")==western("2022-01-01T06:00+09:00")
    assert pillars("2021-12-31T21:00Z")==pillars("2022-01-01T06:00+09:00")
    for kwargs in [dict(lat=0),dict(lon=5),dict(lat=90,lon=0),dict(lat=89,lon=-181)]:
        with pytest.raises(ValueError):western("2021-12-31T21:00Z",**kwargs)


def test_synastry_involution():
    a={"iso":"1984-09-11T08:40Z","lat":31,"lon":121}
    b={"iso":"1992-02-10T07:00-05:00","lat":-33,"lon":-70}
    ab=compare(a,b)
    ba=compare(b,a)
    assert ab["other_in_base"]==ba["base_in_other"]
    assert ba["other_in_base"]==ab["base_in_other"]
    assert len(ab["cross"])>0 and ab["pairs_checked"]==144
    assert {(*r["pair"],r["aspect"]) for r in ab["cross"]}=={(*reversed(r["pair"]),r["aspect"]) for r in ba["cross"]}
    assert not any("phase" in x for x in ab["cross"])
    missing=compare(a,b["iso"])
    assert missing["base_in_other"] is None and len(missing["other_in_base"])==10


def test_moving_only():
    d="2012-01-11T10:20Z"
    c=compare("1998-02-10T08:50Z",d,"transit")
    assert c["cross"] and c["pairs_checked"]==100 and c["other_in_base"] is None
    ahead=western("2012-01-11T10:21Z")["bodies"]
    for hit in c["cross"]:
        a,b=hit["pair"]
        error=abs(short(c["base"]["bodies"][a]["longitude"],ahead[b]["longitude"])-hit["nearest"])
        assert hit["phase"]==("趋近" if error<hit["error"] else "分离")
    assert phase(1,359,1,0)=="趋近"
    assert phase(1,359,-1,0)=="分离"
    assert phase(0,181,-1,180)=="趋近"
    assert phase(0,179,-1,180)=="分离"
    assert phase(0,180,1,180)=="近精确"
    assert phase(0,91,.0001,90)=="暂不定向"
    with pytest.raises(ValueError):compare(d,{"iso":d,"lat":0,"lon":1},"transit")
