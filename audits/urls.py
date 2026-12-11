from django.urls import path
from . import views

urlpatterns = [
    path('', views.audit_list_view, name='audit_list'),
    path('new/', views.audit_create_view, name='audit_create'),
    path('<int:audit_id>/', views.audit_workspace_view, name='audit_workspace'),
    path('<int:audit_id>/complete/', views.audit_complete_toggle, name='audit_complete_toggle'),
    path('<int:audit_id>/responses/<int:response_id>/drawer/', views.control_drawer_view, name='control_drawer'),
    path('<int:audit_id>/responses/<int:response_id>/update/', views.response_update_htmx, name='response_update_htmx'),
    path('<int:audit_id>/responses/<int:response_id>/evidence/', views.evidence_upload_view, name='evidence_upload'),
    path('<int:audit_id>/responses/<int:response_id>/capa/', views.raise_corrective_action_view, name='raise_corrective_action'),
]
