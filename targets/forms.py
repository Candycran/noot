"""Explicit, owner-scoped form errors for target creation."""
from django import forms
from django.core.exceptions import ValidationError
from finance.models import Category, Target
from engine.money import MoneyError, convert
from .validation import ALLOWED_KINDS, DISPLAY, validate_combination

class CategoryRoleSelect(forms.Select):
    def create_option(self,name,value,label,selected,index,subindex=None,attrs=None):
        opt=super().create_option(name,value,label,selected,index,subindex=subindex,attrs=attrs)
        if value and getattr(value,'instance',None):
            opt['attrs']['data-role']=value.instance.role
        return opt

class TargetCreationForm(forms.Form):
    name = forms.CharField(label='Target name',max_length=120,error_messages={'required':'Give this target a name.'})
    category = forms.ModelChoiceField(queryset=Category.objects.none(),empty_label='Select category',error_messages={'required':'Choose the category this target belongs to.','invalid_choice':'Choose an available category from your account.'})
    subtype = forms.ChoiceField(label='Target type',choices=[(s,s.replace('_',' ').capitalize()) for s in ALLOWED_KINDS])
    kind = forms.ChoiceField(label='Frequency',choices=[(k,DISPLAY[k]) for k in DISPLAY])
    amount = forms.CharField(label='Target amount',max_length=37,error_messages={'required':'Enter the amount you want to fund.'})
    due_date = forms.DateField(label='Due date (optional)',required=False,widget=forms.DateInput(attrs={'type':'date'}),error_messages={'invalid':'Enter a valid due date.'})
    priority = forms.IntegerField(min_value=1,max_value=10000,initial=1,error_messages={'required':'Enter a funding priority.','invalid':'Priority must be a whole number.','min_value':'Priority must be at least 1.','max_value':'Priority must not exceed 10,000.'})
    def __init__(self,profile,section,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.profile=profile;self.section=section
        used=Target.objects.for_user(profile.user).filter(archived_at__isnull=True).values_list('category_id',flat=True)
        leaves=Category.objects.for_user(profile.user).filter(archived_at__isnull=True).exclude(role='unallocated').exclude(pk__in=used).select_related('parent').order_by('name')
        parents=Category.objects.for_user(profile.user).filter(parent__isnull=False).values_list('parent_id',flat=True)
        self.fields['category'].queryset=(leaves.exclude(pk__in=parents).exclude(role__in=('debt','rent','savings')) if section=='bills' else leaves.exclude(pk__in=parents))
        self.fields['category'].label_from_instance=lambda c: (c.parent.name+' / ' if c.parent_id else '')+c.name+' ('+c.role.capitalize()+')'
        self.fields['category'].widget=CategoryRoleSelect()
        self.fields['category'].widget.attrs.update({'class':'noot-live-input','data-category-target':''})
        self.fields['subtype'].widget.attrs.update({'class':'noot-live-input','data-target-subtype':''})
        self.fields['kind'].widget.attrs.update({'class':'noot-live-input','data-target-kind':''})
        if section=='bills':
            self.fields['subtype'].choices=[('bill','Recurring bill')]
            self.fields['subtype'].initial='bill'
        for field in ('name','amount','due_date','priority'):
            self.fields[field].widget.attrs['class']='noot-live-input'
        self.fields['amount'].widget.attrs['inputmode']='decimal'
    def clean(self):
        d=super().clean()
        c=d.get('category');kind=d.get('kind');sub=d.get('subtype')
        if c and kind and sub:
            try:validate_combination(c.role,sub,kind,bills=self.section=='bills')
            except ValidationError as exc:self.add_error('subtype',exc)
        if d.get('amount'):
            try: convert(self.profile.base_currency,d['amount'],'1',self.profile.base_currency,self.profile.minor_scale)
            except MoneyError:self.add_error('amount','Enter a positive amount in your reporting currency, for example 50000 or 50000.50.')
        return d
