"""Server-signed previews; no client-supplied plan/capacity is authoritative."""
from dataclasses import asdict
from datetime import date
from uuid import UUID
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from engine.money import Conversion
from engine.allocation import Plan, Portion
from .services import IncomeIntent, prepare_income
from .posting import build_plan, post_income, _existing
from targets.services import advance_periods, locked, capacity_provider

SALT='noot.income.confirmation.v1'
MAX_AGE=900


@transaction.atomic
def preview_income(user,data):
    p,intent=prepare_income(user,data)
    locked(user,intent.revision)
    old=_existing(user,intent)
    if old: return old,None,None,None,None
    advance_periods(user,p.revision)
    p.refresh_from_db()
    p,intent=prepare_income(user,dict(data,revision=p.revision))
    plan,labels=build_plan(p,intent,capacity_provider)
    token=signing.dumps({'intent':dict(asdict(intent),request_key=str(intent.request_key),local_date=intent.local_date.isoformat()),'plan':asdict(plan)},salt=SALT,compress=True)
    return None,p,intent,plan,(labels,token)


def confirm_income(user,token):
    if not isinstance(token,str) or not token or len(token)>200000:
        raise ValidationError('Confirm a valid income preview first.')
    try:
        d=signing.loads(token,salt=SALT,max_age=MAX_AGE)
        i=d['intent']; p=d['plan']
        intent=IncomeIntent(**dict(i,request_key=UUID(i['request_key']),local_date=date.fromisoformat(i['local_date']),conversion=Conversion(**i['conversion'])))
        plan=Plan(p['total'],tuple(tuple(x) for x in p['initial']),tuple(Portion(**x) for x in p['lines']))
    except (signing.BadSignature,ValueError,TypeError,KeyError) as exc:
        raise ValidationError('Preview is invalid or expired. Generate a new preview; check history before retrying a previously submitted win.') from exc
    if str(user.pk)!=intent.user_id: raise ValidationError('This preview belongs to another account.')
    return post_income(user,intent,plan,capacity_provider=capacity_provider)
