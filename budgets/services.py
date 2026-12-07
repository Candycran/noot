"""Day 7 configuration commands. All writes serialize on the owning user."""
from decimal import Decimal
import re
from uuid import uuid4
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max, Sum
from django.utils import timezone
from django.utils.text import slugify
from finance.models import (FinancialProfile, Category, IncomeSource, RuleSet, RuleShare,
    RedirectRule, AuditEvent, FinancialEvent, LedgerEntry, Target)


def checked(obj):
    obj.full_clean(); obj.save(); return obj


def lock_profile(user, revision):
    if not user.is_authenticated: raise ValidationError('Sign in first.')
    get_user_model().objects.select_for_update().get(pk=user.pk)
    p=FinancialProfile.objects.for_user(user).select_for_update().filter(setup_complete=True).first()
    if not p or p.revision != revision: raise ValidationError('Settings changed. Reload the page before saving again.')
    return p


def audit(p, action, entity, ident, ref=''):
    checked(AuditEvent(user_id=p.user_id,action=action,entity_type=entity,entity_id=str(ident),revision_ref=str(ref)))


def active_categories(p):
    return list(Category.objects.filter(user_id=p.user_id,archived_at__isnull=True).exclude(role='unallocated').order_by('code'))


def snapshot(p):
    old=p.active_rule_set
    if not old or old.user_id!=p.user_id or old.state!='active': raise ValidationError('No valid active configuration.')
    shares={str(s.category_id):(s.weight_bps,s.tie_order) for s in old.shares.order_by('tie_order','category_id')}
    routes={}
    for r in old.redirects.order_by('rank'):
        routes.setdefault(str(r.origin_category_id) if r.origin_category_id else '',[]).append(str(r.destination_leaf_id))
    return shares,routes


def parse_bps(raw):
    if not isinstance(raw,str) or not re.fullmatch(r'\d{1,3}(?:\.\d{1,2})?',raw):
        raise ValidationError('Enter percentages with at most two decimal places.')
    value=Decimal(raw)*100
    if not 0<=value<=10000: raise ValidationError('Percentages must be between 0 and 100.')
    return int(value)


def activate(p, shares, routes):
    cats={str(c.pk):c for c in active_categories(p)}
    if set(shares)!=set(cats): raise ValidationError('All active categories must have a weight.')
    groups={}
    for key,c in cats.items():
        groups.setdefault(str(c.parent_id) if c.parent_id else '',[]).append(key)
    if '' not in groups: raise ValidationError('At least one budget bucket is required.')
    for parent,keys in groups.items():
        if any(not isinstance(shares[k][0],int) or not 0<=shares[k][0]<=10000 for k in keys) or sum(shares[k][0] for k in keys)!=10000:
            raise ValidationError(f'{cats[parent].name if parent else "Major bucket"} percentages must total exactly 100%.')
    # Archived children still make a parent non-terminal under the Day 5 schema.
    nonleaves=set(str(x) for x in Category.objects.filter(user_id=p.user_id,parent__isnull=False).values_list('parent_id',flat=True))
    leaves=set(cats)-nonleaves
    for origin,dests in routes.items():
        if (origin and origin not in leaves) or any(d not in leaves or d==origin for d in dests) or len(dests)!=len(set(dests)):
            raise ValidationError('Redistribution must use distinct active terminal categories, excluding the origin.')
    visiting=set(); visited=set()
    def visit(node):
        if node in visiting: raise ValidationError('Explicit redistribution routes cannot contain a cycle.')
        if node in visited: return
        visiting.add(node)
        for d in routes.get(node,[]): visit(d)
        visiting.remove(node); visited.add(node)
    for k in leaves: visit(k)
    old=p.active_rule_set
    version=(RuleSet.objects.filter(user_id=p.user_id).aggregate(v=Max('version'))['v'] or 0)+1
    new=checked(RuleSet(user_id=p.user_id,version=version,state='draft'))
    for key,(bps,order) in sorted(shares.items(),key=lambda item:(item[1][1],item[0])):
        checked(RuleShare(rule_set=new,category=cats[key],weight_bps=bps,tie_order=order))
    for origin,dests in routes.items():
        for rank,dest in enumerate(dests,1):
            checked(RedirectRule(rule_set=new,origin_category=cats.get(origin),destination_leaf=cats[dest],rank=rank))
    old.state='retired'; checked(old)
    new.state='active'; new.activated_at=timezone.now(); checked(new)
    p.active_rule_set=new; p.revision+=1; checked(p)
    audit(p,'rules_activated','RuleSet',new.pk,new.version)
    return new


@transaction.atomic
def save_rules(user, revision, data):
    p=lock_profile(user,revision); old_shares,old_routes=snapshot(p)
    cats=active_categories(p); codes={c.code:str(c.pk) for c in cats}
    shares={str(c.pk):(parse_bps(data.get('share_'+c.code)),old_shares[str(c.pk)][1]) for c in cats}
    parents={c.parent_id for c in Category.objects.filter(user_id=p.user_id,parent__isnull=False)}
    leaves=[c for c in cats if c.pk not in parents]
    def parse_route(raw):
        if len(raw)>12000: raise ValidationError('Redistribution list is too long.')
        vals=[v.strip() for v in raw.split(',') if v.strip()]
        if any(v not in codes for v in vals): raise ValidationError('Use only your active category codes in redistribution rules.')
        return [codes[v] for v in vals]
    if 'global_route' not in data or any('route_'+c.code not in data for c in leaves):
        raise ValidationError('Incomplete redistribution form. Reload and retry.')
    routes={'':parse_route(data.get('global_route',''))}
    for c in leaves:
        dests=parse_route(data.get('route_'+c.code,''))
        if dests: routes[str(c.pk)]=dests
    routes={k:v for k,v in routes.items() if v}
    if shares==old_shares and routes==old_routes: return p.active_rule_set
    return activate(p,shares,routes)


