import json
import os
from datetime import date, timedelta
from django.shortcuts import render, get_object_or_404, redirect
from django.http import HttpResponse, HttpResponseForbidden
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.views.decorators.http import require_POST
from accounts.models import Organization
from standards.models import Standard, Domain, Control
from audits.models import (
    Audit, AuditResponse, Evidence, CorrectiveAction, ActivityLog
)
from audits.services.scoring import calculate_compliance_score, get_domain_breakdown
from audits.services.database_bot import export_audits_workbook, query_database_bot

ALLOWED_EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg', '.docx', '.xlsx'}
MAX_UPLOAD_SIZE = 10 * 1024 * 1024  # 10 MB


def get_user_audits_qs(user):
    if not user.is_authenticated:
        return Audit.objects.none()
    profile = getattr(user, 'profile', None)
    if not profile or profile.is_admin or profile.is_auditor:
        return Audit.objects.all()
    if profile.is_client:
        if profile.organization:
            return Audit.objects.filter(organization=profile.organization)
        return Audit.objects.none()
    return Audit.objects.none()


def home_view(request):
    """
    Cyber Dec 365 Home Page presenting the 2 core destinations:
    1. Dashboard -> Audit Working Space & Compliance Analytics
    2. Database -> Excel Audit Repository & Lookup Bot
    """
    audits_qs = get_user_audits_qs(request.user)
    total_audits = audits_qs.count()
    in_progress_count = audits_qs.filter(status=Audit.STATUS_IN_PROGRESS).count()
    completed_count = audits_qs.filter(status=Audit.STATUS_COMPLETED).count()
    total_controls = Control.objects.count()
    total_domains = Domain.objects.count()
    open_capas = (
        CorrectiveAction.objects.filter(
            response__audit__in=audits_qs,
            state__in=[CorrectiveAction.STATE_OPEN, CorrectiveAction.STATE_IN_PROGRESS],
        ).count()
        if request.user.is_authenticated
        else 0
    )

    primary_audit = audits_qs.filter(status=Audit.STATUS_IN_PROGRESS).first() or audits_qs.first()
    primary_stats = calculate_compliance_score(primary_audit) if primary_audit else None

    context = {
        'total_audits': total_audits,
        'in_progress_count': in_progress_count,
        'completed_count': completed_count,
        'total_controls': total_controls,
        'total_domains': total_domains,
        'open_capas': open_capas,
        'primary_audit': primary_audit,
        'primary_stats': primary_stats,
    }
    return render(request, 'home.html', context)


@login_required
def dashboard_view(request):
    audits_qs = get_user_audits_qs(request.user)

    selected_audit = None
    audit_id = request.GET.get('audit_id')
    if audit_id:
        selected_audit = audits_qs.filter(id=audit_id).first()
    if not selected_audit:
        # Prefer In Progress audit first so Major NC & live assessment status are immediately visible,
        # or fall back to most recent audit.
        selected_audit = audits_qs.order_by('-start_date', '-id').first()

    stats = None
    domain_breakdown = []
    radar_labels = []
    radar_data = []
    doughnut_data = [0, 0, 0, 0, 0, 0]

    if selected_audit:
        stats = calculate_compliance_score(selected_audit)
        domain_breakdown = get_domain_breakdown(selected_audit)

        for d in domain_breakdown:
            radar_labels.append(d['code'])
            radar_data.append(d['stats']['compliance_pct'])

        c = stats['counts']
        doughnut_data = [
            c['major_nc'],
            c['minor_nc'],
            c['ofi'],
            c['no_finding'],
            c['not_applicable'],
            c['not_yet_assessed'],
        ]

    if selected_audit:
        open_capas = CorrectiveAction.objects.filter(
            response__audit=selected_audit,
            state__in=[CorrectiveAction.STATE_OPEN, CorrectiveAction.STATE_IN_PROGRESS]
        ).select_related('response__control').order_by('due_date')[:6]
    else:
        open_capas = []

    profile = getattr(request.user, 'profile', None)
    if profile and profile.is_client:
        recent_activity = ActivityLog.objects.filter(
            Q(user=request.user) | Q(object_repr__icontains=profile.organization.name)
        ).order_by('-timestamp')[:8] if profile.organization else []
    else:
        recent_activity = ActivityLog.objects.all().order_by('-timestamp')[:8]

    context = {
        'audits_list': audits_qs,
        'selected_audit': selected_audit,
        'stats': stats,
        'domain_breakdown': domain_breakdown,
        'radar_labels_json': json.dumps(radar_labels),
        'radar_data_json': json.dumps(radar_data),
        'doughnut_data_json': json.dumps(doughnut_data),
        'open_capas': open_capas,
        'recent_activity': recent_activity,
        'today': date.today(),
    }
    return render(request, 'dashboard/dashboard.html', context)


