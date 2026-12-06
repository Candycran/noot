from datetime import date
import pytest
from engine.target_math import funding, month_start, add_months

@pytest.mark.parametrize('planned,paid,balance,subtype,capacity,status',[
 (30000,0,0,'ordinary',30000,'Not Started'),
 (30000,0,10000,'ordinary',20000,'Active'),
 (30000,0,-5000,'ordinary',35000,'Active'),
 (30000,30000,0,'bill',0,'Target Met'),
 (30000,30000,-30000,'bill',0,'Target Met'),
 (30000,15000,5000,'bill',10000,'Active'),
 (30000,15000,-5000,'bill',20000,'Active'),
 (500000,0,100000,'debt',400000,'Active'),
 (500000,100000,0,'debt',400000,'Active'),
 (500000,500000,-100000,'debt',0,'Target Met'),
 (100000,0,110000,'savings',0,'Overfunded'),
 (100000,0,100000,'savings',0,'Target Met'),
 (100000,0,90000,'savings',10000,'Active'),
 (100000,20000,30000,'savings',70000,'Active'),
 (100000,40000,60000,'purchase',0,'Target Met'),
 (100000,40000,10000,'purchase',50000,'Active'),
 (900000,0,675000,'rent',225000,'Active'),
])
def test_capacity(planned,paid,balance,subtype,capacity,status):
    s=funding(planned,paid,balance,subtype)
    assert (s.capacity,s.status)==(capacity,status)

@pytest.mark.parametrize('args',[(0,0,0),(-1,0,0),(1,-1,0),(1,0,1.0),(True,0,0),(1,2,0,'debt')])
def test_invalid(args):
    with pytest.raises(ValueError): funding(*args)

def test_closed_goal():
    assert funding(100,0,60,'purchase',closed=True).capacity==0

@pytest.mark.parametrize('start,n,end',[(date(2026,12,1),1,date(2027,1,1)),(date(2028,1,31),1,date(2028,2,29)),(date(2027,1,31),1,date(2027,2,28)),(date(2026,12,1),12,date(2027,12,1))])
def test_months(start,n,end): assert add_months(start,n)==end

def test_month_start(): assert month_start(date(2026,12,6))==date(2026,12,1)
