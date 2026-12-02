from django.urls import path
from . import views, final_views
urlpatterns=[
    path("customers/<uuid:user_id>/review/",final_views.review),
    path("notifications/",final_views.notifications),
    path("notifications/count/",final_views.notification_count),
    path("notifications/read-all/",final_views.read_all),
    path("notifications/<int:event_id>/read/",final_views.read_notification),
    path("preferences/",final_views.preferences),
    path("preferences/theme/",final_views.save_theme),
    path("settings/",final_views.save_settings),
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
