from datetime import date,timedelta
import random
import pytest
from engine.capital_math import Movement,CapitalError,principal_state
DAY=date(2026,12,7)
def d(key='d',amount=100,seq=1,category='crypto',day=DAY):return Movement(key,'capital_deployment',category,day,seq,amount)
def r(key='r',amount=40,seq=2,category='crypto',deployment='d',day=DAY):return Movement(key,'capital_return',category,day,seq,amount,deployment)
def reverse(key,old,seq):return Movement(key,'correction_reversal',old.category,old.day,seq,old.amount,reverses=old.key)
def test_empty():assert principal_state([])['outstanding']==0
def test_deployment():assert principal_state([d()])['outstanding']==100
def test_partial():assert principal_state([d(),r()])['remaining']=={'d':60}
def test_full():assert principal_state([d(),r(amount=100)])['outstanding']==0
def test_multiple():assert principal_state([d(),r(),r('r2',60,3)])['returned']==100
def test_posting_order():assert principal_state([r(),d()])['outstanding']==60
def test_reverse_return():assert principal_state([d(),r(),reverse('rr',r(),3)])['outstanding']==100
def test_reverse_deployment():assert principal_state([d(),reverse('rd',d(),2)])['deployed']==0
def test_reverse_both():assert principal_state([d(),r(),reverse('rr',r(),3),reverse('rd',d(),4)])['outstanding']==0
def test_large():assert principal_state([d(amount=9_000_000_000_000_000),r(amount=1)])['outstanding']==8_999_999_999_999_999
@pytest.mark.parametrize('moves',[[d(),r(amount=101)],[r()],[d(),r(category='other')],[d(),r(day=DAY-timedelta(days=1))],[d(),r(),r('r2',61,3)],[d(),r(),reverse('rd',d(),3)],[d(),reverse('rd',d(),2),r(seq=3)],[d(),r(),reverse('rr',r(),3),reverse('rr2',r(),4)],[d(),r(key='d')],[d(),r(seq=1)],[d(amount=0)],[d(amount=True)]])
def test_invalid(moves):
    with pytest.raises(CapitalError):principal_state(moves)
def test_random_conservation():
    rng=random.Random(15)
    for _ in range(2000):
        a=rng.randint(1,10**12);b=rng.randint(0,a);c=rng.randint(0,a-b)
        moves=[d(amount=a)]
        if b:moves.append(r(amount=b))
        if c:moves.append(r('r2',c,3))
        s=principal_state(moves);assert s['deployed']==a and s['returned']==b+c and s['outstanding']==a-b-c
