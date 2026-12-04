from django.db import transaction
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.core.exceptions import ValidationError
from finance.models import FinancialProfile, Category, IncomeSource, RuleSet, RuleShare, RedirectRule, AuditEvent, FinancialEvent
from .forms import BUCKETS

@transaction.atomic
def complete_setup(user, data):
    # SQLite IMMEDIATE transactions serialize writes; PostgreSQL also locks the user.
    if not user.is_authenticated: raise ValidationError('Sign in first.')
    get_user_model().objects.select_for_update().get(pk=user.pk)
    profile = FinancialProfile.objects.for_user(user).first()
    if profile and profile.setup_complete: return profile
    if FinancialEvent.objects.for_user(user).exists() or Category.objects.for_user(user).exists() or RuleSet.objects.for_user(user).exists():
        raise ValidationError('Existing financial configuration requires review before setup can be completed.')
    shares = {code:int(data[code]*100) for code,*_ in BUCKETS}
    if sum(shares.values()) != 10000 or any(not 0 <= x <= 10000 for x in shares.values()):
        raise ValidationError('Allocations must total 100%.')
    if (shares['debt'] or shares['rent']) and not data['redirect_unused']:
        raise ValidationError('Explicit redirection is required for unused obligations.')
    cats = {}
    def checked(obj):
        obj.full_clean(); obj.save(); return obj
    for code, name, _, spendable in BUCKETS:
        cats[code] = checked(Category(user=user,code=code,name=name,role=code,spendable=spendable))
    checked(Category(user=user,code='unallocated',name='Unallocated',role='unallocated',spendable=False))
    for name in ('Salary','Freelance work','Web3 bounty','Trading profit','Airdrop','Grant','Gift','Investment income','Other'):
        checked(IncomeSource(user=user,name=name))
    rules = checked(RuleSet(user=user,version=1,state='draft'))
    for order,(code,*_) in enumerate(BUCKETS,1):
        checked(RuleShare(rule_set=rules,category=cats[code],weight_bps=shares[code],tie_order=order))
    priorities = [data[f'priority{i}'] for i in range(1,4)]
    if len(set(priorities)) != 3 or any(c not in cats or c in ('debt','rent') for c in priorities):
        raise ValidationError('Invalid priorities.')
    for rank, code in enumerate(priorities,1):
        checked(RedirectRule(rule_set=rules,destination_leaf=cats[code],rank=rank))
        for origin in ('debt','rent'):
            checked(RedirectRule(rule_set=rules,origin_category=cats[origin],destination_leaf=cats[code],rank=rank))
    rules.state='active'; rules.activated_at=timezone.now(); checked(rules)
    profile = profile or FinancialProfile(user=user)
    profile.base_currency=data['base_currency']; profile.minor_scale=2; profile.timezone=data['timezone']
    profile.active_rule_set=rules; profile.setup_complete=True; profile.revision+=1
    checked(profile)
    checked(AuditEvent(user=user,action='setup_completed',entity_type='FinancialProfile',entity_id=str(user.pk),revision_ref=str(rules.pk)))
    return profile
