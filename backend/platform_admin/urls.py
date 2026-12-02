from django.urls import path
from . import views
urlpatterns=[
    path("session/",views.session),
    path("login/",views.sign_in),
    path("logout/",views.sign_out),
    path("dashboard/",views.dashboard),
    path("customers/",views.customer_list),
    path("customers/<uuid:user_id>/",views.customer_detail),
    path("customers/<uuid:user_id>/status/",views.customer_status),
    path("organizations/",views.organization_list),
    path("organizations/<uuid:org_id>/",views.organization_detail),
    path("audit/",views.audit),
]