@login_required
def database_view(request):
    """
    Excel-style Audit Database view + Cyber Dec 365 Search/Lookup Bot.
    """
    audits_qs = get_user_audits_qs(request.user)
    active_tab = request.GET.get('tab', 'responses')
    audit_filter = request.GET.get('audit_id', '').strip()
    domain_filter = request.GET.get('domain', '').strip()
    status_filter = request.GET.get('status', '').strip()
    bot_query = request.GET.get('q', '').strip()

    audits_with_stats = []
    for a in audits_qs.select_related('organization', 'standard', 'auditor'):
        audits_with_stats.append({
            'audit': a,
            'stats': calculate_compliance_score(a),
        })

    responses_qs = AuditResponse.objects.filter(audit__in=audits_qs).select_related(
        'audit', 'audit__organization', 'control', 'control__domain'
    ).order_by('audit__organization__name', 'control__domain__order', 'control__order')

    if audit_filter:
        responses_qs = responses_qs.filter(audit_id=audit_filter)
    if domain_filter:
        responses_qs = responses_qs.filter(control__domain__code=domain_filter)
    if status_filter:
        responses_qs = responses_qs.filter(status=status_filter)

    capas_qs = CorrectiveAction.objects.filter(response__audit__in=audits_qs).select_related(
        'response__audit__organization', 'response__control'
    ).order_by('due_date')

    bot_result = query_database_bot(bot_query, audits_qs)

    context = {
        'audits_list': audits_qs,
        'audits_with_stats': audits_with_stats,
        'responses_rows': responses_qs[:120],
        'total_responses_count': responses_qs.count(),
        'capas_rows': capas_qs,
        'all_domains': Domain.objects.all().order_by('order'),
        'active_tab': active_tab,
        'audit_filter': audit_filter,
        'domain_filter': domain_filter,
        'status_filter': status_filter,
        'bot_query': bot_query,
        'bot_result': bot_result,
    }
    return render(request, 'database/database.html', context)


@login_required
def database_bot_query_htmx(request):
    """HTMX endpoint for the Cyber Dec 365 Audit Database Lookup Bot."""
    audits_qs = get_user_audits_qs(request.user)
    query = request.GET.get('q', '').strip() or request.POST.get('q', '').strip()
    bot_result = query_database_bot(query, audits_qs)
    return render(request, 'database/partials/bot_response.html', {'bot_result': bot_result})


