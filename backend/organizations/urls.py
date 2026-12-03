from django.urls import path
from . import views, kiosk_views, employee_views, mobile_money_views, cash_views, mobile_operation_views, funding_views
urlpatterns = [
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/funding/",funding_views.index),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/funding/replenish/",funding_views.replenish),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/funding/transfer/",funding_views.transfer),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/transactions/",mobile_operation_views.index),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/transactions/report/",mobile_operation_views.report),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/transactions/deposit/",mobile_operation_views.deposit),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/transactions/withdrawal/",mobile_operation_views.withdrawal),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/transactions/commission/",mobile_operation_views.commission),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/transactions/<uuid:operation_id>/reverse/",mobile_operation_views.reverse),

    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/cash/",cash_views.index),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/cash/daily-report/",cash_views.daily_report),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/cash/open/",cash_views.open_cash),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/cash/history/",cash_views.history),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/cash/<uuid:session_id>/entries/",cash_views.entries),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/cash/<uuid:session_id>/move/",cash_views.move),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/cash/<uuid:session_id>/close/",cash_views.close_cash),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/cash/<uuid:session_id>/approve/",cash_views.approve),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/cash/<uuid:session_id>/acknowledge/",cash_views.acknowledge),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/cash/<uuid:session_id>/report/",cash_views.report),

    path("<uuid:org_id>/mobile-money/",mobile_money_views.global_index),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/mobile-money/<uuid:account_id>/update/",mobile_money_views.update),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/mobile-money/<uuid:account_id>/history/",mobile_money_views.history),

    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/mobile-money/",mobile_money_views.index),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/mobile-money/create/",mobile_money_views.create),

    path("<uuid:org_id>/members/create/",employee_views.create_employee),
    path("<uuid:org_id>/members/<uuid:member_id>/reset-password/",employee_views.reset_employee),
    path("<uuid:org_id>/members/<uuid:member_id>/profile/",employee_views.profile),
    path("<uuid:org_id>/members/<uuid:member_id>/kiosks/",employee_views.kiosks),

    path("<uuid:org_id>/kiosks/",kiosk_views.index),
    path("<uuid:org_id>/kiosks/create/",kiosk_views.create),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/",kiosk_views.detail),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/update/",kiosk_views.update),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/members/",kiosk_views.assignments),
    path("<uuid:org_id>/kiosks/<uuid:kiosk_id>/members/<uuid:member_id>/",kiosk_views.assign),

    path("",views.index),
    path("accept/",views.accept),
    path("<uuid:org_id>/",views.detail),
    path("<uuid:org_id>/roles/",views.create_role),
    path("<uuid:org_id>/roles/<uuid:role_id>/",views.update_role),
    path("<uuid:org_id>/invitations/",views.invite),
    path("<uuid:org_id>/invitations/<uuid:invitation_id>/cancel/",views.cancel_invite),
    path("<uuid:org_id>/members/",views.list_members),
    path("<uuid:org_id>/members/<uuid:member_id>/",views.update_member),
]
