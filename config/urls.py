from django.urls import path
from dashboard.views import preview

urlpatterns = [path('', preview, name='dashboard'),
               path('preview/<slug:section>/', preview, name='preview-section')]