def own_category(p, code):
    c=Category.objects.filter(user_id=p.user_id,code=code,archived_at__isnull=True).exclude(role='unallocated').first()
    if not c: raise ValidationError('Select an active category belonging to your account.')
    return c


def name_value(raw):
    name=raw.strip()
    if not name or len(name)>120: raise ValidationError('Enter a name of 1 to 120 characters.')
    return name


@transaction.atomic
def category_command(user,revision,data):
    p=lock_profile(user,revision); shares,routes=snapshot(p)
    action=data.get('action')
    if action=='category_create':
        name=name_value(data.get('name','')); parent=own_category(p,data['parent']) if data.get('parent') else None
        if len(active_categories(p))>=80: raise ValidationError('Maximum 80 active categories in Version 1.')
        if parent and (parent.parent_id or FinancialEvent.objects.filter(category=parent).exists() or LedgerEntry.objects.filter(category=parent).exists() or Target.objects.filter(category=parent).exists()):
            raise ValidationError('A referenced leaf cannot be converted into a parent. Create a separate bucket instead.')
        if Category.objects.filter(user_id=p.user_id,parent=parent,name__iexact=name,archived_at__isnull=True).exists(): raise ValidationError('An active category with this name already exists at this level.')
        role=parent.role if parent else data.get('role','other')
        if role not in Category.ROLES or role=='unallocated': raise ValidationError('Invalid category type.')
        stem=(slugify(name) or 'category')[:50]; code=stem
        while Category.objects.filter(user_id=p.user_id,code=code).exists(): code=stem+'-'+uuid4().hex[:8]
        first_child=bool(parent and not parent.children.exists())
        c=checked(Category(user_id=p.user_id,parent=parent,code=code,name=name,role=role,spendable=parent.spendable if parent else role in ('living','lifestyle','giving')))
        key=str(c.pk); shares[key]=(10000 if first_child else 0, max((v[1] for v in shares.values()),default=0)+1)
        if first_child:
            old_key=str(parent.pk)
            # Keep historical rule rows unchanged, replace only the new active routes.
            routes={key if k==old_key else k:[key if d==old_key else d for d in ds] for k,ds in routes.items()}
        activate(p,shares,routes); audit(p,action,'Category',c.pk); return
    c=own_category(p,data.get('code','')); key=str(c.pk)
    if action=='category_rename':
        name=name_value(data.get('name',''))
        if Category.objects.filter(user_id=p.user_id,parent=c.parent,name__iexact=name,archived_at__isnull=True).exclude(pk=c.pk).exists(): raise ValidationError('This name is already in use at this level.')
        c.name=name; checked(c); p.revision+=1; checked(p)
    elif action=='category_archive':
        if c.role=='crypto':
            from capital.services import capital_journal
            events, principal = capital_journal(p.user)
            if any(e.category_id==c.pk and principal['remaining'].get(str(e.pk),0)>0 for e in events):
                raise ValidationError('Return or reconcile outstanding deployed principal before archiving this category.')
        if shares[key][0] or any(key==o or key in ds for o,ds in routes.items()): raise ValidationError('Set its weight to zero and remove all redistribution references before archiving.')
        if c.children.exists(): raise ValidationError('A bucket with historical or active subcategories cannot be archived in Version 1.')
        if Target.objects.filter(category=c,archived_at__isnull=True).exists() or Target.objects.filter(category=c,cycles__status__in=('open','overdue')).exists() or (LedgerEntry.objects.filter(category=c).aggregate(total=Sum('signed_delta_minor'))['total'] or 0)!=0:
            raise ValidationError('Resolve active targets and remaining balances before archiving.')
        if c.parent_id and not Category.objects.filter(parent_id=c.parent_id,archived_at__isnull=True).exclude(pk=c.pk).exists(): raise ValidationError('Keep at least one active child per parent.')
        c.archived_at=timezone.now(); checked(c); shares.pop(key); activate(p,shares,routes)
    else: raise ValidationError('Unknown category action.')
    audit(p,action,'Category',c.pk)


@transaction.atomic
def source_command(user,revision,data):
    p=lock_profile(user,revision); action=data.get('action')
    if action=='source_create':
        s=checked(IncomeSource(user_id=p.user_id,name=name_value(data.get('name',''))))
    else:
        s=IncomeSource.objects.filter(user_id=p.user_id,pk=data.get('source'),archived_at__isnull=True).first()
        if not s: raise ValidationError('Select your own active income source.')
        if action=='source_rename': s.name=name_value(data.get('name','')); checked(s)
        elif action=='source_archive':
            if IncomeSource.objects.filter(user_id=p.user_id,archived_at__isnull=True).count()<=1: raise ValidationError('Keep at least one active income source.')
            s.archived_at=timezone.now(); checked(s)
        else: raise ValidationError('Unknown income source action.')
    p.revision+=1; checked(p); audit(p,action,'IncomeSource',s.pk)


@transaction.atomic
def save_preferences(user,revision,data):
    from accounts.forms import CURRENCIES
    p=lock_profile(user,revision)
    currency=data.get('base_currency'); zone=data.get('timezone','')
    if currency not in dict(CURRENCIES): raise ValidationError('Select a supported fiat currency.')
    p.base_currency=currency; p.timezone=zone; p.revision+=1; checked(p)
    audit(p,'preferences_updated','FinancialProfile',p.pk)
