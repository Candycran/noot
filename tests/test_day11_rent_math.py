import random
import pytest
from engine.rent_math import monthly_schedule,milestone

@pytest.mark.parametrize('annual',[1,11,12,13,90_000_000,90_000_001,9_000_000_000_000_000])
def test_exact_schedule(annual):
    rows=monthly_schedule(annual)
    assert len(rows)==12 and sum(rows)==annual
    assert max(rows)-min(rows)<=1 and tuple(sorted(rows,reverse=True))==rows

@pytest.mark.parametrize('annual',[0,-1,True,1.5,9_000_000_000_000_001])
def test_invalid_schedule(annual):
    with pytest.raises(ValueError): monthly_schedule(annual)

@pytest.mark.parametrize('amount,carry,contributions,expected_need,expected_out',[
    (75000,0,90000,75000,15000),(75000,0,60000,75000,-15000),
    (75000,15000,0,60000,-60000),(75000,-15000,0,90000,-90000),
    (75000,165000,0,0,90000),(75000,90000,0,0,15000),
    (75000,0,0,75000,-75000),(75000,25000,-10000,50000,-60000),
    (0,1,0,0,1)])
def test_milestone(amount,carry,contributions,expected_need,expected_out):
    m=milestone(amount,carry,contributions)
    assert m.scheduled_need==expected_need and m.carry_out==expected_out and m.remaining==max(0,-expected_out)

def test_multi_month_carry():
    carry=0
    for f,expected in [(240000,165000),(0,90000),(0,15000)]:
        carry=milestone(75000,carry,f).carry_out
        assert carry==expected
    assert milestone(75000,carry,0).scheduled_need==60000

def test_random_conservation():
    rng=random.Random(11)
    for _ in range(2000):
        annual=rng.randrange(1,10**12); opening=rng.randrange(-10**8,10**8)
        flows=[rng.randrange(-10**8,10**10) for _ in range(12)]
        carry=opening
        for a,f in zip(monthly_schedule(annual),flows): carry=milestone(a,carry,f).carry_out
        assert carry==opening+sum(flows)-annual
