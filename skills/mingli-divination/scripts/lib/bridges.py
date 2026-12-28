"""同一份输入，沿不同的可复算路径取象。检查共享量，不对不同术语做多数表决。"""
from .session import reading, _call, _lunar_birth
from .charts import instant, BEIJING
from .validate import require

FOCUS={
    "子平八字":"日干与各柱的关系",
    "紫微斗数":"主题宫位与对宫、三合宫的配置",
    "西洋占星":"相关天体、宫位和角距",
    "梅花易数":"从报数或时间得到的体用关系",
    "周易":"由动爻数决定的主读文本",
    "六爻纳甲":"世应、六亲和动变",
}


def _combine(theme,records,check,method):
    lenses=[]
    for record in records:
        school=record["体系"]
        question=record["解读"].split("【可操作的问题】",1)[1].splitlines()[0]
        lenses.append({"体系":school,"角度":FOCUS[school],"问题":question})
    return {"主题":theme,"核对":check,"共用输入":method,
            "各自关注":lenses,"各盘":records,
            "合读":"这些读法共用同一份输入，相似的主题只记一次。若建议不一致，分别写下什么观察会支持各自的解释，再选一件成本小、可以撤回的事试做。"}


def _birth(topic="综合",iso=None,lunar=None,lat=None,lon=None,solar=False,roll=0,gender=None,leap_rule=None,orb=3):
    if (iso is None)==(lunar is None):
        raise ValueError("公历 iso 和北京时间农历 lunar 须给且只给一项")
    if lunar is not None:iso=_lunar_birth(lunar)
    if type(solar) is not bool or solar and lon is None:
        raise ValueError("太阳时开关须为布尔值，启用时需经度")
    if (lat is None)!=(lon is None):
        raise ValueError("三盘同看时地理经纬度请一起填或一起留空")
    dt=instant(iso)
    if dt.utcoffset()!=BEIJING.utcoffset(None):
        raise ValueError("三盘联算限东八区当地钟表时间。其他地区请把三种历法的输入分开确认。")
    b=reading("B",dict(iso=iso,longitude=lon if solar else None,roll=roll,gender=gender),topic)
    d=b["排盘"]
    z=reading("Z",dict(year=d["lunar_year"],month=d["lunar_month"],day=d["lunar_day"],leap=d["leap_month"],leap_rule=leap_rule,hour=dt.hour),topic)
    a=reading("A",dict(iso=iso,lat=lat,lon=lon,orb=orb),topic)
    require(dt==instant(a["排盘"]["utc"]),"UTC 对照不符")
    require(dt.date().isoformat()==_lunar_birth(dict(year=d["lunar_year"],month=d["lunar_month"],day=d["lunar_day"],
                             hour=dt.hour,minute=dt.minute,leap=d["leap_month"]))[:10],"农历往返不符")
    by=d["pillars"][0]
    zy=z["排盘"]["年干支"]
    note="公历和农历往返一致，占星 UTC 与给定时刻相同。"+f"八字立春年为{by}，紫微农历年为{zy}。"
    if by!=zy:note+="两个换年节点之间年柱会不同，分别保留。"
    return _combine(topic,[b,z,a],note,"三盘共用一个东八区时间。紫微始终用农历的钟表小时。八字是否用近似视太阳时、占星是否排宫，依各自输入决定。")


def _hex(topic="综合",numbers=None,calendar=None,seq=None,day_gz=None,month_zhi=None):
    if sum(x is not None for x in (numbers,calendar,seq))!=1:
        raise ValueError("numbers、calendar、seq 只选一种起卦来源")
    records=[]
    if seq is None:
        if numbers is not None:
            if not isinstance(numbers,list) or len(numbers)!=2:raise ValueError("请给两个报数")
            inputs=dict(a=numbers[0],b=numbers[1])
        else:
            if not isinstance(calendar,dict) or "year_zhi" not in calendar:
                raise ValueError("calendar 需要年支、月、日和时支")
            inputs=calendar
        m=reading("M",inputs,topic)
        records.append(m)
        seq=m["排盘"]["爻值"]
    y=reading("Y",{"seq":seq},topic)
    n=reading("N",dict(seq=seq,day_gz=day_gz,month_zhi=month_zhi),topic)
    r,s=y["排盘"],n["排盘"]
    require("".join(map(str,r["values"]))==s["爻序"],"纳甲与周易的原始爻序不符")
    expected=(r["base"]["number"],r["changed"]["number"],r["moving"])
    require(expected==(s["本卦"]["卦序"],s["之卦"]["卦序"],s["动爻"]),"纳甲与周易核对不符")
    if records:
        t=records[0]["排盘"]
        require(expected==(t["本卦"]["卦序"],t["变卦"]["卦序"],[t["动爻"]]),"梅花与周易核对不符")
    records.extend([y,n])
    head=f"初爻在前 {''.join(map(str,r['values']))}。本卦{r['base']['name']}、之卦{r['changed']['name']}、动爻记录一致。"
    method=("梅花起卦一次，周易和纳甲共用这组爻值。" if len(records)==3 else
            "周易和纳甲沿用给定的六爻，不重新起卦。")
    return _combine(topic,records,head,method)


def bridge(kind,**params):
    if kind=="birth":return _call(_birth,params)
    if kind=="hex":return _call(_hex,params)
    raise ValueError("kind 仅支持 birth 或 hex")
