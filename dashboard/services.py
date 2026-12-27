"""Read-only dashboard projection over the journal, not the active allocation rules."""
from datetime import date
from django.core.exceptions import ValidationError
from engine.dashboard_math import Envelope, Event, Entry, ReportError, report, months, chart_parts
from engine.money import format_minor
from engine.target_math import add_months
from finance.models import Category, FinancialEvent, LedgerEntry, Target
from income.services import local_today
from targets.services import latest_cycle, state

COLORS={'living':'#F59E80','crypto':'#7B61FF','debt':'#FF5E7E','savings':'#60A5FA','rent':'#00F5A0','lifestyle':'#F5B942','giving':'#8A94A6','unallocated':'#CBD5E1','other':'#A99AFF'}

def selected_month(raw,today):
    if not raw: return today.replace(day=1)
    try:
        if len(raw)!=7 or raw[4]!='-': raise ValueError
        d=date.fromisoformat(raw+'-01')
        if d.year<1901 or d>today.replace(day=1): raise ValueError
        return d
    except (ValueError,TypeError): raise ValidationError('Choose a valid current or past month.')


def dashboard_context(p, raw_month=''):
    from journal.services import validate_journal_links
    validate_journal_links(p.user)
    today=local_today(p); start=selected_month(raw_month,today); end=add_months(start,1)
    def fmt(n): return f'{p.base_currency} {format_minor(n,p.minor_scale)}'
    cats=list(Category.objects.for_user(p.user).order_by('name','pk'))
    by_id={c.pk:c for c in cats}; parents={c.parent_id for c in cats if c.parent_id}
    if not parents.issubset(by_id): raise ReportError('Invalid category ownership.')
    leaves=[Envelope(c.pk,c.parent_id or c.pk,c.role,c.spendable) for c in cats if c.pk not in parents]
    journal=list(FinancialEvent.objects.for_user(p.user).select_related('reverses').order_by('-local_date','-posting_seq'))
    events=[]
    for e in journal:
        original=e.reverses if e.kind=='correction_reversal' else e
        if not original or original.user_id!=p.user_id or original.base_amount_minor!=e.base_amount_minor:
            raise ReportError('Invalid reversal ownership or amount.')
        events.append(Event(e.pk,original.kind,e.local_date,e.base_amount_minor,e.kind=='correction_reversal'))
    entries=[Entry(*row) for row in LedgerEntry.objects.filter(event__user_id=p.user_id).values_list('event_id','category_id','signed_delta_minor').iterator(chunk_size=2000)]
    result=report(leaves,events,entries,start,end)
    def breakdown(values):
        rows=[dict(name=by_id[k].name,value=v,amount=fmt(v),color=COLORS[by_id[k].role]) for k,v in values.items() if v]
        rows.sort(key=lambda r:(-r['value'],r['name']))
        parts=chart_parts([r['value'] for r in rows]); offset=0
        if parts is not None:
            for r,bps in zip(rows,parts):
                r.update(percent=f'{bps//100}.{bps%100:02d}',dash=f'{bps//100}.{bps%100:02d} {(10000-bps)//100}.{(10000-bps)%100:02d}',offset=f'-{offset//100}.{offset%100:02d}');offset+=bps
        return dict(rows=rows,chart=bool(parts),signed=parts is None)
    alloc=breakdown(result['allocated']); expenses=breakdown(result['spent'])
    trend=[]
    for m in months(start):
        r=result['trend'].get(m,{})
        trend.append(dict(month=m.strftime('%b %y'),income=r.get('income',0),expense=r.get('expense',0)))
    maximum=max([1]+[max(r['income'],r['expense']) for r in trend]); signed_trend=any(min(r['income'],r['expense'])<0 for r in trend)
    for i,r in enumerate(trend):
        ih=max(0,r['income'])*100//maximum; eh=max(0,r['expense'])*100//maximum
        r.update(x=12+i*50,ex=27+i*50,ih=ih,eh=eh,iy=112-ih,ey=112-eh,tx=26+i*50,income_text=fmt(r['income']),expense_text=fmt(r['expense']))
    target_rows=[]; bills=[]; outstanding=0; debt_reserve=0
    for t in Target.objects.for_user(p.user).filter(archived_at__isnull=True).select_related('category').order_by('name','pk'):
        if t.category_id not in by_id: raise ReportError('Invalid target ownership.')
        c=latest_cycle(t)
        if not c or c.status=='closed': continue
        s=state(c); elapsed=bool(c.end_date_exclusive and c.end_date_exclusive<=today)
        if t.subtype=='debt':
            outstanding+=max(0,s.planned-s.paid); debt_reserve+=max(0,s.balance)
        status='Period update required' if elapsed and t.kind=='monthly' else 'Overdue' if elapsed or c.status=='overdue' else s.status
        row=dict(name=t.name,kind=t.kind,subtype=t.subtype,priority=c.revision.priority,planned=fmt(s.planned),paid=fmt(s.paid),reserve=fmt(s.balance),remaining=fmt(s.remaining),outstanding=fmt(max(0,s.planned-s.paid)),status=status,payment=s.payment_status,elapsed=elapsed and t.kind=='monthly',start=c.start_date,due=c.revision.due_date,progress=min(100,max(0,s.progress*100//s.planned)),funded=fmt(s.progress))
        target_rows.append(row)
        if t.subtype=='bill': bills.append(row)
    target_rows.sort(key=lambda r: (0 if r['subtype'] in ('rent','debt','savings') else 1,r['priority'],r['name']))
    bills.sort(key=lambda r: (r['priority'],r['name']))
    # Current state does not depend on the selected report month.
    recent=[]
    for e in journal:
        if not start<=e.local_date<end: continue
        if len(recent)>=8: break
        original=e.reverses if e.kind=='correction_reversal' else e
        snap=original.label_snapshot or {}; label=snap.get('source_name') or snap.get('category_name') or original.get_kind_display()
        direction={'income':1,'expense':-1,'capital_deployment':-1,'capital_return':1,'opening_cash':1}.get(original.kind,0)
        amount=direction*e.base_amount_minor*(-1 if e.kind=='correction_reversal' else 1)
        recent.append(dict(id=e.pk,day=e.local_date,description=e.description,kind=e.kind.replace('_',' '),label=label,original=f'{e.original_quantity_text} {e.currency}',amount=fmt(amount),positive=amount>0,receipt='income-receipt' if e.kind=='income' else 'expense-receipt' if e.kind in ('expense','capital_deployment') else 'capital-receipt' if e.kind=='capital_return' else 'journal-receipt' if e.kind in ('opening_cash','correction_reversal') else ''))
    period=result['period']; totals=result['total']; roles=result['roles']; positive=result['positive_roles']
    cash_movement=(period.get('income',0)-period.get('expense',0)-period.get('capital_deployment',0)
                   +period.get('capital_return',0)+period.get('opening_cash',0))
    flow=dict(income=fmt(period.get('income',0)),expense=fmt(period.get('expense',0)),
              deployed=fmt(period.get('capital_deployment',0)),returned=fmt(period.get('capital_return',0)),
              existing=fmt(period.get('opening_cash',0)),net=fmt(cash_movement))
    deficits=[dict(name=by_id[k].name,amount=fmt(v)) for k,v in result['balances'].items() if v<0]
    return dict(dashboard=dict(month=start.strftime('%Y-%m'),month_label=start.strftime('%B %Y'),today=today,prev=add_months(start,-1).strftime('%Y-%m'),next=add_months(start,1).strftime('%Y-%m') if start<today.replace(day=1) else '',current=today.strftime('%Y-%m'),income=fmt(period.get('income',0)),expenses=fmt(period.get('expense',0)),income_count=result['counts'].get('income',0),cash=fmt(result['cash']),available=fmt(result['spendable']),protected=fmt(result['protected']),deficit=fmt(result['deficit']),deficits=deficits,unallocated=fmt(roles.get('unallocated',0)),savings=fmt(positive.get('savings',0)),rent=fmt(positive.get('rent',0)),crypto=fmt(roles.get('crypto',0)),deployed=fmt(totals.get('capital_deployment',0)),period_deployed=fmt(period.get('capital_deployment',0)),returned=fmt(totals.get('capital_return',0)),outstanding_principal=fmt(totals.get('capital_deployment',0)-totals.get('capital_return',0)),debt=fmt(outstanding),debt_reserve=fmt(debt_reserve),position=fmt(result['cash']-outstanding),allocation=alloc,expense_breakdown=expenses,trend=trend,signed_trend=signed_trend,targets=target_rows[:5],bills=bills[:4],recent=recent,has_events=bool(journal),flow=flow,opening_recorded=any(e.kind=='opening_cash' for e in journal)))


def render_dashboard(request):
    from django.conf import settings
    from django.db import transaction, OperationalError
    from django.shortcuts import redirect
    from accounts.views import live_render
    from finance.models import FinancialProfile
    base=dict(section='dashboard',page_title='Dashboard',design_preview=settings.DEBUG and settings.NOOT_ENABLE_PREVIEW)
    try:
        with transaction.atomic():
            p=FinancialProfile.objects.for_user(request.user).filter(setup_complete=True).first()
            if not p: return redirect('setup')
            base['profile']=p
            raw=request.GET.get('month','')
            try: selected_month(raw,local_today(p))
            except ValidationError:
                return live_render(request,'workspace',dict(base,dashboard_error='Choose a valid current or past month.'),status=400)
            ctx=dashboard_context(p,raw)
            # SQLite uses the existing IMMEDIATE transaction mode. For other supported
            # engines, reject a read that overlaps a committed financial revision.
            if FinancialProfile.objects.get(pk=p.pk).revision!=p.revision:
                raise ReportError('Financial state changed.')
            return live_render(request,'workspace',dict(base,**ctx))
    except (ReportError,ValidationError):
        return live_render(request,'workspace',dict(base,dashboard_error='Financial summary unavailable. Reload; if this persists, reconcile your records before relying on balances.'),status=409)
    except OperationalError:
        return live_render(request,'workspace',dict(base,dashboard_error='Financial records are busy. Reload to try again.'),status=503)
