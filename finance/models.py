"""Day 5 persistence contract. Cross-row financial invariants belong to command services.
Use full_clean() before saving through those services; bulk writes bypass validation.
"""
import uuid
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator, MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q, F
from django.db.models.functions import Lower

MAX_MINOR = 9_000_000_000_000_000
ASSET_CODE = RegexValidator(r'\A[A-Z][A-Z0-9]{1,11}\Z', 'Use an uppercase asset code.')
DECIMAL_TEXT = RegexValidator(r'\A(?:0|[1-9][0-9]{0,17})(?:\.[0-9]{1,18})?\Z', 'Use a plain decimal with up to 18 integer and fractional digits.')
HASH = RegexValidator(r'\A[0-9a-f]{64}\Z', 'Use a SHA-256 hex digest.')


def minor(*, signed=False, default=None, null=False):
    kwargs = {'validators': [MinValueValidator(-MAX_MINOR if signed else 0), MaxValueValidator(MAX_MINOR)], 'null': null, 'blank': null}
    if default is not None:
        kwargs['default'] = default
    return models.BigIntegerField(**kwargs)


def bounded(field, *, signed=False, positive=False):
    return Q(**{field+'__gte': -MAX_MINOR if signed else (1 if positive else 0), field+'__lte': MAX_MINOR})


def same_owner(owner_id, **related):
    errors = {name: 'Related record belongs to a different user.' for name, obj in related.items() if obj is not None and obj.owner_id != owner_id}
    if errors:
        raise ValidationError(errors)


def require_leaf(category):
    if category and category.pk and Category.objects.filter(parent=category).exists():
        raise ValidationError('Only terminal categories can hold financial records.')


class OwnedQuerySet(models.QuerySet):
    def for_user(self, user):
        if not getattr(user, 'is_authenticated', False) or user.pk is None:
            return self.none()
        return self.filter(user_id=user.pk)


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class Owned(UUIDModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    objects = OwnedQuerySet.as_manager()

    @property
    def owner_id(self):
        return self.user_id

    class Meta:
        abstract = True


class RuleSet(Owned):
    version = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    state = models.CharField(max_length=10, choices=[(x,x) for x in ('draft','active','retired')], default='draft')
    activated_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user','version'], name='noot_rule_version_unique'), models.UniqueConstraint(fields=['user'], condition=Q(state='active'), name='noot_one_active_rule'), models.CheckConstraint(condition=Q(version__gte=1), name='noot_rule_version_pos'), models.CheckConstraint(condition=Q(state__in=['draft','active','retired']), name='noot_rule_state_valid'), models.CheckConstraint(condition=Q(state='draft',activated_at__isnull=True)|Q(state__in=['active','retired'],activated_at__isnull=False), name='noot_rule_activation_time')]


class FinancialProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, primary_key=True)
    base_currency = models.CharField(max_length=3, default='NGN', validators=[RegexValidator(r'\A[A-Z]{3}\Z')])
    minor_scale = models.PositiveSmallIntegerField(default=2, validators=[MaxValueValidator(3)])
    timezone = models.CharField(max_length=64, default='Africa/Lagos')
    setup_complete = models.BooleanField(default=False)
    active_rule_set = models.ForeignKey(RuleSet, null=True, blank=True, on_delete=models.PROTECT)
    revision = models.PositiveBigIntegerField(default=0)
    objects = OwnedQuerySet.as_manager()

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(minor_scale__lte=3), name='noot_profile_scale'), models.CheckConstraint(condition=Q(setup_complete=False)|Q(active_rule_set__isnull=False), name='noot_profile_setup_rule')]

    def clean(self):
        same_owner(self.user_id, active_rule_set=self.active_rule_set if self.active_rule_set_id else None)
        if self.active_rule_set_id and self.active_rule_set.state != 'active':
            raise ValidationError({'active_rule_set':'Select an active rule set.'})
        try:
            ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValidationError({'timezone':'Select a valid IANA timezone.'})
        if self.pk and FinancialEvent.objects.filter(user_id=self.user_id).exists():
            old = FinancialProfile.objects.filter(pk=self.pk).first()
            if old and (old.base_currency, old.minor_scale, old.timezone) != (self.base_currency, self.minor_scale, self.timezone):
                raise ValidationError('Currency, minor scale and timezone are locked after posting.')


