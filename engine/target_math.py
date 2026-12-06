"""Exact funding mathematics; no persistence or implicit cash movements."""
from dataclasses import dataclass
from datetime import date
from calendar import monthrange


def month_start(day):
    return day.replace(day=1)


def add_months(day, count):
    y, m = divmod(day.year * 12 + day.month - 1 + count, 12)
    return date(y, m+1, min(day.day, monthrange(y,m+1)[1]))


@dataclass(frozen=True)
class Funding:
    planned: int
    paid: int
    balance: int
    remaining: int
    capacity: int
    progress: int
    status: str
    payment_status: str


def funding(planned, paid, balance, subtype='ordinary', *, closed=False):
    if any(type(x) is not int for x in (planned,paid,balance)) or planned <= 0 or paid < 0:
        raise ValueError('Invalid target funding state.')
    if subtype == 'debt' and paid > planned:
        raise ValueError('Debt repayments exceed original liability.')
    if subtype == 'savings':
        paid = 0
    reserve = max(balance,0)
    outstanding = max(0,planned-paid)
    progress = paid + reserve
    remaining = max(0, outstanding-reserve)
    capacity = 0 if closed or outstanding == 0 else remaining + max(0,-balance)
    status = ('Overfunded' if progress > planned else 'Target Met' if progress == planned else
              'Not Started' if progress == 0 and balance == 0 else 'Active')
    payment = ('Not applicable' if subtype == 'savings' else 'Paid' if outstanding == 0 else
               'Partially paid' if paid else 'Unpaid')
    if closed: status='Closed'
    return Funding(planned,paid,balance,remaining,capacity,progress,status,payment)
