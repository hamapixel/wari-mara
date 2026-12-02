from django.urls import path, include
from core.views import live, ready
from accounts import views as auth_views, security_views

from platform_admin.final_views import public_support

urlpatterns = [
    path("api/v1/support/", public_support),
    path("api/v1/platform/", include("platform_admin.urls")),
    path("api/v1/organizations/", include("organizations.urls")),
    path("api/v1/auth/session/", auth_views.session),
    path("api/v1/auth/register/", auth_views.register),
    path("api/v1/auth/login/", auth_views.sign_in),
    path("api/v1/auth/logout/", auth_views.sign_out),
    path("api/v1/auth/email/send/", security_views.send_email_code),
    path("api/v1/auth/email/confirm/", security_views.confirm_email),
    path("api/v1/auth/phone/confirm/", security_views.confirm_phone),
    path("api/v1/auth/reset/send/", security_views.send_reset),
    path("api/v1/auth/reset/confirm/", security_views.confirm_reset),
    path("api/v1/auth/mfa/start/", security_views.start_mfa),
    path("api/v1/auth/mfa/confirm/", security_views.confirm_mfa),
    path("api/v1/health/live/", live),
    path("api/v1/health/ready/", ready),
]