class Category(Owned):
    ROLES = ('living','crypto','debt','savings','rent','lifestyle','giving','unallocated','other')
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.PROTECT, related_name='children')
    code = models.SlugField(max_length=64)
    name = models.CharField(max_length=120)
    role = models.CharField(max_length=16, choices=[(x,x) for x in ROLES])
    spendable = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user','code'], name='noot_category_code_unique'), models.UniqueConstraint(fields=['user'], condition=Q(role='unallocated'), name='noot_one_unallocated'), models.CheckConstraint(condition=~Q(id=F('parent_id')), name='noot_category_not_self'), models.CheckConstraint(condition=Q(role__in=['living','crypto','debt','savings','rent','lifestyle','giving','unallocated','other']), name='noot_category_role'), models.CheckConstraint(condition=~Q(role='unallocated')|Q(parent__isnull=True,archived_at__isnull=True), name='noot_unallocated_root')]

    def clean(self):
        if self.parent_id:
            same_owner(self.user_id, parent=self.parent)
            if self.parent_id == self.pk or self.parent.parent_id or self.parent.role == 'unallocated' or self.parent.archived_at:
                raise ValidationError({'parent':'Choose an active root bucket; maximum depth is two.'})
            if self.parent.role != self.role:
                raise ValidationError({'role':'Subcategory role must match its parent.'})
            if Category.objects.filter(parent_id=self.pk).exists():
                raise ValidationError({'parent':'A bucket with children cannot become a subcategory.'})
            if LedgerEntry.objects.filter(category_id=self.parent_id).exists() or Target.objects.filter(category_id=self.parent_id).exists():
                raise ValidationError({'parent':'A referenced leaf cannot become a parent.'})
        old = Category.objects.filter(pk=self.pk).first()
        if old and (old.parent_id,old.role,old.code,old.user_id) != (self.parent_id,self.role,self.code,self.user_id):
            if old.role == 'unallocated' or old.children.exists() or LedgerEntry.objects.filter(category_id=self.pk).exists() or Target.objects.filter(category_id=self.pk).exists() or RuleShare.objects.filter(category_id=self.pk).exists():
                raise ValidationError('Referenced category identity cannot be changed.')


class IncomeSource(Owned):
    name = models.CharField(max_length=120)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(Lower('name'), 'user', name='noot_source_name_ci')]

    def clean(self):
        self.name = self.name.strip()
        if not self.name:
            raise ValidationError({'name':'A source name is required.'})


class RuleShare(UUIDModel):
    rule_set = models.ForeignKey(RuleSet, on_delete=models.PROTECT, related_name='shares')
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
    weight_bps = models.PositiveSmallIntegerField(validators=[MaxValueValidator(10000)])
    tie_order = models.PositiveIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=['rule_set','category'], name='noot_share_category_unique'), models.CheckConstraint(condition=Q(weight_bps__lte=10000), name='noot_share_weight_range')]

    def clean(self):
        if self.rule_set_id and self.category_id:
            same_owner(self.rule_set.user_id, category=self.category)
            if self.category.role == 'unallocated' or self.category.archived_at:
                raise ValidationError({'category':'Choose an active user budget category.'})


