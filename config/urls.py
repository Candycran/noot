from django.urls import path
from config.health import health
from dashboard.views import preview, workspace
from accounts import views

from budgets.views import settings_page

from income.views import income_page, income_receipt

from targets.views import target_page

from expenses.views import expense_page, expense_receipt

from capital.views import capital_page, capital_receipt

from journal.views import history

urlpatterns = [
    path('health/', health, name='health'),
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
    path('income/',income_page,name='day8-income'),
    path('income/new/',income_page,name='income-new'),
    path('income/<uuid:event_id>/',income_receipt,name='income-receipt'),
    path('targets/',target_page,name='day10-targets'),
    path('bills/',target_page,{'section':'bills'},name='day10-bills'),
    path('expenses/',expense_page,name='day12-expenses'),
    path('expenses/<uuid:event_id>/',expense_receipt,name='expense-receipt'),
    path('capital/',capital_page,name='day15-capital'),
    path('capital/<uuid:event_id>/',capital_receipt,name='capital-receipt'),
    path('history/',history,name='journal-history'),
    path('history/<uuid:event_id>/',history,name='journal-receipt'),
    path('<slug:section>/',workspace,name='workspace'),
]
