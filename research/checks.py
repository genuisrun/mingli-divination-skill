"""核对规则、词表、联合推演与主题迁移。与模型文本分类的得分分开报告。"""
from itertools import product
from collections import Counter
from .core import ASSETS, RESULTS, DECK, HEX, decode, read, dump, god, cycle
from lib.catalog import catalog, motifs, TOPICS, SCHOOLS
from lib.session import reading, run
from lib.bridges import bridge
from lib.voices import yi_focus
from lib import meihua, najia
from .validate import require, probe_check

# 独立按《周易》总目上卦横向、下卦纵向的常见八卦次序整理，和数值解码表的排序不同。
PREHEAVEN="乾兑离震巽坎艮坤"
HEXMATRIX=[
 "乾 夬 大有 大壮 小畜 需 大畜 泰",
 "履 兑 睽 归妹 中孚 节 损 临",
 "同人 革 离 丰 家人 既济 贲 明夷",
 "无妄 随 噬嗑 震 益 屯 颐 复",
 "姤 大过 鼎 恒 巽 井 蛊 升",
 "讼 困 未济 解 涣 坎 蒙 师",
 "遁 咸 旅 小过 渐 蹇 艮 谦",
 "否 萃 晋 豫 观 比 剥 坤"]


def exhaustive_hex():
    def name(bits):
        # 先天数从乾至坤，与从下向上作为高到低位的三位二进制值相反。
        bottom,top=(7-int(bits[i:i+3],2) for i in (0,3))
        return HEXMATRIX[bottom].split()[top]
    pairs=set()
    moved=Counter()
    for nums in product("6789",repeat=6):
        seq="".join(nums)
        first=name("".join("1" if n in "79" else "0" for n in seq))
        after=name("".join("0" if n in "89" else "1" for n in seq))
        move=[j for j,n in enumerate(seq,1) if n in "69"]
        d=decode(seq)
        n=najia.chart(seq)
        require(first==d["base"]["name"]==n["本卦"]["卦名"] and after==d["changed"]["name"]==n["之卦"]["卦名"]
                and move==d["moving"]==n["动爻"],seq+" 两路不一致")
        require(n["本卦"]["世爻"]!=n["本卦"]["应爻"] and abs(n["本卦"]["世爻"]-n["本卦"]["应爻"])==3,"世应间隔")
        pair=(first,after)
        require(pair not in pairs,"不同爻序映到同一卦对")
        pairs.add(pair)
        focus=yi_focus(d)
        k=len(move)
        if k in (1,2):require(focus[0]==(first,max(move)),"本卦主读")
        if k in (4,5):require(focus[0]==(after,min(set(range(1,7))-set(move))),"之卦主读")
        if k==3:require(focus==[(first,0),(after,0)],"两卦并读")
        if k==0:require(focus==[(first,0)],"静卦主读")
        if k==6:require(focus==([(first,7)] if first in ("乾","坤") else [(after,0)]),"六动特例")
        moved[k]+=1
    require(pairs==set(product(HEX,repeat=2)),"六十四卦交叉表不完整")
    return dict(pairs=len(pairs),count_by_moves=[moved[k] for k in range(7)])


def cross_mei():
    unique=set()
    for a,b in product(range(1,25),repeat=2):
        d=meihua.chart(a,b)
        top,bot=(v%8 or 8 for v in [a,b])
        require(d["本卦"]["卦名"]==HEXMATRIX[bot-1].split()[top-1],"两数配卦")
        require(d["动爻"]==((a+b)%6 or 6),"动爻取数")
        compare=bridge("hex",numbers=[a,b],topic="合作")
        require(len(compare["各盘"])==3,"同源联算缺项")
        unique.add(tuple(d["爻值"]))
    return dict(checked=576,distinct=len(unique))


def topic_replay():
    samples=[q for q in read(ASSETS/"examples.json").values() if "inputs" in q]
    tested=0
    outcomes=[]
    for cfg in samples:
        original=run(cfg)
        texts=set()
        for topic in TOPICS:
            result=run({**cfg,"topic":topic})
            require(result["排盘"]==original["排盘"],"主题改变了盘面")
            for key in ["【原盘证据】","【可能解释】","【可操作的问题】"]:
                require(key in result["解读"],"缺少解释层级")
            require(result["参考资料"],"缺少出处")
            texts.add(result["解读"])
            tested+=1
        outcomes.append(dict(school=cfg["school"],heading=original["标题"],versions=len(texts)))
        require(len(texts)==len(TOPICS),"不同主题没有可见区分")
    return dict(total=tested,examples=outcomes)


def card_replay():
    pairs=set()
    for name,reverse in product(DECK,[False,True]):
        line=reading("T",dict(cards=[name+("逆位" if reverse else "正位")]),"家庭")
        r=line["排盘"]["spread"][0]
        require(r==dict(card=name,reversed=reverse),"牌名或方向丢失")
        item=motifs()["tarot"][name]
        require(item["reverse" if reverse else "upright"] in line["解读"],"牌义方向错误")
        pairs.add((name,reverse))
    return len(pairs)


def relationships():
    stems="甲乙丙丁戊己庚辛壬癸"
    for start in stems:
        require(len({god(start,m) for m in stems})==10 and god(start,start)=="比肩","十神关系重复")
    for i in range(60):
        d=najia.chart("777777",cycle(i))
        require(len(d["旬空"])==2 and set(d["旬空"]).isdisjoint(cycle(j)[1] for j in range(i//10*10,i//10*10+10)),"旬空")
    return dict(roles=100,day_pairs=60)


def all_checks():
    cards,refs=catalog()
    words=motifs()
    require(len(words["yi"])==len(HEX)==64 and len(words["tarot"])==len(DECK)==78,"图像库缺项")
    result=dict(cards=dict(Counter(c["domain"] for c in cards)),references=sum(url is not None for title,url in refs.values()),
        unique_links=len({url for title,url in refs.values() if url is not None}),
        probes=len(probe_check()),hex=exhaustive_hex(),mei=cross_mei(),topics=topic_replay(),
        tarot=card_replay(),relations=relationships())
    dump(RESULTS/"checks.json",result)
    return result


if __name__=="__main__":print(all_checks())