class RedirectRule(UUIDModel):
    rule_set = models.ForeignKey(RuleSet, on_delete=models.PROTECT, related_name='redirects')
    origin_category = models.ForeignKey(Category, on_delete=models.PROTECT, null=True, blank=True, related_name='origin_routes')
    destination_leaf = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='destination_routes')
    rank = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(rank__gte=1), name='noot_redirect_rank_pos'), models.CheckConstraint(condition=~Q(origin_category=F('destination_leaf')), name='noot_redirect_no_self'), models.UniqueConstraint(fields=['rule_set','origin_category','rank'], condition=Q(origin_category__isnull=False), name='noot_redirect_rank_origin'), models.UniqueConstraint(fields=['rule_set','origin_category','destination_leaf'], condition=Q(origin_category__isnull=False), name='noot_redirect_dest_origin'), models.UniqueConstraint(fields=['rule_set','rank'], condition=Q(origin_category__isnull=True), name='noot_redirect_rank_global'), models.UniqueConstraint(fields=['rule_set','destination_leaf'], condition=Q(origin_category__isnull=True), name='noot_redirect_dest_global')]

    def clean(self):
        if self.rule_set_id and self.destination_leaf_id:
            same_owner(self.rule_set.user_id, destination_leaf=self.destination_leaf, origin_category=self.origin_category if self.origin_category_id else None)
            require_leaf(self.destination_leaf)
            if self.destination_leaf.archived_at or self.destination_leaf.role == 'unallocated':
                raise ValidationError({'destination_leaf':'Select an active budget leaf; unallocated is the automatic fallback.'})
            if self.origin_category_id:
                require_leaf(self.origin_category)
                if self.origin_category.archived_at or self.origin_category.role == 'unallocated':
                    raise ValidationError({'origin_category':'Select an active budget leaf.'})


class Target(Owned):
    KINDS = ('monthly','annual','rolling','one_time')
    SUBTYPES = ('ordinary','bill','debt','savings','rent','purchase')
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='targets')
    kind = models.CharField(max_length=12, choices=[(x,x) for x in KINDS])
    subtype = models.CharField(max_length=12, choices=[(x,x) for x in SUBTYPES])
    name = models.CharField(max_length=120)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['category'], condition=Q(archived_at__isnull=True), name='noot_one_target_leaf'), models.CheckConstraint(condition=Q(kind__in=['monthly','annual','rolling','one_time']), name='noot_target_kind'), models.CheckConstraint(condition=Q(subtype='ordinary')|Q(subtype='bill',kind__in=['monthly','annual'])|Q(subtype__in=['debt','savings'],kind='rolling')|Q(subtype='rent',kind='annual')|Q(subtype='purchase',kind='one_time'), name='noot_target_type_compat')]

    def clean(self):
        if self.category_id:
            same_owner(self.user_id, category=self.category)
            require_leaf(self.category)
            if self.category.role == 'unallocated' or self.category.archived_at:
                raise ValidationError({'category':'Choose an active financial category.'})
            roles = {'rent':'rent','debt':'debt','savings':'savings'}
            if self.subtype in roles and self.category.role != roles[self.subtype]:
                raise ValidationError({'category':'Category role does not match target subtype.'})


class TargetRevision(UUIDModel):
    target = models.ForeignKey(Target, on_delete=models.PROTECT, related_name='revisions')
    revision = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    amount_minor = minor()
    start_date = models.DateField()
    due_date = models.DateField(null=True, blank=True)
    frequency = models.CharField(max_length=12, choices=[(x,x) for x in Target.KINDS])
    priority = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    effective_at = models.DateTimeField()
    annual_advance_allowed = models.BooleanField(default=False)

    @property
    def owner_id(self): return self.target.user_id

    class Meta:
        constraints = [models.UniqueConstraint(fields=['target','revision'], name='noot_target_revision_unique'), models.CheckConstraint(condition=bounded('amount_minor',positive=True), name='noot_target_amount_range'), models.CheckConstraint(condition=Q(revision__gte=1,priority__gte=1), name='noot_target_revision_pos'), models.CheckConstraint(condition=Q(due_date__isnull=True)|Q(due_date__gte=F('start_date')), name='noot_target_due_order'), models.CheckConstraint(condition=Q(frequency__in=['monthly','annual','rolling','one_time']), name='noot_target_frequency')]

    def clean(self):
        if self.target_id and self.frequency != self.target.kind:
            raise ValidationError({'frequency':'Frequency must match target kind.'})
        if self.annual_advance_allowed and self.frequency != 'annual':
            raise ValidationError({'annual_advance_allowed':'Advance funding applies to annual targets.'})


