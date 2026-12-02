from django.urls import path
from . import views
urlpatterns=[
    path("session/",views.session),
    path("login/",views.sign_in),
    path("logout/",views.sign_out),
    path("dashboard/",views.dashboard),
    path("customers/",views.customer_list),
    path("organizations/",views.organization_list),
    path("audit/",views.audit),
]
