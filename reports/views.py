import io
from datetime import date
from django.shortcuts import render, get_object_or_404
from django.http import HttpResponse
from django.contrib.auth.decorators import login_required
from audits.models import AuditResponse
from audits.services.scoring import calculate_compliance_score, get_domain_breakdown
from audits.views import get_user_audits_qs

try:
    from xhtml2pdf import pisa
    XHTML2PDF_AVAILABLE = True
except ImportError:
    XHTML2PDF_AVAILABLE = False


@login_required
def report_preview_view(request, audit_id):
    audits_qs = get_user_audits_qs(request.user)
    audit = get_object_or_404(audits_qs, id=audit_id)

    stats = calculate_compliance_score(audit)
    domain_breakdown = get_domain_breakdown(audit)

    findings = audit.responses.filter(
        status__in=[
            AuditResponse.STATUS_MAJOR_NC,
            AuditResponse.STATUS_MINOR_NC,
            AuditResponse.STATUS_OFI,
        ]
    ).select_related('control', 'control__domain').prefetch_related('corrective_actions').order_by('status', 'control__control_id')

    soa_controls = audit.responses.filter(
        control__control_id__startswith='A.'
    ).select_related('control', 'control__domain').order_by('control__order', 'control__control_id')

    context = {
        'audit': audit,
        'stats': stats,
        'domain_breakdown': domain_breakdown,
        'findings': findings,
        'soa_controls': soa_controls,
        'today': date.today(),
        'is_pdf': False,
    }
    return render(request, 'reports/report_preview.html', context)


@login_required
def report_download_pdf_view(request, audit_id):
    audits_qs = get_user_audits_qs(request.user)
    audit = get_object_or_404(audits_qs, id=audit_id)

    stats = calculate_compliance_score(audit)
    domain_breakdown = get_domain_breakdown(audit)

    findings = audit.responses.filter(
        status__in=[
            AuditResponse.STATUS_MAJOR_NC,
            AuditResponse.STATUS_MINOR_NC,
            AuditResponse.STATUS_OFI,
        ]
    ).select_related('control', 'control__domain').prefetch_related('corrective_actions').order_by('status', 'control__control_id')

    soa_controls = audit.responses.filter(
        control__control_id__startswith='A.'
    ).select_related('control', 'control__domain').order_by('control__order', 'control__control_id')

    context = {
        'audit': audit,
        'stats': stats,
        'domain_breakdown': domain_breakdown,
        'findings': findings,
        'soa_controls': soa_controls,
        'today': date.today(),
        'is_pdf': True,
    }

    html_string = render(request, 'reports/report_pdf.html', context).content.decode('utf-8')

    if XHTML2PDF_AVAILABLE:
        pdf_buffer = io.BytesIO()
        pisa_status = pisa.CreatePDF(html_string, dest=pdf_buffer)
        if not pisa_status.err:
            response = HttpResponse(pdf_buffer.getvalue(), content_type='application/pdf')
            safe_org = "".join(c for c in audit.organization.name if c.isalnum() or c in (' ', '_')).rstrip().replace(' ', '_')
            response['Content-Disposition'] = f'attachment; filename="CyberDec365_ISO27001_Report_{safe_org}.pdf"'
            return response

    return HttpResponse(html_string)
