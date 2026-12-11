from django.urls import path
from . import views

urlpatterns = [
    path('<int:audit_id>/preview/', views.report_preview_view, name='report_preview'),
    path('<int:audit_id>/pdf/', views.report_download_pdf_view, name='report_download_pdf'),
]
