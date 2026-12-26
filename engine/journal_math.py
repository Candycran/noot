"""Exact append-only journal invariants; independent of Django."""
from collections import defaultdict
from engine.dashboard_math import SIGNS
from engine.money import MAX_MINOR


def opposite(kind, amount, deltas):
    deltas=tuple(deltas)
    if kind not in SIGNS or kind=='internal_reallocation' or type(amount) is not int or not 0<amount<=MAX_MINOR:
        raise ValueError('Unsupported or invalid original event.')
    if not deltas or any(type(x) is not int or not 0<abs(x)<=MAX_MINOR or x*SIGNS[kind]<=0 for x in deltas) or sum(deltas)!=amount*SIGNS[kind]:
        raise ValueError('Original ledger does not reconcile.')
    return tuple(-x for x in deltas)


def balances_after(balances, changes):
    result=defaultdict(int,balances)
    if any(type(v) is not int for v in result.values()):raise ValueError('Invalid balance.')
    for key,delta in changes:
        if type(delta) is not int or not delta:raise ValueError('Invalid ledger movement.')
        result[key]+=delta
    return dict(result)