class TargetCycle(UUIDModel):
    target = models.ForeignKey(Target, on_delete=models.PROTECT, related_name='cycles')
    revision = models.ForeignKey(TargetRevision, on_delete=models.PROTECT)
    start_date = models.DateField()
    end_date_exclusive = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=[(x,x) for x in ('open','closed','overdue')], default='open')
    opening_minor = minor(signed=True,default=0)
    carry_in_minor = minor(signed=True,default=0)
    planned_minor = minor()
    close_snapshot = models.JSONField(null=True, blank=True)

    @property
    def owner_id(self): return self.target.user_id

    class Meta:
        constraints = [models.UniqueConstraint(fields=['target','start_date'], name='noot_cycle_start_unique'), models.CheckConstraint(condition=Q(end_date_exclusive__isnull=True)|Q(end_date_exclusive__gt=F('start_date')), name='noot_cycle_date_order'), models.CheckConstraint(condition=Q(status__in=['open','closed','overdue']), name='noot_cycle_status'), models.CheckConstraint(condition=bounded('opening_minor',signed=True)&bounded('carry_in_minor',signed=True)&bounded('planned_minor'), name='noot_cycle_money_range')]

    def clean(self):
        if self.target_id and self.revision_id:
            if self.revision.target_id != self.target_id:
                raise ValidationError({'revision':'Revision must belong to the same target.'})
            if self.target.kind in ('monthly','annual') and not self.end_date_exclusive:
                raise ValidationError({'end_date_exclusive':'Recurring cycles require an end date.'})
            others = TargetCycle.objects.filter(target_id=self.target_id).exclude(pk=self.pk)
            if self.end_date_exclusive:
                others = others.filter(start_date__lt=self.end_date_exclusive)
            if self.start_date and others.filter(Q(end_date_exclusive__isnull=True)|Q(end_date_exclusive__gt=self.start_date)).exists():
                raise ValidationError('Target cycles cannot overlap.')
        if self.status == 'closed' and self.close_snapshot is None:
            raise ValidationError({'close_snapshot':'Closed cycles require a snapshot.'})


class RentMonth(UUIDModel):
    annual_cycle = models.ForeignKey(TargetCycle, on_delete=models.PROTECT, related_name='rent_months')
    month_index = models.PositiveSmallIntegerField(validators=[MinValueValidator(1),MaxValueValidator(12)])
    start_date = models.DateField()
    end_date_exclusive = models.DateField()
    planned_minor = minor()
    carry_in_minor = minor(signed=True,default=0)
    closed_funding_minor = minor(signed=True,null=True)
    carry_out_minor = minor(signed=True,null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['annual_cycle','month_index'], name='noot_rent_month_unique'), models.UniqueConstraint(fields=['annual_cycle','start_date'], name='noot_rent_date_unique'), models.CheckConstraint(condition=Q(month_index__range=(1,12)), name='noot_rent_index_range'), models.CheckConstraint(condition=Q(end_date_exclusive__gt=F('start_date')), name='noot_rent_date_order'), models.CheckConstraint(condition=bounded('planned_minor')&bounded('carry_in_minor',signed=True)&(Q(closed_funding_minor__isnull=True)|bounded('closed_funding_minor',signed=True))&(Q(carry_out_minor__isnull=True)|bounded('carry_out_minor',signed=True)), name='noot_rent_money_range'), models.CheckConstraint(condition=Q(closed_funding_minor__isnull=True,carry_out_minor__isnull=True)|Q(closed_funding_minor__isnull=False,carry_out_minor__isnull=False), name='noot_rent_close_pair')]

    def clean(self):
        if self.annual_cycle_id:
            cycle = self.annual_cycle
            if cycle.target.kind != 'annual' or cycle.target.subtype != 'rent':
                raise ValidationError({'annual_cycle':'Select an annual rent cycle.'})
            if self.start_date and self.end_date_exclusive and (self.start_date < cycle.start_date or not cycle.end_date_exclusive or self.end_date_exclusive > cycle.end_date_exclusive):
                raise ValidationError('Rent month must be within the annual cycle.')


