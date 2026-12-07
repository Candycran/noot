"""Exact, read-only analytics over reconciled journal records."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, localcontext, ROUND_HALF_UP
import pandas as pd
from engine.dashboard_math import report, ReportError, chart_parts
from engine.target_math import add_months


def date_range(start, end, today):
    """Inclusive date inputs; exclusive internal end. Default six calendar months."""
    if not start and not end:
        return add_months(today.replace(day=1), -5), today + timedelta(days=1)
    try:
        a, b = date.fromisoformat(start), date.fromisoformat(end)
        if start != a.isoformat() or end != b.isoformat() or not date(1901,1,1)<=a<=b<=today or (b-a).days>=366:
            raise ValueError
        return a, b+timedelta(days=1)
    except (ValueError, TypeError, OverflowError):
        raise ReportError('Choose a valid date range of at most 366 days, ending no later than today.')


def group_exact(rows):
    """Pandas grouping, Python integer addition, no int64 or float monetary coercion."""
    rows=list(rows)
    if not rows: return {}
    if any(type(v) is not int for _,v in rows): raise ReportError('Invalid monetary value.')
    frame=pd.DataFrame({'key':pd.Series([k for k,_ in rows],dtype=object),
                        'minor':pd.Series([v for _,v in rows],dtype=object)})
    return {key:sum(int(v) for v in group['minor']) for key,group in frame.groupby('key',sort=False,dropna=False)}


def percent(n,d):
    if d<=0: return None
    with localcontext() as ctx:
        ctx.prec=max(50,len(str(abs(n)))+len(str(abs(d)))+10)
        return str((Decimal(n)*100/Decimal(d)).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP))


def analytics(categories, events, entries, metadata, start, end):
    """Metadata maps event key to (historic source label, classification)."""
    categories,events,entries=list(categories),list(events),list(entries)
    r=report(categories,events,entries,start,end)
    prev=start-(end-start)
    prior=report(categories,events,entries,prev,start)
    cats={c.key:c for c in categories}; ev={e.key:e for e in events}
    monthly=[]; sources=[]; classes=[]; roles=[]; reserve=[]
    def month(d): return d.replace(day=1)
    for e in events:
        if not start<=e.day<end: continue
        label,classification=metadata.get(e.key,('Unknown source','Unclassified'))
        signed=e.amount*(-1 if e.reversal else 1)
        monthly.append(((month(e.day),e.kind),signed))
        if e.kind=='income': sources.append((label,signed))
        if e.kind=='expense':
            classes.append((classification,signed))
            if classification=='debt_repayment': monthly.append(((month(e.day),'debt_repaid'),signed))
    opening=0
    for line in entries:
        e=ev[line.event]; c=cats[line.category]
        if c.role=='savings' and e.day<start: opening+=line.delta
        if not start<=e.day<end: continue
        if e.kind=='income':
            roles.append((c.role,line.delta))
            if c.role in ('crypto','rent','savings'): monthly.append(((month(e.day),c.role+'_allocated'),line.delta))
        if c.role=='savings': reserve.append((month(e.day),line.delta))
    sums=group_exact(monthly); source_totals=group_exact(sources); class_totals=group_exact(classes); role_totals=group_exact(roles); changes=group_exact(reserve)
    rows=[]; m=month(start); balance=opening
    keys=('income','expense','capital_deployment','capital_return','debt_repaid','crypto_allocated','rent_allocated','savings_allocated')
    while m<end:
        row={k:sums.get((m,k),0) for k in keys}; balance+=changes.get(m,0)
        row.update(month=m,from_date=max(m,start),to_date=min(add_months(m,1),end)-timedelta(days=1),savings_movement=changes.get(m,0),savings_balance=balance)
        rows.append(row);m=add_months(m,1)
    totals={k:sum(row[k] for row in rows) for k in keys}
    for k in ('income','expense','capital_deployment','capital_return'):
        if totals[k]!=r['period'].get(k,0): raise ReportError('Analytics period does not reconcile.')
    if sum(source_totals.values())!=totals['income'] or sum(class_totals.values())!=totals['expense'] or sum(role_totals.values())!=totals['income']:
        raise ReportError('Analytics breakdown does not reconcile.')
    return dict(report=r,previous=prior['period'],previous_start=prev,previous_end=start-timedelta(days=1),rows=rows,totals=totals,sources=source_totals,classes=class_totals,roles=role_totals)
