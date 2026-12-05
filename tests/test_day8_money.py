"""Pure calculation tests; run without Django with pytest -c /dev/null."""
import random
from decimal import localcontext
import pytest
from engine.money import MAX_MINOR, MoneyError, convert, format_minor, split_minor


@pytest.mark.parametrize('asset,qty,rate,base,expected',[
    ('USDC','500','1600','NGN',80000000),
    ('USDC','500.00','1620.00','NGN',81000000),
    ('NGN','100.01','','NGN',10001),
    ('USD','100.01','1.00','USD',10001),
    ('ETH','0.000000000000000001','10000000000000000','NGN',1),
    ('BTC','0.00000001','500000','USD',1),
    ('USDC','0.000001','5000','NGN',1),  # half-up exactly 0.005 major
    ('USDT','1','0.015','USD',2),
    ('EUR','100.00','0.82','GBP',8200),
    ('NGN','90000000000000.00','1','NGN',MAX_MINOR),
])
def test_exact_conversion(asset,qty,rate,base,expected):
    with localcontext() as ctx:
        ctx.prec=4  # implementation must not rely on caller's decimal context
        assert convert(asset,qty,rate,base,2).base_minor==expected


@pytest.mark.parametrize('asset,qty,rate,base,scale',[
    ('USDC','500','','NGN',2),('USDC','500','0','NGN',2),('USDC','500','-1','NGN',2),
    ('USDC','500','NaN','NGN',2),('USDC','500','Infinity','NGN',2),('USDC','500','1e3','NGN',2),
    ('USDC','500','1.0000000000000000001','NGN',2),('NGN','100.005','','NGN',2),
    ('NGN','100.01','1.01','NGN',2),('USD','0','','USD',2),('USD','-1','','USD',2),
    ('USD','1,000','','USD',2),('USD','1e2','','USD',2),('USD','1.','1','USD',2),
    ('USD','01','1','USD',2),('USD','１２','1','USD',2),('USDC','0.0000001','100','NGN',2),
    ('ETH','0.0000000000000000001','1000','NGN',2),('BTC','0.000000001','1000','NGN',2),
    ('ETH','0.000000000000000001','1','USD',2),('NGN','90000000000000.01','','NGN',2),
    ('ETH','999999999999999999','999999999999999999','NGN',2),('DOGE','1','1','USD',2),
    ('USD','1','1','BTC',8),('USD','1','1','USD',3),('USD','1','1','USD',True),
])
def test_reject_invalid(asset,qty,rate,base,scale):
    with pytest.raises(MoneyError): convert(asset,qty,rate,base,scale)


def test_canonical_text():
    x=convert('USDC','500.000000','1600.000','NGN',2)
    assert x.quantity_text=='500' and x.rate_text=='1600'
    assert format_minor(x.base_minor,2)=='800,000.00'
    assert format_minor(-1,2)=='-0.01'


def test_deterministic_tie():
    assert split_minor(1,[('b',5000,2),('a',5000,1)])=={'b':0,'a':1}
    assert split_minor(1,[('b',5000,1),('a',5000,1)])=={'b':0,'a':1}


def test_two_level_and_default():
    root=split_minor(80000000,[('living',2500,1),('crypto',3000,2),('debt',2000,3),('savings',1000,4),('rent',1000,5),('lifestyle',300,6),('giving',200,7)])
    assert root=={'living':20000000,'crypto':24000000,'debt':16000000,'savings':8000000,'rent':8000000,'lifestyle':2400000,'giving':1600000}
    assert split_minor(root['living'],[('food',4000,1),('transport',6000,2)])=={'food':8000000,'transport':12000000}


@pytest.mark.parametrize('weights',[[],[('a',9999,1)],[('a',10001,1)],[('a',10000,1),('a',0,2)],[('a',10001,1),('b',-1,2)],[('a',10000.0,1)]])
def test_bad_split(weights):
    with pytest.raises(MoneyError): split_minor(100,weights)


def test_randomized_conservation():
    rng=random.Random(8)
    for _ in range(1000):
        cuts=[0]+sorted(rng.randrange(10001) for _ in range(6))+[10000]
        weights=[(str(i),b-a,i) for i,(a,b) in enumerate(zip(cuts,cuts[1:]))]
        amount=rng.randrange(MAX_MINOR+1)
        result=split_minor(amount,weights)
        assert sum(result.values())==amount and all(x>=0 for x in result.values())
        assert all(w!=0 or result[k]==0 for k,w,_ in weights)
        assert split_minor(amount,list(reversed(weights)))==result
