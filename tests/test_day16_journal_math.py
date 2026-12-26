import random
import pytest
from engine.journal_math import opposite,balances_after
from engine.money import MAX_MINOR

@pytest.mark.parametrize('kind,deltas',[('income',[2,3]),('opening_cash',[5]),('capital_return',[5]),('expense',[-5]),('capital_deployment',[-5])])
def test_exact_opposite(kind,deltas):
    r=opposite(kind,5,deltas);assert r==tuple(-v for v in deltas) and sum(r)+sum(deltas)==0

@pytest.mark.parametrize('kind,amount,deltas',[('income',5,[4]),('income',5,[6,-1]),('expense',5,[5]),('opening_cash',0,[0]),('income',5,[]),('income',True,[1]),('income',1,[True]),('income',5,[0,5]),('correction_reversal',5,[5]),('internal_reallocation',5,[-5,5]),('income',MAX_MINOR+1,[MAX_MINOR+1])])
def test_invalid_original(kind,amount,deltas):
    with pytest.raises(ValueError):opposite(kind,amount,deltas)

def test_replacement_math():assert balances_after({'living':10000},[('living',5000),('living',-3500)])=={'living':11500}
def test_negative_preserved():assert balances_after({'living':1},[('living',-3)])=={'living':-2}
def test_invalid_delta():
    with pytest.raises(ValueError):balances_after({},[('a',0)])
def test_random_conservation():
    rng=random.Random(16)
    for _ in range(2000):
        deltas=[rng.randrange(1,10000000) for _ in range(rng.randrange(1,12))];initial={i:rng.randrange(-1000000,1000000) for i in range(len(deltas))}
        posted=balances_after(initial,enumerate(deltas));restored=balances_after(posted,enumerate(opposite('income',sum(deltas),deltas)))
        assert restored==initial
