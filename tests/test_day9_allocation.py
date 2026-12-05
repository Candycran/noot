import random
from dataclasses import FrozenInstanceError
import pytest
from engine.allocation import Node, Capacity, allocate, initial_split
from engine.money import MAX_MINOR, MoneyError


def nodes():
    return [Node('living',None,2500,1),Node('crypto',None,3000,2),Node('debt',None,2000,3),
            Node('savings',None,1000,4),Node('rent',None,1000,5),Node('lifestyle',None,300,6),Node('giving',None,200,7)]


def capacities(**updates):
    return {n.key:Capacity(updates.get(n.key)) for n in nodes()}


def totals(plan):
    result={}
    for line in plan.lines: result[line.destination]=result.get(line.destination,0)+line.amount
    return result


def test_default_example():
    p=allocate(80_000_000,nodes(),capacities(),{},'unallocated')
    assert totals(p)==dict(p.initial)==dict(living=20_000_000,crypto=24_000_000,debt=16_000_000,savings=8_000_000,rent=8_000_000,lifestyle=2_400_000,giving=1_600_000)


def test_direct_reserved_before_redirect():
    p=allocate(80_000_000,nodes(),capacities(debt=0,savings=15_000_000,rent=90_000_000),{None:['savings','rent','crypto']},'unallocated')
    assert totals(p)==dict(living=20_000_000,crypto=24_000_000,savings=15_000_000,rent=17_000_000,lifestyle=2_400_000,giving=1_600_000)
    assert [(x.origin,x.destination,x.amount) for x in p.lines if x.reason=='redirect']==[('debt','savings',7_000_000),('debt','rent',9_000_000)]


def test_partial_direct_and_fallback():
    p=allocate(100,nodes(),capacities(debt=3),{},'unallocated')
    assert totals(p)['debt']==3 and totals(p)['unallocated']==17
    assert next(x for x in p.lines if x.destination=='debt').reason=='capped'


def test_explicit_then_global_dedup():
    p=allocate(100,nodes(),capacities(debt=0,savings=12,rent=15),{'debt':['rent','savings'],None:['savings','rent','crypto','debt']},'u')
    assert [(x.destination,x.amount) for x in p.lines if x.origin=='debt']==[('rent',5),('savings',2),('crypto',13)]


def test_no_recursive_route():
    p=allocate(100,nodes(),capacities(debt=0,savings=10),{'debt':['savings'],'savings':['crypto']},'u')
    assert totals(p)['u']==20 and totals(p)['crypto']==30


def test_zero_share_can_receive():
    n=[Node('a',None,10000,1),Node('b',None,0,2)]
    p=allocate(17,n,{'a':Capacity(0),'b':Capacity(None)},{None:['b']},'u')
    assert totals(p)=={'b':17}


def test_all_capped():
    p=allocate(100,nodes(),capacities(**{n.key:0 for n in nodes()}),{None:['crypto']},'u')
    assert totals(p)=={'u':100}


def test_subcategories():
    n=[Node('a',None,2500,1),Node('b',None,7500,2),Node('x','a',4000,3),Node('y','a',6000,4)]
    p=allocate(400,n,{'b':Capacity(None),'x':Capacity(10),'y':Capacity(None)},{'x':['y']},'u')
    assert dict(p.initial)=={'b':300,'x':40,'y':60}
    assert totals(p)=={'b':300,'x':10,'y':90}


def test_attribution_and_immutable_result():
    p=allocate(100,[Node('a',None,10000,1)],{'a':Capacity(50,'cycle','month')},{},'u')
    assert (p.lines[0].cycle_id,p.lines[0].rent_month_id)==('cycle','month')
    assert p.lines[1].cycle_id is None
    with pytest.raises(FrozenInstanceError): p.lines[0].amount=10


@pytest.mark.parametrize('amount',[1,2,3,7,999,MAX_MINOR])
def test_exact_conservation(amount):
    p=allocate(amount,nodes(),capacities(debt=0,rent=0),{None:['savings']},'u')
    assert sum(x.amount for x in p.lines)==amount
    assert all(x.amount>0 for x in p.lines)
    assert p==allocate(amount,list(reversed(nodes())),capacities(debt=0,rent=0),{None:['savings']},'u')


@pytest.mark.parametrize('amount',[0,-1,MAX_MINOR+1,True,0.5])
def test_invalid_amount(amount):
    with pytest.raises(MoneyError): initial_split(amount,nodes())


@pytest.mark.parametrize('n', [[],[Node('a',None,9999,1)],[Node('a',None,10000,1),Node('a',None,0,2)],
    [Node('a','missing',10000,1)],[Node('a',None,10000,1),Node('b','a',10000,2),Node('c','b',10000,3)],
    [Node('a',None,10000,1),Node('b','a',5000,2)]])
def test_invalid_hierarchy_or_weights(n):
    with pytest.raises(MoneyError): initial_split(100,n)


@pytest.mark.parametrize('route',[{'debt':['debt']},{'debt':['rent','rent']},{'debt':['missing']},{'missing':['rent']}, {'debt':['rent'],'rent':['debt']},{None:['u']}])
def test_invalid_routes(route):
    with pytest.raises(MoneyError): allocate(100,nodes(),capacities(),route,'u')


@pytest.mark.parametrize('bad',[Capacity(-1),Capacity(1.5),Capacity(True),Capacity(1,None,'m')])
def test_invalid_capacity(bad):
    with pytest.raises(MoneyError): allocate(100,nodes(),capacities()|{'debt':bad},{},'u')


def test_missing_capacity_and_fallback():
    c=capacities(); del c['debt']
    with pytest.raises(MoneyError): allocate(100,nodes(),c,{},'u')
    with pytest.raises(MoneyError): allocate(100,nodes(),capacities(),{},'debt')


def test_randomized_conservation():
    r=random.Random(913)
    for _ in range(2000):
        total=r.randint(1,MAX_MINOR)
        cuts=sorted([0,10000]+[r.randint(0,10000) for _ in range(5)])
        n=[Node(str(i),None,b-a,i) for i,(a,b) in enumerate(zip(cuts,cuts[1:]))]
        keys=[v.key for v in n]
        caps={k:Capacity(r.choice([None,0,r.randint(1,total)])) for k in keys}
        route={None:r.sample(keys,r.randint(0,len(keys)))}
        p=allocate(total,n,caps,route,'u')
        t=totals(p)
        assert sum(t.values())==total
        for k in keys:
            assert sum(x.amount for x in p.lines if x.origin==k)==dict(p.initial)[k]
            assert caps[k].limit is None or t.get(k,0)<=caps[k].limit
        assert p==allocate(total,list(reversed(n)),caps,route,'u')
