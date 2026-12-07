"""Exact spending checks. No network, database or floating point operations."""
from dataclasses import dataclass
from engine.money import MAX_MINOR

@dataclass(frozen=True)
class Spending:
    before: int
    after: int
    cash_before: int
    cash_after: int
    category_shortfall: int
    cash_shortfall: int
    approaching: bool
    used: int
    budget: int

    @property
    def acknowledgement_required(self):
        return self.category_shortfall > 0 or self.cash_shortfall > 0

    @property
    def status(self):
        return 'Exceeded budget' if self.acknowledgement_required else 'Approaching limit' if self.approaching else 'Healthy'


def spending(amount, balance, cash, period_outflow=0, target_paid=0, target_amount=0, qualifying=True):
    """80% of available period budget or qualifying target spending, whichever hits first."""
    if (any(type(x) is not int for x in (amount,balance,cash,period_outflow,target_paid,target_amount))
        or not 0 < amount <= MAX_MINOR or min(period_outflow,target_paid,target_amount)<0 or type(qualifying) is not bool):
        raise ValueError('Invalid expense calculation inputs.')
    after=balance-amount; cash_after=cash-amount
    budget=max(0,balance+period_outflow); used=period_outflow+amount
    nearing=(budget>0 and used*5>=budget*4) or (qualifying and target_amount>0 and (target_paid+amount)*5>=target_amount*4)
    return Spending(balance,after,cash,cash_after,max(0,-after),max(0,-cash_after),nearing,used,budget)


def check_payment(classification, planned, paid, amount):
    if any(type(x) is not int for x in (planned,paid,amount)) or planned<=0 or paid<0 or amount<=0:
        raise ValueError('Invalid payment state.')
    if classification in ('debt_repayment','rent_payment') and amount>max(0,planned-paid):
        raise ValueError('Payment exceeds the outstanding obligation. Record the excess separately as an ordinary expense.')
