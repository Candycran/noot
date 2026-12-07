"""Cost-basis principal tracking, independent of Django and exchange prices."""
from dataclasses import dataclass
from datetime import date
from collections import defaultdict

class CapitalError(ValueError): pass

@dataclass(frozen=True)
class Movement:
    key: str
    kind: str
    category: str
    day: date
    seq: int
    amount: int
    deployment: str = ''
    reverses: str = ''


def principal_state(movements):
    """Validate posted order, return caps and exact reversals. No market valuation."""
    seen={}; reversed_keys=set(); deployments={}; returned=defaultdict(int); seqs=set()
    for m in sorted(movements,key=lambda x:x.seq):
        if (not m.key or m.key in seen or type(m.seq) is not int or m.seq<=0 or m.seq in seqs
                or type(m.amount) is not int or m.amount<=0 or type(m.day) is not date or not m.category):
            raise CapitalError('Invalid capital journal movement.')
        seqs.add(m.seq)
        if m.kind=='capital_deployment':
            if m.deployment or m.reverses: raise CapitalError('Invalid deployment reference.')
            deployments[m.key]=m
        elif m.kind=='capital_return':
            d=deployments.get(m.deployment)
            if (not d or d.key in reversed_keys or m.category!=d.category or m.day<d.day or m.reverses
                    or returned[d.key]+m.amount>d.amount):
                raise CapitalError('Principal return exceeds or does not match its deployment.')
            returned[d.key]+=m.amount
        elif m.kind=='correction_reversal':
            old=seen.get(m.reverses)
            if (not old or old.key in reversed_keys or old.kind=='correction_reversal' or m.deployment
                    or m.category!=old.category or m.amount!=old.amount or m.day!=old.day):
                raise CapitalError('Invalid capital reversal.')
            if old.kind=='capital_deployment':
                if returned[old.key]: raise CapitalError('Reverse dependent returns before deployment.')
            else: returned[old.deployment]-=old.amount
            reversed_keys.add(old.key)
        else: raise CapitalError('Unknown capital movement.')
        seen[m.key]=m
    remaining={k:d.amount-returned[k] for k,d in deployments.items() if k not in reversed_keys}
    deployed=sum(d.amount for k,d in deployments.items() if k not in reversed_keys)
    returns=sum(returned[k] for k in remaining)
    if deployed-returns!=sum(remaining.values()): raise CapitalError('Capital does not reconcile.')
    return dict(remaining=remaining,deployed=deployed,returned=returns,outstanding=deployed-returns,reversed=reversed_keys)
