"""本地历算。明确日期和偏移，拒绝猜未给的上升点。不读用户目录，不自动下载星历。"""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import importlib.util
import itertools
import re
from math import sin, cos, atan2, radians, degrees, acos, hypot
from .core import *

UTC=timezone.utc
BEIJING=timezone(timedelta(hours=8))

def instant(s):
    if not isinstance(s,str) or not re.fullmatch(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d)?(?:Z|[+-](?:0\d|1[0-4]):[0-5]\d)",s):
        raise ValueError("请输入带时区偏移的公历时刻，如 2000-10-15T14:20:00+08:00")
    x=datetime.fromisoformat(s.replace('Z','+00:00'))
    if abs(x.utcoffset())>timedelta(hours=14):
        raise ValueError('时区偏移超出支持范围')
    return x

def _converted(iso, zone):
    try:
        return instant(iso).astimezone(zone)
    except OverflowError as exc:
        raise ValueError("换算后的时间超出历表范围") from exc

def solar_time(dt,longitude):
    if not -180<=num(longitude)<=180: raise ValueError("东经为正，范围 ±180°")
    utc=dt.astimezone(UTC)
    d=(utc-datetime(2000,1,1,12,tzinfo=UTC)).total_seconds()/86400
    g=radians((357.529+.98560028*d)%360)
    q=(280.459+.98564736*d)%360
    L=radians(q+1.915*sin(g)+.020*sin(2*g))
    e=radians(23.439-.00000036*d)
    ra=degrees(atan2(cos(e)*sin(L),cos(L)))
    eq=4*((q-ra+180)%360-180)
    return (utc.replace(tzinfo=None)+timedelta(minutes=4*longitude+eq)),eq

def lunar_to_solar(year,month,day,leap=False):
    from lunar_python import Lunar
    if not all(type(v) is int for v in (year,month,day)) or not (1901<=year<=2099 and 1<=month<=12 and 1<=day<=30) or type(leap) is not bool:
        raise ValueError('农历年1901至2099，月份1至12，日1至30，闰月须明确')
    try:s=Lunar.fromYmd(year,-month if leap else month,day).getSolar()
    except Exception as exc:raise ValueError("请核对农历大小月、闰月及日期") from exc
    return s.toYmd()

def pillars(iso,longitude=None,roll=0,gender=None):
    from lunar_python import Solar
    dt=_converted(iso,BEIJING)
    if not 1901<=dt.year<=2099 or type(roll) is not int or roll not in (0,23) or gender not in (None,'男','女'):
        raise ValueError("北京日期范围1901至2099，日界0或23，顺逆口径男/女可选")
    def chinese(x):
        return Solar.fromYmdHms(x.year,x.month,x.day,x.hour,x.minute,x.second).getLunar()
    l=chinese(dt)
    calendar=dt.replace(tzinfo=None)
    res=dict(standard_time=dt.isoformat(),lunar=l.toString(),lunar_year=l.getYear(),lunar_month=abs(l.getMonth()),
             leap_month=l.getMonth()<0,lunar_day=l.getDay(),roll=roll,notes=[])
    if longitude is not None:
        calendar,eq=solar_time(dt,longitude)
        res.update(apparent_time=calendar.isoformat(timespec="seconds"),equation_minutes=round(eq,3),east_longitude=longitude)
        res['notes'].append("视太阳时近似只用于日时柱，年、月按交节瞬间划分，农历日期按东八区。")
    local=chinese(calendar)
    day=local.getDayInGanZhiExact() if roll==23 else local.getDayInGanZhiExact2()
    h=hour_stem(day[0],calendar.hour,calendar.minute)
    ps=[l.getYearInGanZhiExact(),l.getMonthInGanZhiExact(),day,h]
    if calendar.hour==23:
        res['notes'].append("晚子时按所选日柱的日干起时。部分软件在零时换日时仍取次日时干。")
    if min(abs((calendar.hour*60+calendar.minute-n+720)%1440-720) for n in [0]+list(range(60,1440,120)))<=2:
        res['notes'].append("距日界或时辰交界很近，建议同时计算记录时间误差两端。")
    if abs((dt-local_datetime_beijing(l.getPrevJie().getSolar())).total_seconds())<120 or abs((dt-local_datetime_beijing(l.getNextJie().getSolar())).total_seconds())<120:
        res['notes'].append("距节令边界不足两分钟，请核对独立历书及时间误差。")
    res.update(pillars=ps,day_master=day[0],
               stem_roles=[god(day[0],p[0]) if j!=2 else '日主' for j,p in enumerate(ps)],
               hidden=[{c:god(day[0],c) for c in CANG[ZHI.index(p[1])]} for p in ps],
               previous_jie=[l.getPrevJie().getName(),l.getPrevJie().getSolar().toYmdHms()],
               next_jie=[l.getNextJie().getName(),l.getNextJie().getSolar().toYmdHms()])
    if gender:
        y=l.getEightChar().getYun(1 if gender=='男' else 0,2)
        res['luck']=dict(convention="年干阴阳与传统男女顺逆，按分钟折算，起运日期为近似值",
          direction='顺' if y.isForward() else '逆',start=y.getStartSolar().toYmdHms(),
          pillars=[v.getGanZhi() for v in y.getDaYun(9)[1:]])
    return res

