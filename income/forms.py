from uuid import uuid4
from django import forms
from engine.money import ASSET_SCALES
from finance.models import IncomeSource
from .services import local_today


class SourceChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return obj.name


class IncomePreviewForm(forms.Form):
    local_date = forms.DateField(label='Transaction date', input_formats=['%Y-%m-%d'], widget=forms.DateInput(format='%Y-%m-%d',attrs={'type':'date'}))
    source = SourceChoiceField(queryset=IncomeSource.objects.none(), label='Income source', empty_label='Choose an income source')
    description = forms.CharField(max_length=250, widget=forms.TextInput(attrs={'placeholder':'e.g. Protocol audit milestone or client invoice'}))
    currency = forms.ChoiceField(choices=[(code,code) for code in ASSET_SCALES])
    quantity = forms.CharField(label='Amount received',max_length=37,widget=forms.TextInput(attrs={'inputmode':'decimal','placeholder':'0.00','autocomplete':'off'}))
    rate = forms.CharField(label='Exchange rate',max_length=37,required=False,widget=forms.TextInput(attrs={'inputmode':'decimal','placeholder':'Base units per source unit','autocomplete':'off'}))
    notes = forms.CharField(label='Notes (optional)',max_length=2000,required=False,widget=forms.Textarea(attrs={'rows':2,'placeholder':'Invoice reference, payout note or client memo'}))
    request_key = forms.UUIDField(widget=forms.HiddenInput)
    revision = forms.IntegerField(min_value=0,widget=forms.HiddenInput)

    def __init__(self, profile, *args, **kwargs):
        today = local_today(profile)
        kwargs.setdefault('initial', {'local_date':today,'currency':profile.base_currency,
                                       'request_key':uuid4(),'revision':profile.revision})
        super().__init__(*args, **kwargs)
        self.fields['source'].queryset=IncomeSource.objects.filter(user_id=profile.user_id, archived_at__isnull=True).order_by('name')
        self.fields['rate'].label=f'Rate to {profile.base_currency}'
        self.fields['rate'].help_text=f'{profile.base_currency} per 1 unit received. Leave blank for {profile.base_currency} income (rate 1).'
        self.fields['local_date'].widget.attrs.update(min=today.replace(day=1).isoformat(),max=today.isoformat())
        for name,field in self.fields.items():
            if not field.widget.is_hidden:
                field.widget.attrs['class']='noot-live-input'+(' font-mono' if name in ('quantity','rate','currency','local_date') else '')


class HistoryFilter(forms.Form):
    q=forms.CharField(required=False,max_length=120,label='Search wins',widget=forms.TextInput(attrs={'type':'search','placeholder':'Search description or reference'}))
    source_filter=SourceChoiceField(required=False,queryset=IncomeSource.objects.none(),empty_label='All sources',label='Income source')
    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['source_filter'].queryset=IncomeSource.objects.for_user(user).order_by('name')
        for field in self.fields.values(): field.widget.attrs['class']='noot-live-input'
