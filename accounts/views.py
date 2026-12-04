from django.conf import settings
from django.contrib.auth import login, logout, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import PasswordResetView, PasswordResetConfirmView
from django.core.exceptions import ValidationError
from django.db import IntegrityError, OperationalError, transaction
from django.http import HttpResponse, Http404
from django.shortcuts import render, redirect
from django.urls import reverse_lazy
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST
from finance.models import FinancialProfile
from .forms import LoginForm, RegistrationForm, ResetForm, SetupForm, BUCKETS
from .services import complete_setup
from .throttle import consume


def variant(request):
    selected=request.GET.get('layout')
    if selected in ('desktop','mobile'): return selected
    agent=request.headers.get('User-Agent','').lower()
    return 'mobile' if any(x in agent for x in ('mobile','android','iphone','ipad')) else 'desktop'


def live_render(request, page, context=None, status=200):
    context=dict(context or {}, layout=variant(request), allow_registration=settings.NOOT_ALLOW_REGISTRATION)
    response=render(request,f'live/{page}-{context["layout"]}.html',context,status=status)
    response['Content-Security-Policy']=("default-src 'none'; style-src 'self' https://fonts.googleapis.com; script-src 'self'; img-src 'self'; font-src 'self' https://fonts.gstatic.com; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
    response['Referrer-Policy']='same-origin'
    return response


def style_form(form):
    for field in form.fields.values():
        field.widget.attrs['class']='noot-live-input' if getattr(field.widget,'input_type','') != 'checkbox' else 'noot-live-checkbox'
    return form

@never_cache
@require_http_methods(['GET','POST'])
def sign_in(request):
    if request.user.is_authenticated: return redirect('dashboard')
    if request.method=='POST':
        blocked=consume(request,'login',request.POST.get('username',''))
        if blocked is not None: return blocked
    form=style_form(LoginForm(request, data=request.POST if request.method=='POST' else None))
    if request.method=='POST' and form.is_valid():
        login(request,form.get_user()); request.session.set_expiry(60*60*12)
        return redirect('dashboard')
    return live_render(request,'auth',{'form':form,'mode':'login','heading':'Welcome back','submit_label':'Sign In to Noot'})

@never_cache
@require_http_methods(['GET','POST'])
def register(request):
    if request.user.is_authenticated: return redirect('dashboard')
    if not settings.NOOT_ALLOW_REGISTRATION: raise Http404
    if request.method=='POST':
        blocked=consume(request,'register',request.POST.get('email',''),ip_limit=10,email_limit=4)
        if blocked is not None: return blocked
    form=style_form(RegistrationForm(request.POST if request.method=='POST' else None))
    if request.method=='POST' and form.is_valid():
        try:
            with transaction.atomic():
                user=get_user_model().objects.create_user(form.cleaned_data['email'],form.cleaned_data['password1'],first_name=form.cleaned_data['full_name'])
                profile=FinancialProfile(user=user); profile.full_clean(); profile.save()
        except IntegrityError:
            form.add_error(None,'Unable to create this account. Sign in or request password recovery if you already have an account.')
        else:
            login(request,user); request.session.set_expiry(60*60*12)
            return redirect('setup')
    return live_render(request,'auth',{'form':form,'mode':'register','heading':'Create your Noot OS','submit_label':'Create Account'})

@require_POST
@never_cache
def sign_out(request):
    logout(request); return redirect('login')

@never_cache
@login_required
@require_http_methods(['GET','POST'])
def setup(request):
    if FinancialProfile.objects.for_user(request.user).filter(setup_complete=True).exists(): return redirect('dashboard')
    form=style_form(SetupForm(request.POST if request.method=='POST' else None))
    if request.method=='POST' and form.is_valid():
        try: complete_setup(request.user,form.cleaned_data)
        except ValidationError as exc: form.add_error(None,exc)
        except (IntegrityError,OperationalError): form.add_error(None,'Setup could not be saved. No partial changes were committed. Please retry.')
        else: return redirect('dashboard')
    return live_render(request,'setup',{'form':form,'shares':[form[c] for c,*_ in BUCKETS],'priorities':[form[f'priority{i}'] for i in range(1,4)]})

class RecoverView(PasswordResetView):
    form_class=ResetForm
    email_template_name='accounts/reset_email.txt'
    subject_template_name='accounts/reset_subject.txt'
    success_url=reverse_lazy('password_reset_done')
    def post(self,request,*args,**kwargs):
        blocked=consume(request,'reset',request.POST.get('email',''),ip_limit=10,email_limit=4)
        if blocked is not None: return blocked
        return super().post(request,*args,**kwargs)
    def render_to_response(self,context,**kwargs):
        return live_render(self.request,'auth',dict(context,form=style_form(context['form']),mode='reset',heading='Reset password',submit_label='Send Reset Link'))

class ConfirmView(PasswordResetConfirmView):
    success_url=reverse_lazy('password_reset_complete')
    def post(self,request,*args,**kwargs):
        blocked=consume(request,'confirm',ip_limit=20)
        if blocked is not None: return blocked
        return super().post(request,*args,**kwargs)
    def render_to_response(self,context,**kwargs):
        form=context.get('form') if context.get('validlink') else None
        return live_render(self.request,'auth',dict(context,form=style_form(form) if form is not None else None,mode='confirm',heading='Choose a new password',submit_label='Set New Password',notice='' if context.get('validlink') else 'This reset link is invalid or expired. Request a new link.'))

@never_cache
def reset_done(request):
    return live_render(request,'auth',{'mode':'notice','heading':'Check your email','notice':'If an eligible account exists, reset instructions will be sent. Check your inbox and spam folder.'})

@never_cache
def reset_complete(request):
    return live_render(request,'auth',{'mode':'notice','heading':'Password updated','notice':'Your password has been changed. Sign in with your new password.'})
