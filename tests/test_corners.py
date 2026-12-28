"""来自盲审的边界样例，新增规则须先通过这里的回归。"""
from lib.core import aspect, decode, month_stem, god
import pytest

def test_double_nearest():
    r=aspect(0,150,3)
    assert r['tied_nearest']==[120,180]
    assert r['nearest'] is None and r['aspect'] is None and r['error']==30

def test_cross_zero():
    assert aspect(359+40/60,10/60,.5)['aspect']=='合相'

def test_fit_all_day():
    assert all(month_stem(g,'酉')=='癸酉' for g in '甲己')
    assert god('辛','庚')=='劫财'
    assert month_stem('甲','丑')=='丁丑'

def test_six_movements():
    for seq,name in [('969696','未济'),('966666','姤')]:
        assert decode(seq)['changed']['name']==name
        assert decode(seq)['guide']=='取之卦卦辞'
    assert decode('999666')['base']['name']=='泰'

def test_turn_ambiguous():
    from lib.core import signed_arc
    assert signed_arc(10,190) is None
    assert signed_arc(30,210) is None
    assert signed_arc(.5,359.5)==-1
    assert signed_arc(359,1)==2

def test_unsupported_orb():
    with pytest.raises(ValueError):
        aspect(0,60,-.1)
