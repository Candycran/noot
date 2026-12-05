from decimal import Decimal
from zoneinfo import available_timezones
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError, OperationalError
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from accounts.forms import CURRENCIES
from accounts.views import live_render
from finance.models import FinancialProfile, Category, IncomeSource, RuleSet, FinancialEvent
from .services import (active_categories, snapshot, save_rules, category_command,
                       source_command, save_preferences)

COLORS={'living':'#F59E80','crypto':'#7B61FF','debt':'#FF5E7E','savings':'#60A5FA','rent':'#00F5A0','lifestyle':'#F5B942','giving':'#8A94A6','other':'#A99AFF'}


def context_for(p, data=None):
    cats=active_categories(p); shares,routes=snapshot(p)
    byid={str(c.pk):c for c in cats}
    def route_text(key): return ', '.join(byid[x].code for x in routes.get(key,[]) if x in byid)
    def row(c):
        key=str(c.pk); weight=shares[key][0]; field='share_'+c.code
        return dict(category=c, field=field, value=data.get(field,'') if data is not None else str(Decimal(weight)/100), bps=weight, color=COLORS[c.role], route_field='route_'+c.code, route=data.get('route_'+c.code,'') if data is not None else route_text(key))
    roots=sorted((c for c in cats if not c.parent_id),key=lambda c:shares[str(c.pk)][1])
    parent_ids=set(Category.objects.filter(user_id=p.user_id,parent__isnull=False).values_list('parent_id',flat=True))
    buckets=[]; offset=0
    for c in roots:
        item=row(c); item['children']=[row(x) for x in cats if x.parent_id==c.pk]
        item['offset']=-offset; offset+=item['bps']; buckets.append(item)
    return {'buckets':buckets,'total_bps':offset,'categories':cats,'leaves':[row(c) for c in cats if c.pk not in parent_ids],
            'global_route':data.get('global_route','') if data is not None else route_text(''),
            'sources':IncomeSource.objects.filter(user_id=p.user_id,archived_at__isnull=True).order_by('name'),
            'versions':RuleSet.objects.filter(user_id=p.user_id).order_by('-version')[:20],
            'currencies':CURRENCIES,'zones':sorted(available_timezones()),'roles':[(x,x.replace('_',' ').title()) for x in Category.ROLES if x!='unallocated'],
            'rule_version':p.active_rule_set.version,'posted':FinancialEvent.objects.for_user(p.user).exists()}


@never_cache
@login_required
@require_http_methods(['GET','POST'])
def settings_page(request,section='settings'):
    p=FinancialProfile.objects.for_user(request.user).filter(setup_complete=True).select_related('active_rule_set').first()
    if not p: return redirect('setup')
    error=''; data=None; status=200
    if request.method=='POST':
        action=request.POST.get('action','')
        try:
            revision=int(request.POST.get('revision',''))
            if revision<0: raise ValueError
            if action=='save_rules': save_rules(request.user,revision,request.POST)
            elif action in ('category_create','category_rename','category_archive'): category_command(request.user,revision,request.POST)
            elif action in ('source_create','source_rename','source_archive'): source_command(request.user,revision,request.POST)
            elif action=='save_preferences': save_preferences(request.user,revision,request.POST)
            else: raise ValidationError('Unknown settings command.')
        except (ValueError,TypeError,ValidationError) as exc:
            error=' '.join(exc.messages) if isinstance(exc,ValidationError) else 'Invalid settings request.'
            status=400
            # A stale form must not be silently resubmitted with a newer revision.
            if action=='save_rules' and request.POST.get('revision')==str(p.revision): data=request.POST
        except (IntegrityError,OperationalError):
            error='The change could not be saved. No partial changes were committed. Reload and retry.'; status=409
        else:
            return redirect(reverse('day7-budgets' if section=='budgets' else 'day7-settings')+'?saved=1')
        p.refresh_from_db()
        if data is not None and data.get('revision')!=str(p.revision): data=None
    context=context_for(p,data)
    context.update(section=section,page_title='Budgets & Allocations' if section=='budgets' else 'Settings',profile=p,
                   settings_error=error,saved=request.method=='GET' and request.GET.get('saved')=='1',
                   design_preview=settings.DEBUG and settings.NOOT_ENABLE_PREVIEW)
    return live_render(request,'workspace',context,status=status)
