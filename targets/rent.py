"""Annual rent schedule; invoked only under the shared financial owner lock for writes."""
from django.core.exceptions import ValidationError
from django.db.models import Q
from engine.rent_math import monthly_schedule, milestone
from engine.target_math import add_months
from finance.models import RentMonth, LedgerEntry


def schedule(cycle):
    """Validate existing schedule, or initialize all twelve rows. Caller holds lock."""
    from .services import checked
    amounts=monthly_schedule(cycle.planned_minor)
    rows=list(cycle.rent_months.order_by('month_index'))
    if not rows:
        rows=[checked(RentMonth(annual_cycle=cycle,month_index=i+1,
                  start_date=add_months(cycle.start_date,i),end_date_exclusive=add_months(cycle.start_date,i+1),
                  planned_minor=a,carry_in_minor=cycle.opening_minor if i==0 else 0)) for i,a in enumerate(amounts)]
        return rows, True
    if len(rows)!=12 or any((m.month_index,m.start_date,m.end_date_exclusive,m.planned_minor)!=(i+1,add_months(cycle.start_date,i),add_months(cycle.start_date,i+1),amounts[i]) for i,m in enumerate(rows)):
        raise ValidationError('Invalid rent schedule; reconciliation required.')
    return rows,False


def contributions(month):
    """Net allocation funding only. Actual rent payments are deliberately excluded."""
    cycle=month.annual_cycle
    qs=LedgerEntry.objects.filter(rent_month=month,target_cycle=cycle,category=cycle.target.category,event__user_id=cycle.target.user_id)
    # Opening cash is represented once via the cycle opening balance. Post-start
    # opening cash / explicit reallocation into rent are handled as funding if attributed.
    return sum(qs.filter(Q(event__kind__in=('income','opening_cash','internal_reallocation'),entry_kind__in=('allocation','opening','opening_cash','reallocation'))|Q(event__kind='correction_reversal',reverses_entry__event__kind__in=('income','opening_cash','internal_reallocation'),reverses_entry__entry_kind__in=('allocation','opening','opening_cash','reallocation'))).values_list('signed_delta_minor',flat=True))


def advance(cycle,today):
    """Persist elapsed months exactly once; keep unpaid annual cycle overdue."""
    from .services import checked, state, close_cycle
    if cycle.status=='closed': return 0
    rows,created=schedule(cycle); changed=int(created)
    carry=cycle.opening_minor
    for m in rows:
        if m.closed_funding_minor is not None:
            if m.carry_in_minor!=carry or m.carry_out_minor!=carry+m.closed_funding_minor-m.planned_minor:
                raise ValidationError('Rent carry history does not reconcile.')
            carry=m.carry_out_minor; continue
        if m.start_date>today: break
        if m.carry_in_minor!=carry:
            m.carry_in_minor=carry; changed+=1
            checked(m)
        if m.end_date_exclusive>today: break
        f=contributions(m); s=milestone(m.planned_minor,carry,f)
        m.closed_funding_minor=f; m.carry_out_minor=s.carry_out; checked(m)
        carry=s.carry_out; changed+=1
    if cycle.end_date_exclusive<=today:
        if state(cycle).paid>=cycle.planned_minor:
            close_cycle(cycle); changed+=1
        elif cycle.status!='overdue':
            cycle.status='overdue'; checked(cycle); changed+=1
    return changed


def display_rows(cycle,today):
    """Read-only projection, even before a legacy cycle has been initialized."""
    rows={m.month_index:m for m in cycle.rent_months.all()}
    carry=cycle.opening_minor; out=[]
    for i,a in enumerate(monthly_schedule(cycle.planned_minor),1):
        start=add_months(cycle.start_date,i-1); end=add_months(start,1); m=rows.get(i)
        if start>today:
            out.append(dict(index=i,start=start,planned=a,future=True)); continue
        closed=m is not None and m.closed_funding_minor is not None
        f=m.closed_funding_minor if closed else contributions(m) if m else 0
        s=milestone(a,carry,f)
        out.append(dict(index=i,start=start,planned=a,carry_in=carry,need=s.scheduled_need,contributions=f,remaining=s.remaining,carry_out=s.carry_out,closed=closed,future=False))
        carry=s.carry_out
    return out
