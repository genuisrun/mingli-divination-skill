"""合盘比较与定点行运。只作地心角度比较，不从盘面猜测另一个人的意见。"""
from .charts import _western
from .core import aspect, signed_arc, num


def phase(fixed, moving, speed, target):
    """按有向角距的一阶变化判读，只适用于已进入指定相位容许度的两个点。"""
    arc = signed_arc(fixed, moving)
    sep = 180 if arc is None else abs(arc)
    delta = sep - target
    if abs(delta) < 1e-7:
        return "近精确"
    if abs(num(speed)) < 0.001 or arc is None or arc == 0:
        return "暂不定向"
    return "趋近" if delta * arc * speed < 0 else "分离"


def _get(spec, orb, location=True):
    if isinstance(spec, str):
        spec = {"iso": spec}
    keys = {"iso", "lat", "lon"} if location else {"iso"}
    if not isinstance(spec, dict) or "iso" not in spec or not set(spec) <= keys:
        raise ValueError("每盘需带时区的 iso，可选 lat 与 lon。" if location else "行运时刻仅需带时区的 iso。")
    return _western(**spec, orb=orb)


def _houses(owner, guest):
    if "上升点" not in owner:
        return None
    start = int(owner["上升点"] // 30)
    return {p: (int(x // 30) - start) % 12 + 1 for p,x in guest.items()}


def compare(base, other, mode="synastry", orb=3):
    if mode not in ("transit","synastry"):
        raise ValueError("mode 仅可为 transit 或 synastry")
    transit = mode == "transit"
    first, a = _get(base, orb)
    second, b = _get(other, orb, location=not transit)
    hits = []
    for key,x in a.items():
        for name,y in b.items():
            hit = aspect(x,y,orb)
            if not hit["aspect"]:
                continue
            if transit:
                body = second["bodies"][name]
                speed = 0 if body["motion"] == "近留" else body["degrees_per_day"]
                hit["phase"] = phase(x,y,speed,hit["nearest"])
            hits.append(dict(pair=[key,name],**hit))
    hits.sort(key=lambda h:(h["error"],h["pair"]))
    result = dict(mode=mode,base=first,other=second,orb=orb,cross=hits,
                  pairs_checked=len(a)*len(b),other_in_base=_houses(a,b))
    if transit:
        result["convention"] = "左列为固定本命点，右列为指定时刻的行星。趋近与分离按行运星前后一小时的平均速度估计，近留或近精确时另标。"
    else:
        result["base_in_other"] = _houses(b,a)
        result["convention"] = "甲盘和乙盘分别计算，只列跨盘相位与双向整宫落点。静态双盘不判断趋近、分离，也不计算组合中点。"
    return result
