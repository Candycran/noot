from decimal import Decimal
from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm
from django.conf import settings
from django.core.exceptions import ValidationError
from urllib.parse import urlsplit
from zoneinfo import available_timezones

BUCKETS = (
    ('living', 'Living Expenses', 25, True), ('crypto', 'Crypto Reinvestment', 30, False),
    ('debt', 'Debt Repayment', 20, False), ('savings', 'Emergency Savings', 10, False),
    ('rent', 'Rent', 10, False), ('lifestyle', 'Lifestyle', 3, True), ('giving', 'Giving', 2, True),
)
CURRENCIES = [('NGN','NGN — Nigerian Naira'), ('USD','USD — US Dollar'), ('GBP','GBP — British Pound'), ('EUR','EUR — Euro')]
CHOICES = [(code, name) for code, name, *_ in BUCKETS]

class LoginForm(AuthenticationForm):
    password = forms.CharField(label='Password', strip=False, max_length=128, widget=forms.PasswordInput(attrs={'autocomplete':'current-password'}))
    username = forms.EmailField(label='Email address', max_length=254, widget=forms.EmailInput(attrs={'autocomplete':'username'}))
    def clean_username(self):
        return self.cleaned_data['username'].strip().lower()

class RegistrationForm(forms.Form):
    full_name = forms.CharField(max_length=150, label='Full name', widget=forms.TextInput(attrs={'autocomplete':'name'}))
    email = forms.EmailField(max_length=254, widget=forms.EmailInput(attrs={'autocomplete':'email'}))
    password1 = forms.CharField(label='Password', max_length=128, strip=False, widget=forms.PasswordInput(attrs={'autocomplete':'new-password'}))
    password2 = forms.CharField(label='Confirm password', max_length=128, strip=False, widget=forms.PasswordInput(attrs={'autocomplete':'new-password'}))
    def clean_email(self):
        return self.cleaned_data['email'].strip().lower()
    def clean(self):
        data = super().clean()
        a,b = data.get('password1'), data.get('password2')
        if a and b and a != b: self.add_error('password2','Passwords do not match.')
        if a:
            user = get_user_model()(email=data.get('email',''), first_name=data.get('full_name',''))
            try: password_validation.validate_password(a, user)
            except ValidationError as exc: self.add_error('password1', exc)
        return data

class ResetForm(PasswordResetForm):
    def save(self, **kwargs):
        # Never derive production reset links from a request-controlled Host header.
        origin = settings.NOOT_PUBLIC_ORIGIN
        if origin:
            parts = urlsplit(origin)
            kwargs.update(domain_override=parts.netloc, use_https=parts.scheme == 'https')
        return super().save(**kwargs)

class SetupForm(forms.Form):
    base_currency = forms.ChoiceField(label='Base reporting currency', choices=CURRENCIES, initial='NGN')
    timezone = forms.ChoiceField(label='Financial timezone', choices=[], initial='Africa/Lagos')
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['timezone'].choices = [(z,z) for z in sorted(available_timezones())]
        for code, name, default, _ in BUCKETS:
            self.fields[code] = forms.DecimalField(label=name, min_value=0, max_value=100, decimal_places=2, max_digits=5, initial=Decimal(default), widget=forms.NumberInput(attrs={'step':'0.01','inputmode':'decimal','data-share':'true'}))
        for i, default in enumerate(('savings','crypto','living'),1):
            self.fields[f'priority{i}'] = forms.ChoiceField(label=f'Priority {i}', choices=[(c,n) for c,n in CHOICES if c not in ('debt','rent')], initial=default)
        self.fields['redirect_unused'] = forms.BooleanField(label='Redirect debt and rent shares to my priorities until I configure actual obligations.', required=False)
    def clean(self):
        data = super().clean()
        if all(code in data for code,*_ in BUCKETS):
            if sum(data[code] for code,*_ in BUCKETS) != Decimal('100'):
                raise ValidationError('Your seven allocation percentages must total exactly 100%.')
            if (data['debt'] or data['rent']) and not data.get('redirect_unused'):
                raise ValidationError('Set debt and rent to zero and redistribute their shares, or explicitly authorise redirection until you configure those obligations.')
        priorities = [data.get(f'priority{i}') for i in range(1,4)]
        if all(priorities) and len(set(priorities)) != 3:
            raise ValidationError('Select three different redistribution priorities.')
        return data
