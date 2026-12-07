from datetime import date
import random
import pytest
from engine.dashboard_math import Envelope, Event, Entry, ReportError, report, chart_parts, months

START=date(2026,12,1); END=date(2027,1,1)
C=[Envelope('living','living','living',True),Envelope('savings','savings','savings',False),Envelope('unallocated','unallocated','unallocated',False)]
def calc(events=(),entries=(),cats=C,start=START,end=END):return report(cats,events,entries,start,end)

def test_empty():
    r=calc();assert r['cash']==r['spendable']==r['protected']==0 and not r['allocated']

def test_protected_and_deficits():
    r=calc([Event('i','income',START,100),Event('e','expense',START,40)],[Entry('i','living',30),Entry('i','savings',70),Entry('e','living',-40)])
    assert (r['cash'],r['protected'],r['spendable'],r['deficit'])==(60,70,0,10)

def test_deficit_elsewhere_reduces_spendable():
    r=calc([Event('i','income',START,100),Event('e','expense',START,20)],[Entry('i','living',100),Entry('e','savings',-20)])
    assert r['spendable']==80 and r['deficit']==20

def test_history_does_not_change_current_cash():
    e=[Event('a','income',date(2026,11,1),100),Event('b','expense',START,20)]
    l=[Entry('a','living',100),Entry('b','living',-20)]
    r=calc(e,l);old=calc(e,l,start=date(2026,11,1),end=START)
    assert r['cash']==old['cash']==80 and r['period']['income']==0 and old['period']['income']==100

def test_deployment_separate():
    r=calc([Event('i','income',START,100),Event('d','capital_deployment',START,30),Event('e','expense',START,5),Event('r','capital_return',START,10)],[Entry('i','living',100),Entry('d','living',-30),Entry('e','living',-5),Entry('r','living',10)])
    assert r['cash']==75 and r['period']['expense']==5 and r['period']['capital_deployment']==30 and r['period']['capital_return']==10

def test_reversal():
    r=calc([Event('a','income',START,100),Event('b','income',START,100,True)],[Entry('a','living',100),Entry('b','living',-100)])
    assert r['cash']==0 and sum(r['allocated'].values())==0 and r['period']['income']==0

def test_child_aggregate():
    cats=[Envelope('food','living','living',True),Envelope('bus','living','living',True)]
    r=calc([Event('a','income',START,100)],[Entry('a','food',40),Entry('a','bus',60)],cats)
    assert r['allocated']=={'living':100} and r['cash']==100

def test_unallocated_uses_saved_flag():
    r=calc([Event('a','income',START,100)],[Entry('a','unallocated',100)])
    assert r['protected']==100 and r['spendable']==0
    r=calc([Event('a','income',START,100)],[Entry('a','unallocated',100)],[Envelope('unallocated','unallocated','unallocated',True)])
    assert r['protected']==0 and r['spendable']==100

def test_opening_and_transfer_not_income():
    r=calc([Event('o','opening_cash',START,100),Event('t','internal_reallocation',START,20)],[Entry('o','living',100),Entry('t','living',-20),Entry('t','savings',20)])
    assert r['cash']==100 and r['period']['income']==0 and r['protected']==20

@pytest.mark.parametrize('lines',[[],[Entry('a','living',99)],[Entry('a','foreign',100)],[Entry('a','living',-100)],[Entry('foreign','living',100)]])
def test_invalid_journal(lines):
    with pytest.raises(ReportError):calc([Event('a','income',START,100)],lines)

@pytest.mark.parametrize('values,expected',[([1,1,1],[3334,3333,3333]),([0,0],[]),([1,-1],None),([100],[10000]),([10**30,10**30],[5000,5000])])
def test_chart(values,expected):assert chart_parts(values)==expected

def test_month_boundary():assert months(date(2027,1,1))==[date(2026,m,1) for m in range(8,13)]+[date(2027,1,1)]

def test_large_integer_no_overflow():
    n=10**30;r=calc([Event('i','income',START,n)],[Entry('i','living',n)])
    assert r['cash']==n and r['allocated']['living']==n

def test_random_conservation():
    rng=random.Random(13)
    for i in range(2000):
        a,b,c,d=[rng.randrange(1,10**12) for _ in range(4)]
        r=calc([Event('i','income',START,a+b),Event('e','expense',START,c+d)],[Entry('i','living',a),Entry('i','savings',b),Entry('e','living',-c),Entry('e','savings',-d)])
        assert r['cash']==a+b-c-d and r['spendable']==max(0,min(max(0,a-c),r['cash']-max(0,b-d)))
        assert sum(chart_parts([a,b]))==10000