@login_required
def database_export_excel_view(request):
    """Download all accessible audit data as a structured 3-sheet Excel workbook."""
    audits_qs = get_user_audits_qs(request.user)
    xlsx_bytes = export_audits_workbook(audits_qs, save_to_disk=True)
    response = HttpResponse(
        xlsx_bytes,
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = 'attachment; filename="CyberDec365_Audit_Database.xlsx"'
    return response


@login_required
def audit_list_view(request):
    audits_qs = get_user_audits_qs(request.user)

    status_filter = request.GET.get('status', '').strip()
    org_filter = request.GET.get('org', '').strip()

    if status_filter:
        audits_qs = audits_qs.filter(status=status_filter)
    if org_filter:
        audits_qs = audits_qs.filter(organization_id=org_filter)

    audits_with_stats = []
    for a in audits_qs.select_related('organization', 'standard', 'auditor'):
        audits_with_stats.append({
            'audit': a,
            'stats': calculate_compliance_score(a),
        })

    profile = getattr(request.user, 'profile', None)
    organizations = Organization.objects.all() if not (profile and profile.is_client) else []

    context = {
        'audits_with_stats': audits_with_stats,
        'organizations': organizations,
        'selected_status': status_filter,
        'selected_org': org_filter,
    }
    return render(request, 'audits/audit_list.html', context)


@login_required
def audit_create_view(request):
    profile = getattr(request.user, 'profile', None)
    if profile and profile.is_client:
        return HttpResponseForbidden("Client accounts cannot initiate audits.")

    if request.method == 'POST':
        org_id = request.POST.get('organization')
        standard_id = request.POST.get('standard')
        scope = request.POST.get('scope', 'Full ISMS Scope').strip()
        start_date = request.POST.get('start_date') or date.today()

        org = get_object_or_404(Organization, id=org_id)
        standard = get_object_or_404(Standard, id=standard_id) if standard_id else Standard.objects.first()

        audit = Audit.objects.create(
            organization=org,
            standard=standard,
            auditor=request.user,
            scope=scope,
            start_date=start_date,
            status=Audit.STATUS_IN_PROGRESS,
        )

        controls = Control.objects.filter(domain__standard=standard).order_by('order')
        responses = [
            AuditResponse(
                audit=audit,
                control=ctrl,
                status=AuditResponse.STATUS_NOT_YET_ASSESSED,
                applicable=True,
            )
            for ctrl in controls
        ]
        AuditResponse.objects.bulk_create(responses)

        ActivityLog.objects.create(
            user=request.user,
            action='Created New Audit',
            object_repr=f"{org.name} - {standard.name}:{standard.version}",
        )
        export_audits_workbook(Audit.objects.all(), save_to_disk=True)

        messages.success(request, f"Audit initiated for {org.name} with {len(responses)} controls.")
        return redirect('audit_workspace', audit_id=audit.id)

    organizations = Organization.objects.all()
    standards = Standard.objects.all()
    return render(request, 'audits/audit_create.html', {
        'organizations': organizations,
        'standards': standards,
        'today': date.today(),
    })


@login_required
def audit_workspace_view(request, audit_id):
    audits_qs = get_user_audits_qs(request.user)
    audit = get_object_or_404(audits_qs, id=audit_id)

    domain_filter = request.GET.get('domain', '').strip()
    status_filter = request.GET.get('status', '').strip()
    search_query = request.GET.get('search', '').strip()

    responses_qs = audit.responses.select_related('control', 'control__domain').prefetch_related(
        'evidence_files', 'corrective_actions'
    )

    if domain_filter:
        responses_qs = responses_qs.filter(control__domain__code=domain_filter)
    if status_filter:
        responses_qs = responses_qs.filter(status=status_filter)
    if search_query:
        responses_qs = responses_qs.filter(
            Q(control__control_id__icontains=search_query)
            | Q(control__title__icontains=search_query)
            | Q(control__short_description__icontains=search_query)
            | Q(comment__icontains=search_query)
        )

    responses_list = list(responses_qs.order_by('control__domain__order', 'control__order', 'control__control_id'))

    domains_map = {}
    for r in responses_list:
        d = r.control.domain
        if d.id not in domains_map:
            domains_map[d.id] = {'domain': d, 'responses': []}
        domains_map[d.id]['responses'].append(r)

    stats = calculate_compliance_score(audit)
    all_domains = Domain.objects.filter(standard=audit.standard).order_by('order')
    profile = getattr(request.user, 'profile', None)

    context = {
        'audit': audit,
        'grouped_domains': list(domains_map.values()),
        'all_domains': all_domains,
        'stats': stats,
        'domain_filter': domain_filter,
        'status_filter': status_filter,
        'search_query': search_query,
        'is_editable': audit.is_editable and not (profile and profile.is_client),
    }
    return render(request, 'audits/audit_workspace.html', context)


@login_required
def control_drawer_view(request, audit_id, response_id):
    audits_qs = get_user_audits_qs(request.user)
    audit = get_object_or_404(audits_qs, id=audit_id)
    response_obj = get_object_or_404(
        audit.responses.select_related('control', 'control__domain').prefetch_related('evidence_files', 'corrective_actions'),
        id=response_id,
    )

    profile = getattr(request.user, 'profile', None)
    is_auditor_or_admin = not (profile and profile.is_client)
    can_edit_status = is_auditor_or_admin and audit.is_editable

    context = {
        'audit': audit,
        'r': response_obj,
        'can_edit_status': can_edit_status,
        'can_upload_evidence': audit.is_editable,
        'can_raise_capa': is_auditor_or_admin and audit.is_editable,
        'status_choices': AuditResponse.STATUS_CHOICES,
    }
    return render(request, 'audits/partials/drawer_content.html', context)


@login_required
@require_POST
def response_update_htmx(request, audit_id, response_id):
    audits_qs = get_user_audits_qs(request.user)
    audit = get_object_or_404(audits_qs, id=audit_id)

    profile = getattr(request.user, 'profile', None)
    if profile and profile.is_client:
        return HttpResponseForbidden("Client accounts cannot alter finding statuses.")
    if not audit.is_editable:
        return HttpResponseForbidden("This completed audit is archived and read-only.")

    response_obj = get_object_or_404(audit.responses, id=response_id)
    old_status = response_obj.status

    new_status = request.POST.get('status', response_obj.status)
    comment = request.POST.get('comment', response_obj.comment)
    na_justification = request.POST.get('na_justification', response_obj.na_justification)

    applicable = new_status != AuditResponse.STATUS_NOT_APPLICABLE

    response_obj.status = new_status
    response_obj.comment = comment
    response_obj.applicable = applicable
    response_obj.na_justification = na_justification
    response_obj.updated_by = request.user
    response_obj.save()

    if old_status != new_status:
        ActivityLog.objects.create(
            user=request.user,
            action=f"Changed Status: {old_status} -> {new_status}",
            object_repr=f"{audit.organization.name} - {response_obj.control.control_id}",
        )
        export_audits_workbook(Audit.objects.all(), save_to_disk=True)

    stats = calculate_compliance_score(audit)
    context = {
        'r': response_obj,
        'audit': audit,
        'stats': stats,
        'is_editable': audit.is_editable,
        'is_client': False,
    }

    row_html = render(request, 'audits/partials/control_row.html', context).content.decode('utf-8')
    progress_html = render(request, 'audits/partials/progress_header.html', context).content.decode('utf-8')
    return HttpResponse(row_html + progress_html)


@login_required
@require_POST
def evidence_upload_view(request, audit_id, response_id):
    audits_qs = get_user_audits_qs(request.user)
    audit = get_object_or_404(audits_qs, id=audit_id)
    if not audit.is_editable:
        return HttpResponseForbidden("Completed audits are read-only; evidence uploads are locked.")

    response_obj = get_object_or_404(audit.responses, id=response_id)
    files = request.FILES.getlist('evidence_file')
    if not files:
        messages.error(request, "No file selected for upload.")
        return redirect('audit_workspace', audit_id=audit.id)

    uploaded_count = 0
    for f in files:
        ext = os.path.splitext(f.name)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            messages.error(request, f"Rejected '{f.name}': Allowed extensions are pdf, png, jpg, docx, xlsx.")
            continue
        if f.size > MAX_UPLOAD_SIZE:
            messages.error(request, f"Rejected '{f.name}': Exceeds 10 MB limit.")
            continue

        Evidence.objects.create(
            response=response_obj,
            file=f,
            file_name=f.name,
            file_size=f.size,
            uploaded_by=request.user,
        )
        uploaded_count += 1

    if uploaded_count > 0:
        ActivityLog.objects.create(
            user=request.user,
            action=f"Uploaded {uploaded_count} evidence file(s)",
            object_repr=f"{response_obj.control.control_id} - {audit.organization.name}",
        )
        messages.success(request, f"Uploaded {uploaded_count} evidence file(s) to {response_obj.control.control_id}.")

    return redirect('audit_workspace', audit_id=audit.id)


@login_required
@require_POST
def raise_corrective_action_view(request, audit_id, response_id):
    audits_qs = get_user_audits_qs(request.user)
    audit = get_object_or_404(audits_qs, id=audit_id)
    response_obj = get_object_or_404(audit.responses, id=response_id)

    profile = getattr(request.user, 'profile', None)
    if profile and profile.is_client:
        return HttpResponseForbidden("Only auditors or admins can raise corrective actions.")
    if not audit.is_editable:
        return HttpResponseForbidden("Completed audits are read-only.")

    title = request.POST.get('title', f'Remediate {response_obj.control.control_id}').strip()
    owner = request.POST.get('owner', 'Security Lead').strip()
    due_date = request.POST.get('due_date') or (date.today() + timedelta(days=30))

    capa = CorrectiveAction.objects.create(
        response=response_obj,
        title=title,
        owner=owner,
        due_date=due_date,
        state=CorrectiveAction.STATE_OPEN,
    )

    ActivityLog.objects.create(
        user=request.user,
        action=f"Raised Corrective Action: {capa.title}",
        object_repr=f"{response_obj.control.control_id} - Owner: {owner}",
    )
    export_audits_workbook(Audit.objects.all(), save_to_disk=True)
    messages.success(request, f"Corrective action created for {response_obj.control.control_id}.")
    return redirect('audit_workspace', audit_id=audit.id)


@login_required
@require_POST
def audit_complete_toggle(request, audit_id):
    profile = getattr(request.user, 'profile', None)
    if profile and profile.is_client:
        return HttpResponseForbidden("Client accounts cannot alter audit lifecycle status.")

    audits_qs = get_user_audits_qs(request.user)
    audit = get_object_or_404(audits_qs, id=audit_id)

    if audit.status == Audit.STATUS_COMPLETED:
        audit.status = Audit.STATUS_IN_PROGRESS
        action_msg = "Reopened audit as In Progress"
    else:
        audit.status = Audit.STATUS_COMPLETED
        action_msg = "Marked audit as Completed and Read-Only"

    audit.save()
    ActivityLog.objects.create(
        user=request.user,
        action=action_msg,
        object_repr=f"{audit.organization.name} - {audit.standard.name}",
    )
    export_audits_workbook(Audit.objects.all(), save_to_disk=True)
    messages.success(request, f"Audit status updated to {audit.status}.")
    return redirect('audit_workspace', audit_id=audit.id)


@login_required
def corrective_actions_list_view(request):
    audits_qs = get_user_audits_qs(request.user)
    capas_qs = CorrectiveAction.objects.filter(response__audit__in=audits_qs).select_related(
        'response__control', 'response__audit__organization'
    ).order_by('due_date')

    state_filter = request.GET.get('state', '').strip()
    if state_filter:
        capas_qs = capas_qs.filter(state=state_filter)

    context = {
        'capas': capas_qs,
        'selected_state': state_filter,
        'state_choices': CorrectiveAction.STATE_CHOICES,
        'today': date.today(),
    }
    return render(request, 'audits/corrective_actions.html', context)


@login_required
@require_POST
def corrective_action_update_view(request, capa_id):
    audits_qs = get_user_audits_qs(request.user)
    capa = get_object_or_404(CorrectiveAction.objects.filter(response__audit__in=audits_qs), id=capa_id)

    new_state = request.POST.get('state', capa.state)
    closure_note = request.POST.get('closure_note', capa.closure_note)

    old_state = capa.state
    capa.state = new_state
    capa.closure_note = closure_note
    capa.save()

    ActivityLog.objects.create(
        user=request.user,
        action=f"Updated CAPA state: {old_state} -> {new_state}",
        object_repr=f"{capa.response.control.control_id} ({capa.owner})",
    )
    export_audits_workbook(Audit.objects.all(), save_to_disk=True)
    messages.success(request, f"Corrective Action for {capa.response.control.control_id} updated.")
    return redirect('corrective_actions_list')
