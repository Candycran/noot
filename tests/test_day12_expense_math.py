import random
import pytest
from engine.expense_math import spending,check_payment

@pytest.mark.parametrize('amount,balance,cash,used,expected,ack',[
    (300,500,1000,0,'Healthy',False),(400,500,1000,0,'Approaching limit',False),
    (500,500,1000,0,'Approaching limit',False),(501,500,1000,0,'Exceeded budget',True),
    (100,500,50,0,'Exceeded budget',True),(1,0,0,0,'Exceeded budget',True),
    (100,-500,1000,0,'Exceeded budget',True),(1,500,-20,0,'Exceeded budget',True),
    (100,200,1000,300,'Approaching limit',False),(99,200,1000,300,'Healthy',False),
])
def test_spending(amount,balance,cash,used,expected,ack):
    s=spending(amount,balance,cash,used)
    assert s.status==expected and s.acknowledgement_required==ack
    assert s.after==balance-amount and s.cash_after==cash-amount
    assert s.category_shortfall==max(0,amount-balance) and s.cash_shortfall==max(0,amount-cash)

@pytest.mark.parametrize('amount',[0,-1,True,1.5,9_000_000_000_000_001])
def test_invalid(amount):
    with pytest.raises(ValueError):spending(amount,100,100)

@pytest.mark.parametrize('classification',['debt_repayment','rent_payment'])
def test_caps(classification):
    check_payment(classification,100,80,20)
    with pytest.raises(ValueError):check_payment(classification,100,80,21)

def test_target_limit():
    assert spending(100,1000,1000,target_paid=700,target_amount=1000).approaching
    assert not spending(100,1000,1000,target_paid=700,target_amount=1000,qualifying=False).approaching

def test_bill_can_record_actual_overpayment():
    check_payment('bill_payment',100,80,30)

def test_random_conservation():
    rng=random.Random(20261207)
    for _ in range(2000):
        a=rng.randrange(1,10**12);b=rng.randrange(-10**12,10**12);cash=rng.randrange(-10**12,10**12)
        s=spending(a,b,cash)
        assert b-s.after==a==cash-s.cash_after
        assert s.acknowledgement_required==(a>b or a>cash)
