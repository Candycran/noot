"""Exact cash-balance reconciliation. No market value or income is inferred."""
from dataclasses import dataclass
from engine.money import MAX_MINOR

@dataclass(frozen=True)
class Reconciliation:
    recorded: int
    verified: int
    difference: int


def reconcile(recorded, verified):
    if type(recorded) is not int or type(verified) is not int or not -MAX_MINOR <= recorded <= MAX_MINOR or not 0 <= verified <= MAX_MINOR:
        raise ValueError('Invalid recorded or verified cash balance.')
    difference = verified-recorded
    if difference <= 0:
        raise ValueError('The verified balance is not above the recorded balance. No missing cash can be added. Review prior transactions or use an eligible correction instead.')
    if difference > MAX_MINOR:
        raise ValueError('The difference exceeds the maximum supported amount.')
    return Reconciliation(recorded,verified,difference)
