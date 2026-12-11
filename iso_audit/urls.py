from django.contrib import admin
from django.urls import path, include, re_path
from django.shortcuts import redirect
from django.conf import settings
from django.views.static import serve
from audits import views as audit_views
from accounts import views as account_views

urlpatterns = [
    path('', audit_views.home_view, name='home'),
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('logout/', account_views.logout_view),
    path('dashboard/', audit_views.dashboard_view, name='dashboard'),
    path('database/', audit_views.database_view, name='database'),
    path('database/bot/', audit_views.database_bot_query_htmx, name='database_bot_query'),
    path('database/export.xlsx', audit_views.database_export_excel_view, name='database_export_excel'),
    path('audits/', include('audits.urls')),
    path('corrective-actions/', audit_views.corrective_actions_list_view, name='corrective_actions_list'),
    path('actions/', lambda request: redirect('corrective_actions_list')),
    path('corrective-actions/<int:capa_id>/update/', audit_views.corrective_action_update_view, name='corrective_action_update'),
    path('reports/', include('reports.urls')),
]

if settings.DEBUG or getattr(settings, 'IS_VERCEL', False):
    urlpatterns += [
        re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
    ]
