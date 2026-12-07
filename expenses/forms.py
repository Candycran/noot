from uuid import uuid4
from django import forms
from finance.models import Category
from engine.money import ASSET_SCALES
from income.services import local_today
from .services import CLASSES

class ExpenseForm(forms.Form):
    local_date=forms.DateField(label='Date',input_formats=['%Y-%m-%d'],widget=forms.DateInput(format='%Y-%m-%d',attrs={'type':'date'}))
    parent=forms.ChoiceField(label='Category')
    child=forms.ChoiceField(label='Subcategory',required=False)
    classification=forms.ChoiceField(choices=list(CLASSES.items()))
    payment_method=forms.ChoiceField(choices=[(x,x) for x in ('Bank transfer','Debit card','Cash','Crypto wallet','Other')])
    currency=forms.ChoiceField(choices=[(x,x) for x in ASSET_SCALES])
    quantity=forms.CharField(label='Amount spent',max_length=37,widget=forms.TextInput(attrs={'inputmode':'decimal'}))
    rate=forms.CharField(max_length=37,required=False,widget=forms.TextInput(attrs={'inputmode':'decimal'}))
    description=forms.CharField(max_length=250)
    notes=forms.CharField(max_length=2000,required=False,widget=forms.Textarea(attrs={'rows':2}))
    request_key=forms.UUIDField(widget=forms.HiddenInput)
    revision=forms.IntegerField(min_value=0,widget=forms.HiddenInput)
    def __init__(self,p,*args,**kwargs):
        today=local_today(p);kwargs.setdefault('initial',dict(local_date=today,currency=p.base_currency,request_key=uuid4(),revision=p.revision))
        super().__init__(*args,**kwargs)
        cats=list(Category.objects.filter(user_id=p.user_id,archived_at__isnull=True).order_by('name'))
        self.roots={str(c.pk):c for c in cats if not c.parent_id};self.children={str(c.pk):c for c in cats if c.parent_id and str(c.parent_id) in self.roots}
        self.nonleaves={str(x) for x in Category.objects.filter(parent_id__in=[c.pk for c in self.roots.values()]).values_list('parent_id',flat=True)}
        self.fields['parent'].choices=[('','Choose a category')]+[(k,c.name) for k,c in self.roots.items()]
        self.fields['child'].choices=[('','Not applicable / choose subcategory')]+[(k,f'{self.roots[str(c.parent_id)].name} / {c.name}') for k,c in self.children.items()]
        self.fields['rate'].label=f'Exchange rate to {p.base_currency}'
        self.fields['rate'].help_text=f'{p.base_currency} per source unit; leave blank for same currency.'
        self.fields['local_date'].widget.attrs.update(min=today.replace(day=1).isoformat(),max=today.isoformat())
        for f in self.fields.values():
            if not f.widget.is_hidden:f.widget.attrs['class']='noot-live-input'
    def clean(self):
        d=super().clean();root=d.get('parent');child=d.get('child')
        if root not in self.roots:return d
        if root in self.nonleaves:
            c=self.children.get(child)
            if not c or str(c.parent_id)!=root:self.add_error('child','Choose a subcategory belonging to the selected category.')
            else:d['category_id']=child
        elif child:self.add_error('child','This category does not have subcategories.')
        else:d['category_id']=root
        return d
