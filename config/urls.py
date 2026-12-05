from django.urls import path
from dashboard.views import preview, workspace
from accounts import views

from budgets.views import settings_page

urlpatterns = [
    path('',workspace,name='dashboard'),
    path('login/',views.sign_in,name='login'),
    path('register/',views.register,name='register'),
    path('logout/',views.sign_out,name='logout'),
    path('setup/',views.setup,name='setup'),
    path('password-reset/',views.RecoverView.as_view(),name='password_reset'),
    path('password-reset/done/',views.reset_done,name='password_reset_done'),
    path('reset/<uidb64>/<token>/',views.ConfirmView.as_view(),name='password_reset_confirm'),
    path('reset/complete/',views.reset_complete,name='password_reset_complete'),
    path('preview/<slug:section>/',preview,name='preview-section'),
    path('settings/',settings_page,{'section':'settings'},name='day7-settings'),
    path('budgets/',settings_page,{'section':'budgets'},name='day7-budgets'),
    path('<slug:section>/',workspace,name='workspace'),
]
