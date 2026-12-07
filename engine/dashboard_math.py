"""Read-only financial reporting in integer minor units. No ORM dependencies."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from engine.target_math import add_months

SIGNS = {'income':1,'expense':-1,'capital_deployment':-1,'capital_return':1,'opening_cash':1,'internal_reallocation':0}

class ReportError(ValueError):
    pass

@dataclass(frozen=True)
class Envelope:
    key: object
    root: object
    role: str
    spendable: bool

@dataclass(frozen=True)
class Event:
    key: object
    kind: str  # effective kind of original event for reversal
    day: date
    amount: int
    reversal: bool = False

@dataclass(frozen=True)
class Entry:
    event: object
    category: object
    delta: int


def report(categories, events, entries, start, end):
    """Reconcile each event and calculate current cash independently of period."""
    cats={c.key:c for c in categories}; ev={e.key:e for e in events}
    balances=defaultdict(int); allocated=defaultdict(int); spent=defaultdict(int)
    event_net=defaultdict(int); period=defaultdict(int); total=defaultdict(int)
    trend=defaultdict(lambda: {'income':0,'expense':0}); counts=defaultdict(int)
    for e in ev.values():
        if e.kind not in SIGNS or type(e.amount) is not int or e.amount<=0:
            raise ReportError('Invalid journal event.')
        signed=e.amount*(-1 if e.reversal else 1)
        total[e.kind]+=signed
        trend[e.day.replace(day=1)][e.kind]=trend[e.day.replace(day=1)].get(e.kind,0)+signed
        if start<=e.day<end:
            period[e.kind]+=signed
            if not e.reversal: counts[e.kind]+=1
    for line in entries:
        if line.event not in ev or line.category not in cats or type(line.delta) is not int or line.delta==0:
            raise ReportError('Invalid journal relationship.')
        e=ev[line.event]; c=cats[line.category]
        expected=SIGNS[e.kind]*(-1 if e.reversal else 1)
        if expected and line.delta*expected<=0:
            raise ReportError('Invalid journal entry direction.')
        event_net[e.key]+=line.delta; balances[c.key]+=line.delta
        if start<=e.day<end:
            if e.kind=='income': allocated[c.root]+=line.delta
            if e.kind=='expense': spent[c.root]-=line.delta
    for e in ev.values():
        if event_net[e.key]!=e.amount*SIGNS[e.kind]*(-1 if e.reversal else 1):
            raise ReportError('Journal event does not reconcile.')
    cash=sum(balances.values()); protected=sum(max(0,balances[c.key]) for c in cats.values() if not c.spendable)
    spendable=sum(max(0,balances[c.key]) for c in cats.values() if c.spendable)
    roles=defaultdict(int); positive_roles=defaultdict(int)
    for c in cats.values():
        roles[c.role]+=balances[c.key]; positive_roles[c.role]+=max(0,balances[c.key])
    if sum(allocated.values())!=period['income'] or sum(spent.values())!=period['expense']:
        raise ReportError('Period totals do not reconcile.')
    return dict(cash=cash,protected=protected,spendable=max(0,min(spendable,cash-protected)),
                deficit=sum(-b for b in balances.values() if b<0),balances=dict(balances),roles=dict(roles),positive_roles=dict(positive_roles),
                period=dict(period),total=dict(total),allocated=dict(allocated),spent=dict(spent),trend=dict(trend),counts=dict(counts))


def months(end_month, count=6):
    return [add_months(end_month,i) for i in range(1-count,1)]


def chart_parts(values):
    """Exact 0.01% geometry. Negative values require a signed table, not a pie."""
    if any(v<0 for v in values): return None
    total=sum(values)
    if not total: return []
    parts=[divmod(v*10000,total) for v in values]
    bps=[q for q,r in parts]
    for i in sorted(range(len(values)),key=lambda i:(-parts[i][1],i))[:10000-sum(bps)]: bps[i]+=1
    return bps