def local_datetime_beijing(solar):
    return datetime.fromisoformat(solar.toYmdHms()).replace(tzinfo=BEIJING)

@lru_cache(maxsize=1)
def ephemeris():
    from skyfield.api import load,load_file
    spec=importlib.util.find_spec('skyfield_data')
    if spec is None or not spec.origin:raise ValueError("未找到本地 skyfield-data")
    # 只读取随包提供的行星星历，地球自转使用 Skyfield 内置时间表。
    kernel=Path(spec.origin).parent/'data'/'de421.bsp'
    if not kernel.is_file():raise ValueError("请提供 skyfield-data 内的 de421.bsp")
    return load_file(str(kernel)),load.timescale(builtin=True)

def rising(t,lat,lon):
    from skyfield.framelib import ecliptic_frame
    if not -90<num(lat)<90 or not -180<=num(lon)<=180:raise ValueError("经纬度越界或在极点")
    # 地平面的法向量点乘黄道向量为0。两根相差180°，选当地东向的一根。
    theta=radians((t.gast*15+lon)%360)
    phi=radians(lat)
    ec=ecliptic_frame.rotation_at(t)
    eps=acos(float(ec[2]@t.M[2]))
    a=cos(phi)*cos(theta);b=cos(phi)*sin(theta)*cos(eps)+sin(phi)*sin(eps)
    if hypot(a,b)<1e-8:raise ValueError("此刻地平与黄道几乎重合，无法稳定定上升点。")
    asc=atan2(a,-b)
    east=-sin(theta)*cos(asc)+cos(theta)*cos(eps)*sin(asc)
    if abs(east)<1e-8:raise ValueError("黄道与地平在南北方向相交，不指定东侧上升点。")
    if east<0:asc+=math.pi
    mc=atan2(sin(theta),cos(theta)*cos(eps))
    return degrees(asc)%360,degrees(mc)%360

def western(iso,lat=None,lon=None,orb=3):
    return _western(iso,lat,lon,orb)[0]

def _display_angle(x):
    """换座前最后半个单位不能显示为下一个星座的零度。"""
    rounded=round(x,6)
    return x if int(rounded//30)!=int(x//30) else rounded

def _western(iso,lat=None,lon=None,orb=3):
    """同时返回未舍入坐标，防止在跨盘比较时误判换座与相位边缘。"""
    from skyfield.framelib import ecliptic_frame
    dt=_converted(iso,UTC)
    if not 1901<=dt.year<=2052:raise ValueError("本工具DE421验证时段限1901至2052年UTC")
    if (lat is None)!=(lon is None):raise ValueError("地理经纬度须一并给出，或一起留空")
    aspect(0,0,orb)
    eph,ts=ephemeris()
    t=ts.from_datetime(dt)
    planets={"太阳":10,"月亮":301,"水星":199,"金星":299,"火星":499,"木星":5,"土星":6,"天王星":7,"海王星":8,"冥王星":9}
    obs=eph[399].at(ts.from_datetimes([dt-timedelta(hours=1),dt,dt+timedelta(hours=1)]))
    house_start=None
    res=dict(utc=dt.isoformat(),frame="DE421 地心视黄经，日期黄道，热带黄道。木星至冥王星用相应系统质心。",bodies={},aspects=[],orb=orb)
    if lat is not None:
        asc,mc=rising(t,lat,lon);house_start=int(asc//30)
        res.update(ascendant=[_display_angle(asc),zodiac(asc)[0]],midheaven=[_display_angle(mc),zodiac(mc)[0]],
                   houses='整宫制，升宫点所在星座为第一宫。MC不作第十宫宫头。',location=[lat,lon])
    else:res['houses']="无地点，不排上升点、天顶和宫位"
    lons={}
    for name,num_id in planets.items():
        _,long,_=obs.observe(eph[num_id]).apparent().frame_latlon(ecliptic_frame)
        past,here,future=map(float,long.degrees)
        speed=((future-past+180)%360-180)*12
        lons[name]=here
        r=dict(longitude=_display_angle(here),sign=zodiac(here)[0],degree=_display_angle(here%30),
               degrees_per_day=round(speed,6),motion='近留' if abs(speed)<.001 else ('逆' if speed<0 else '顺'))
        if house_start is not None:r['house']=(int(here//30)-house_start)%12+1
        res['bodies'][name]=r
    for a,b in itertools.combinations(lons,2):
        z=aspect(lons[a],lons[b],orb)
        if z['aspect']:res['aspects'].append(dict(pair=[a,b],**z))
    if lat is not None:
        lons.update(上升点=asc,天顶=mc)
    return res,lons
