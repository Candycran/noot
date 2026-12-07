from uuid import UUID, uuid4
from django import forms
from engine.money import ASSET_SCALES,format_minor
from income.services import local_today
from .services import capital_journal

class ReturnForm(forms.Form):
    deployment=forms.TypedChoiceField(label='Original deployment',coerce=UUID)
    local_date=forms.DateField(label='Return date',input_formats=['%Y-%m-%d'],widget=forms.DateInput(format='%Y-%m-%d',attrs={'type':'date'}))
    currency=forms.ChoiceField(choices=[(x,x) for x in ASSET_SCALES])
    quantity=forms.CharField(label='Principal received',max_length=37,widget=forms.TextInput(attrs={'inputmode':'decimal'}))
    rate=forms.CharField(max_length=37,required=False,widget=forms.TextInput(attrs={'inputmode':'decimal'}))
    description=forms.CharField(max_length=250)
    notes=forms.CharField(max_length=2000,required=False,widget=forms.Textarea(attrs={'rows':2}))
    request_key=forms.UUIDField(widget=forms.HiddenInput)
    revision=forms.IntegerField(min_value=0,widget=forms.HiddenInput)
    def __init__(self,p,*args,**kwargs):
        today=local_today(p);kwargs.setdefault('initial',dict(local_date=today,currency=p.base_currency,request_key=uuid4(),revision=p.revision));super().__init__(*args,**kwargs)
        es,s=capital_journal(p.user)
        self.fields['deployment'].choices=[('','Select a deployment')]+[(str(e.pk),f'{e.local_date} · {e.description} · {p.base_currency} {format_minor(s["remaining"][str(e.pk)],p.minor_scale)} outstanding') for e in reversed(es) if e.kind=='capital_deployment' and s['remaining'].get(str(e.pk),0)>0 and not e.category.archived_at]
        self.fields['local_date'].widget.attrs.update(min=today.replace(day=1).isoformat(),max=today.isoformat())
        self.fields['rate'].label=f'Exchange rate to {p.base_currency}'
        self.fields['rate'].help_text=f'{p.base_currency} per source unit; leave blank for the same currency.'
        for f in self.fields.values():
            if not f.widget.is_hidden:f.widget.attrs['class']='noot-live-input'
