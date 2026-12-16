"""Account-scoped reporting and presentation-only Plotly charts."""
from datetime import timedelta
from analytics.charts import figures
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction, OperationalError
from django.shortcuts import redirect
from accounts.views import live_render
from dashboard.services import COLORS
from engine.analytics_math import analytics, date_range, percent
from engine.dashboard_math import Envelope, Event, Entry, ReportError, chart_parts
from engine.money import format_minor
from finance.models import Category, FinancialEvent, FinancialProfile, LedgerEntry, RuleShare, Target
from income.services import local_today
from targets.services import latest_cycle, state
from expenses.services import CLASSES


def analytics_context(p, start_raw='',end_raw=''):
    from journal.services import validate_journal_links
    validate_journal_links(p.user)
    today=local_today(p); start,end=date_range(start_raw,end_raw,today)
    def fmt(n):return f'{p.base_currency} {format_minor(n,p.minor_scale)}'
    cats=list(Category.objects.for_user(p.user).order_by('name','pk')); by_id={c.pk:c for c in cats}; parents={c.parent_id for c in cats if c.parent_id}
    if not parents.issubset(by_id):raise ReportError('Invalid category ownership.')
    leaves=[Envelope(c.pk,c.parent_id or c.pk,c.role,c.spendable) for c in cats if c.pk not in parents]
    journal=list(FinancialEvent.objects.for_user(p.user).select_related('reverses').order_by('local_date','posting_seq')); events=[]; metadata={}
    for e in journal:
        original=e.reverses if e.kind=='correction_reversal' else e
        if not original or original.user_id!=p.user_id or original.base_amount_minor!=e.base_amount_minor or e.local_date>today: raise ReportError('Invalid financial journal.')
        events.append(Event(e.pk,original.kind,e.local_date,e.base_amount_minor,e.kind=='correction_reversal'))
        metadata[e.pk]=((original.label_snapshot or {}).get('source_name') or 'Unknown source',original.classification or 'Unclassified')
    entries=[Entry(*row) for row in LedgerEntry.objects.filter(event__user_id=p.user_id).values_list('event_id','category_id','signed_delta_minor').iterator(chunk_size=2000)]
    data=analytics(leaves,events,entries,metadata,start,end); r=data['report']; totals=data['totals']
    def breakdown(values,category=False,classification=False):
        result=[]
        for k,v in values.items():
            if not v:continue
            name=by_id[k].name if category else CLASSES.get(k,k) if classification else k
            result.append(dict(name=name,value=v,amount=fmt(v),color=COLORS[by_id[k].role] if category else '#60A5FA'))
        result.sort(key=lambda x:(-x['value'],x['name']))
        parts=chart_parts([x['value'] for x in result])
        if parts:
            for x,bps in zip(result,parts):x['percent']=f'{bps//100}.{bps%100:02d}'
        return dict(rows=result,signed=parts is None)
    allocated=breakdown(r['allocated'],True); spent=breakdown(r['spent'],True)
    if not p.active_rule_set or p.active_rule_set.user_id!=p.user_id:raise ReportError('Invalid active rules.')
    weights={s.category_id:s.weight_bps for s in RuleShare.objects.filter(rule_set=p.active_rule_set,category__user=p.user,category__parent__isnull=True)}
    if sum(weights.values())!=10000:raise ReportError('Invalid active allocation rules.')
    comparison=[]
    for k in sorted(set(weights)|set(r['allocated']),key=lambda k:(by_id[k].name,str(k))):
        v=r['allocated'].get(k,0); bps=weights.get(k,0); actual=percent(v,totals['income']) if totals['income']>0 and not allocated['signed'] else None
        comparison.append(dict(name=by_id[k].name,configured=f'{bps//100}.{bps%100:02d}%',actual=actual+'%' if actual is not None else 'Not applicable',amount=fmt(v)))
    target_rows=[]; debt=0
    for t in Target.objects.for_user(p.user).filter(archived_at__isnull=True,subtype__in=('debt','savings','rent')).order_by('name','pk'):
        if t.category_id not in by_id:raise ReportError('Invalid target ownership.')
        c=latest_cycle(t)
        if not c or c.status=='closed':continue
        s=state(c); elapsed=bool(c.end_date_exclusive and c.end_date_exclusive<=today)
        if t.subtype=='debt':debt+=max(0,s.planned-s.paid)
        target_rows.append(dict(name=t.name,subtype=t.subtype,planned=fmt(s.planned),reserve=fmt(s.balance),paid=fmt(s.paid),remaining=fmt(s.remaining),outstanding=fmt(max(0,s.planned-s.paid)),progress=min(100,max(0,(s.paid if t.subtype=='debt' else s.progress)*100//s.planned)),status='Period update required' if elapsed and t.kind=='monthly' else 'Overdue' if elapsed or c.status=='overdue' else s.status))
    charts=figures(data['rows'],spent['rows'],allocated['rows'],p.minor_scale,fmt)
    months=[dict(label=x['month'].strftime('%B %Y'),from_date=x['from_date'],to_date=x['to_date'],**{k:fmt(v) for k,v in x.items() if type(v) is int}) for x in data['rows']]
    compare=[]
    for k,label in [('income','Recorded wins'),('expense','Recorded expenses'),('capital_deployment','Capital deployed')]:
        old=data['previous'].get(k,0); new=totals[k]; change=percent(new-old,old)
        compare.append(dict(name=label,previous=fmt(old),current=fmt(new),difference=fmt(new-old),change=change+'%' if change is not None else 'Not applicable'))
    ratio=percent(totals['expense'],totals['income']) if totals['expense']>=0 else None
    return dict(analytics=dict(start=start.isoformat(),end=(end-timedelta(days=1)).isoformat(),today=today.isoformat(),start_date=start,end_date=end-timedelta(days=1),previous_start=data['previous_start'],previous_end=data['previous_end'],income=fmt(totals['income']),expenses=fmt(totals['expense']),expense_ratio=ratio+'%' if ratio is not None else 'Not applicable',crypto=fmt(totals['crypto_allocated']),repaid=fmt(totals['debt_repaid']),debt=fmt(debt),cash=fmt(r['cash']),available=fmt(r['spendable']),deployed=fmt(totals['capital_deployment']),returned=fmt(totals['capital_return']),allocation=allocated,expense_breakdown=spent,sources=breakdown(data['sources']),classifications=breakdown(data['classes'],classification=True),comparison=comparison,period_comparison=compare,rule_version=p.active_rule_set.version,months=months,targets=target_rows,has_events=bool(journal)),report_charts=charts)


def render_reports(request):
    base=dict(section='reports',page_title='Analytics & Reports',design_preview=settings.DEBUG and settings.NOOT_ENABLE_PREVIEW)
    def render(ctx,status=200):
        response=live_render(request,'workspace',dict(base,**ctx),status=status)
        # Plotly needs runtime CSS. Scope relaxation to this report response only;
        # no inline executable JS, third-party scripts, or external network data.
        response['Content-Security-Policy']=response['Content-Security-Policy'].replace("style-src 'self' https://fonts.googleapis.com", "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com")
        return response
    try:
        with transaction.atomic():
            p=FinancialProfile.objects.for_user(request.user).filter(setup_complete=True).first()
            if not p:return redirect('setup')
            base['profile']=p
            a,b=request.GET.get('start',''),request.GET.get('end','')
            try:date_range(a,b,local_today(p))
            except ReportError as exc:return render(dict(report_error=str(exc)),400)
            ctx=analytics_context(p,a,b)
            if FinancialProfile.objects.get(pk=p.pk).revision!=p.revision:raise ReportError('Financial state changed.')
            return render(ctx)
    except (ReportError,ValidationError):return render(dict(report_error='Financial report unavailable. Reload; if this persists, reconcile your records.'),409)
    except OperationalError:return render(dict(report_error='Financial records are busy. Reload to try again.'),503)
