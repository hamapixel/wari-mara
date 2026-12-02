from django.urls import path
from . import views
urlpatterns = [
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