class FinancialEvent(Owned):
    KINDS = ('income','expense','opening_cash','correction_reversal','capital_deployment','capital_return','internal_reallocation')
    kind = models.CharField(max_length=24, choices=[(x,x) for x in KINDS])
    local_date = models.DateField()
    posted_at = models.DateTimeField(auto_now_add=True)
    posting_seq = models.PositiveBigIntegerField(validators=[MinValueValidator(1)])
    source = models.ForeignKey(IncomeSource, null=True, blank=True, on_delete=models.PROTECT)
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.PROTECT)
    target_cycle = models.ForeignKey(TargetCycle, null=True, blank=True, on_delete=models.PROTECT)
    currency = models.CharField(max_length=12, validators=[ASSET_CODE])
    original_quantity_text = models.CharField(max_length=37, validators=[DECIMAL_TEXT])
    fx_rate_text = models.CharField(max_length=37, validators=[DECIMAL_TEXT])
    base_amount_minor = minor()
    rule_set = models.ForeignKey(RuleSet, null=True, blank=True, on_delete=models.PROTECT)
    description = models.CharField(max_length=250)
    notes = models.TextField(blank=True,max_length=2000)
    payment_method = models.CharField(max_length=80,blank=True)
    classification = models.CharField(max_length=40,blank=True)
    reverses = models.OneToOneField('self', null=True, blank=True, on_delete=models.PROTECT, related_name='reversal')
    request_key = models.UUIDField()
    request_hash = models.CharField(max_length=64, validators=[HASH])
    label_snapshot = models.JSONField(default=dict,blank=True)

    class Meta:
        indexes = [models.Index(fields=['user','local_date'],name='noot_event_user_date'),models.Index(fields=['user','kind'],name='noot_event_user_kind')]
        constraints = [models.UniqueConstraint(fields=['user','request_key'],name='noot_event_request_unique'),models.UniqueConstraint(fields=['user','posting_seq'],name='noot_event_seq_unique'),models.CheckConstraint(condition=bounded('base_amount_minor',positive=True),name='noot_event_money_range'),models.CheckConstraint(condition=Q(posting_seq__gte=1),name='noot_event_seq_pos'),models.CheckConstraint(condition=Q(kind__in=['income','expense','opening_cash','correction_reversal','capital_deployment','capital_return','internal_reallocation']),name='noot_event_kind'),models.CheckConstraint(condition=Q(kind='correction_reversal',reverses__isnull=False)|(~Q(kind='correction_reversal')&Q(reverses__isnull=True)),name='noot_event_reversal_pair'),models.CheckConstraint(condition=~Q(id=F('reverses_id')),name='noot_event_no_self_reverse'),models.CheckConstraint(condition=~Q(kind='income')|Q(source__isnull=False,rule_set__isnull=False),name='noot_income_refs'),models.CheckConstraint(condition=~Q(kind__in=['expense','capital_deployment','capital_return','opening_cash'])|Q(category__isnull=False),name='noot_event_category_required')]

    def clean(self):
        same_owner(self.user_id, **{name:getattr(self,name) if getattr(self,name+'_id') else None for name in ('source','category','target_cycle','rule_set','reverses')})
        if self.category_id:
            require_leaf(self.category)
        if self.target_cycle_id and self.category_id != self.target_cycle.target.category_id:
            raise ValidationError({'target_cycle':'Cycle and event category must match.'})
        for name in ('original_quantity_text','fx_rate_text'):
            value = getattr(self,name)
            DECIMAL_TEXT(value)
            if Decimal(value) <= 0:
                raise ValidationError({name:'Value must be positive.'})
        if self.reverses_id and (self.reverses.kind == 'correction_reversal' or self.reverses.base_amount_minor != self.base_amount_minor):
            raise ValidationError({'reverses':'Reverse a non-reversal event at its exact amount.'})


