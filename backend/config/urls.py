from django.urls import path
from core.views import live, ready
from accounts import views as auth_views

urlpatterns = [
    path("api/v1/auth/session/", auth_views.session),
    path("api/v1/auth/register/", auth_views.register),
    path("api/v1/auth/login/", auth_views.sign_in),
    path("api/v1/auth/logout/", auth_views.sign_out),
    path("api/v1/health/live/", live),
    path("api/v1/health/ready/", ready),
]
