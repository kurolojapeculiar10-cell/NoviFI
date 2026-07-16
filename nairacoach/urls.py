from django.contrib import admin
from django.urls import path, include
from django.views.generic import TemplateView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('tracker.urls')),

    path('login/', TemplateView.as_view(template_name='login.html'), name='login-page'),
    path('signup/', TemplateView.as_view(template_name='signup.html'), name='signup-page'),
    path('reset-password/', TemplateView.as_view(template_name='reset-password.html'), name='reset-password-page'),
    path('', TemplateView.as_view(template_name='index.html'), name='app-page'),
]