class LedgerEntry(UUIDModel):
    event = models.ForeignKey(FinancialEvent,on_delete=models.PROTECT,related_name='entries')
    category = models.ForeignKey(Category,on_delete=models.PROTECT)
    target_cycle = models.ForeignKey(TargetCycle,null=True,blank=True,on_delete=models.PROTECT)
    rent_month = models.ForeignKey(RentMonth,null=True,blank=True,on_delete=models.PROTECT)
    signed_delta_minor = minor(signed=True)
    entry_kind = models.CharField(max_length=32)
    reverses_entry = models.OneToOneField('self',null=True,blank=True,on_delete=models.PROTECT,related_name='reversal')

    class Meta:
        indexes = [models.Index(fields=['category','target_cycle'],name='noot_ledger_cat_cycle')]
        constraints = [models.CheckConstraint(condition=bounded('signed_delta_minor',signed=True)&~Q(signed_delta_minor=0),name='noot_ledger_nonzero'),models.CheckConstraint(condition=~Q(id=F('reverses_entry_id')),name='noot_ledger_no_self_reverse'),models.CheckConstraint(condition=Q(rent_month__isnull=True)|Q(target_cycle__isnull=False),name='noot_ledger_rent_cycle')]

    def clean(self):
        if self.event_id and self.category_id:
            same_owner(self.event.user_id,category=self.category,target_cycle=self.target_cycle if self.target_cycle_id else None)
            require_leaf(self.category)
            if self.target_cycle_id and self.target_cycle.target.category_id != self.category_id:
                raise ValidationError({'target_cycle':'Cycle and ledger category must match.'})
            if self.rent_month_id and self.rent_month.annual_cycle_id != self.target_cycle_id:
                raise ValidationError({'rent_month':'Rent month must belong to the ledger cycle.'})
            if self.reverses_entry_id:
                old = self.reverses_entry
                if self.event.reverses_id != old.event_id or self.category_id != old.category_id or self.target_cycle_id != old.target_cycle_id or self.rent_month_id != old.rent_month_id or self.signed_delta_minor != -old.signed_delta_minor:
                    raise ValidationError({'reverses_entry':'Reversal must negate the original entry exactly.'})


class AllocationTrace(UUIDModel):
    event = models.ForeignKey(FinancialEvent,on_delete=models.PROTECT,related_name='allocation_trace')
    origin_leaf = models.ForeignKey(Category,on_delete=models.PROTECT,related_name='trace_origins')
    destination_leaf = models.ForeignKey(Category,on_delete=models.PROTECT,related_name='trace_destinations')
    amount_minor = minor()
    reason = models.CharField(max_length=16,choices=[(x,x) for x in ('direct','capped','redirect','unallocated')])
    sequence = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    ledger_entry = models.OneToOneField(LedgerEntry,on_delete=models.PROTECT)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['event','sequence'],name='noot_trace_seq_unique'),models.CheckConstraint(condition=bounded('amount_minor',positive=True)&Q(sequence__gte=1),name='noot_trace_positive'),models.CheckConstraint(condition=Q(reason__in=['direct','capped','redirect','unallocated']),name='noot_trace_reason')]

    def clean(self):
        if self.event_id and self.origin_leaf_id and self.destination_leaf_id and self.ledger_entry_id:
            same_owner(self.event.user_id,origin_leaf=self.origin_leaf,destination_leaf=self.destination_leaf)
            require_leaf(self.origin_leaf)
            require_leaf(self.destination_leaf)
            if self.event.kind != 'income' or self.ledger_entry.event_id != self.event_id or self.ledger_entry.category_id != self.destination_leaf_id or self.ledger_entry.signed_delta_minor != self.amount_minor:
                raise ValidationError({'ledger_entry':'Trace must match its income credit exactly.'})


class AuditEvent(Owned):
    action = models.CharField(max_length=64)
    entity_type = models.CharField(max_length=64)
    entity_id = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    revision_ref = models.CharField(max_length=64,blank=True)

    class Meta:
        indexes = [models.Index(fields=['user','created_at'],name='noot_audit_user_time')]
