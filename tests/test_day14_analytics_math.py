from datetime import date, timedelta
import random
import pytest
from engine.analytics_math import analytics, date_range, group_exact, percent
from engine.dashboard_math import Envelope, Event, Entry, ReportError

D=date(2026,12,7); START=date(2026,12,1); END=D+timedelta(days=1)
C=[Envelope('living','living','living',True),Envelope('crypto','crypto','crypto',False),Envelope('savings','savings','savings',False),Envelope('debt','debt','debt',False)]

def calc(events=(),entries=(),meta=None,start=START,end=END):return analytics(C,events,entries,meta or {},start,end)

def test_default_period(): assert date_range('','',D)==(date(2026,7,1),END)
def test_inclusive_dates(): assert date_range('2026-12-07','2026-12-07',D)==(D,END)
@pytest.mark.parametrize('a,b',[('2026-12-01',''),('','2026-12-07'),('2026-12-08','2026-12-08'),('2026-12-07','2026-12-01'),('2025-01-01','2026-12-07'),('2026-02-30','2026-12-07'),('20261201','2026-12-07'),('1900-12-01','1901-01-01')])
def test_invalid_ranges(a,b):
    with pytest.raises(ReportError):date_range(a,b,D)

def test_366_day_limit(): assert date_range('2025-12-07','2026-12-07',D)==(date(2025,12,7),END)
def test_empty():
    r=calc();assert r['totals']['income']==r['totals']['expense']==0 and not r['sources'] and len(r['rows'])==1

def test_exact_overflow():
    assert group_exact([('a',10**30),('a',3),('b',-10**30)])=={'a':10**30+3,'b':-10**30}
    assert group_exact([(('a','b'),10**30),(('a','b'),1)])=={('a','b'):10**30+1}

def test_reject_float():
    with pytest.raises(ReportError):group_exact([('a',1.5)])

@pytest.mark.parametrize('n,d,want',[(1,3,'33.33'),(2,3,'66.67'),(-1,2,'-50.00'),(10,0,None),(10,-1,None),(0,1,'0.00')])
def test_ratio(n,d,want):assert percent(n,d)==want

def test_historical_reserve_and_capital():
    events=[Event('a','income',date(2026,11,1),100),Event('b','income',D,200),Event('c','expense',D,20),Event('d','capital_deployment',D,30),Event('e','expense',D,10)]
    lines=[Entry('a','savings',100),Entry('b','crypto',80),Entry('b','savings',50),Entry('b','debt',70),Entry('c','debt',-20),Entry('d','crypto',-30),Entry('e','savings',-10)]
    r=calc(events,lines,{'b':('Bounty',''),'c':('','debt_repayment'),'e':('','savings_withdrawal')})
    assert r['totals']['income']==200 and r['totals']['expense']==30 and r['totals']['capital_deployment']==30
    assert r['totals']['crypto_allocated']==80 and r['totals']['debt_repaid']==20 and r['sources']=={'Bounty':200}
    assert r['rows'][0]['savings_balance']==140 and r['rows'][0]['savings_movement']==40 and r['report']['cash']==240

def test_reversal():
    r=calc([Event('a','income',date(2026,11,1),100),Event('b','income',D,100,True)],[Entry('a','savings',100),Entry('b','savings',-100)],{'b':('Historic source','')})
    assert r['totals']['income']==-100 and r['sources']=={'Historic source':-100} and r['rows'][0]['savings_balance']==0

def test_prior_equal_length():
    r=calc([Event('a','income',date(2026,11,24),100),Event('b','income',date(2026,11,23),50),Event('c','income',D,20)],[Entry('a','living',100),Entry('b','living',50),Entry('c','living',20)])
    assert r['previous_start']==date(2026,11,24) and r['previous_end']==date(2026,11,30) and r['previous']['income']==100 and r['totals']['income']==20

def test_partial_months():
    r=calc(start=date(2026,11,30),end=END);assert len(r['rows'])==2 and r['rows'][0]['from_date']==date(2026,11,30) and r['rows'][1]['to_date']==D

def test_invalid_journal():
    with pytest.raises(ReportError):calc([Event('a','income',D,100)],[Entry('a','living',99)])

def test_random_exact_groups():
    rng=random.Random(14)
    rows=[(str(rng.randrange(15)),rng.randrange(-10**25,10**25)) for _ in range(2000)]
    grouped=group_exact(rows)
    assert sum(grouped.values())==sum(v for k,v in rows)
    assert all(v==sum(x for k,x in rows if k==key) for key,v in grouped.items())

from analytics.charts import figures
from engine.money import format_minor

def test_chart_exact_labels_and_empty():
    fmt=lambda n:'NGN '+format_minor(n,2)
    amount=10**25+1
    rows=[dict(month=D.replace(day=1),income=amount,expense=0)]
    items=[dict(name='<b>Test</b>',value=amount,amount=fmt(amount),color='#00F5A0')]
    charts=figures(rows,[],items,2,fmt)
    assert set(charts)=={'trend','allocation'}
    assert charts['trend']['data'][0]['customdata']==[fmt(amount)]
    assert charts['allocation']['data'][0]['customdata']==[fmt(amount)]
    assert charts['allocation']['data'][0]['labels']==['&lt;b&gt;Test&lt;/b&gt;']
    assert figures([],[],[],2,fmt)=={}

def test_negative_doughnut_suppressed():
    items=[dict(name='Adjustment',value=-20,amount='-20',color='#00F5A0')]
    assert figures([],items,items,2,str)=={}
