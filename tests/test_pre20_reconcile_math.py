"""Standalone exact monetary reconciliation tests, no Django dependency."""
import pytest
from engine.money import MAX_MINOR
from engine.reconcile_math import reconcile

@pytest.mark.parametrize('recorded,verified,expected',[
 (0,1000000,1000000),(1000000,2000000,1000000),(-500000,500000,1000000),
 (300000,300001,1),(1500000,2500000,1000000),(-1,0,1),
 (0,MAX_MINOR,MAX_MINOR),(300,999,699),(10000,10001,1),
 (100,101,1),(-100,0,100),(-1000,5000,6000),
])
def test_positive_adjustments(recorded,verified,expected):
    result=reconcile(recorded,verified)
    assert result.difference==expected
    assert result.recorded+result.difference==result.verified

@pytest.mark.parametrize('recorded,verified',[
 (0,0),(100,100),(101,100),(-1,-2),(1,-1),
 (0,MAX_MINOR+1),(-MAX_MINOR,MAX_MINOR),(MAX_MINOR+1,2),
 (False,20),(2,True),(3.5,20),('1',20),
])
def test_invalid_or_already_recorded(recorded,verified):
    with pytest.raises(ValueError):reconcile(recorded,verified)


def test_randomized_conservation():
    import random
    rng=random.Random(20261227)
    for _ in range(2000):
        verified=rng.randrange(1,1_000_000_000)
        recorded=rng.randrange(-1_000_000_000,verified)
        result=reconcile(recorded,verified)
        assert recorded+result.difference==verified
        assert result.difference>0
