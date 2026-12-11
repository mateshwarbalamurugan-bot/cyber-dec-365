"""
Cyber Dec 365 — Excel Audit Database Sync & Intelligent Lookup Bot
Provides:
1. Multi-sheet Excel (.xlsx) export & sync of audits, control responses, and corrective actions.
2. Deterministic local Lookup Bot that parses user queries (control ID, domain, status, organization,
   keyword, or CAPA), finds matching records, and generates a crisp "Small Outlook" explanation.
"""
import io
import os
import re
import tempfile
from pathlib import Path
from typing import Dict, Any, List
from django.conf import settings
from django.db.models import Q
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from standards.models import Domain, Control
from audits.models import Audit, AuditResponse, CorrectiveAction
from audits.services.scoring import calculate_compliance_score


DEFAULT_WORKBOOK_PATH = (
    Path(tempfile.gettempdir()) / 'CyberDec365_Audit_Database.xlsx'
    if os.getenv('VERCEL')
    else Path(settings.BASE_DIR) / 'data' / 'CyberDec365_Audit_Database.xlsx'
)


def export_audits_workbook(audits_qs, save_to_disk: bool = False) -> bytes:
    """
    Exports all accessible audits, control responses, and corrective actions into a formatted
    3-sheet Excel workbook ('Audits Summary', 'Control Responses', 'Corrective Actions').
    """
    wb = Workbook()
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")

    # Sheet 1: Audits Summary
    ws_audits = wb.active
    ws_audits.title = "Audits Summary"
    audit_headers = [
        "Audit ID", "Organization", "Standard", "Scope", "Start Date", "Lifecycle Status",
        "Compliance %", "Progress %", "Applicable Controls", "Major NC", "Minor NC",
        "OFI", "No Finding", "Not Applicable", "Not Yet Assessed", "Readiness"
    ]
    ws_audits.append(audit_headers)
    for idx in range(1, len(audit_headers) + 1):
        c = ws_audits.cell(row=1, column=idx)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="left", vertical="center")

    audits_list = list(audits_qs.select_related('organization', 'standard', 'auditor'))
    for audit in audits_list:
        st = calculate_compliance_score(audit)
        readiness = (
            "Not certification-ready (Major NC)"
            if st['has_major_nc']
            else ("Audit-ready" if st['is_certification_ready'] else "In progress")
        )
        ws_audits.append([
            audit.id,
            audit.organization.name,
            f"{audit.standard.name}:{audit.standard.version}",
            audit.scope,
            audit.start_date.isoformat(),
            audit.status,
            st['compliance_pct'],
            st['progress_pct'],
            st['applicable_count'],
            st['counts']['major_nc'],
            st['counts']['minor_nc'],
            st['counts']['ofi'],
            st['counts']['no_finding'],
            st['counts']['not_applicable'],
            st['counts']['not_yet_assessed'],
            readiness,
        ])

    # Sheet 2: Control Responses
    ws_resp = wb.create_sheet(title="Control Responses")
    resp_headers = [
        "Response ID", "Audit ID", "Organization", "Domain Code", "Domain Name",
        "Control ID", "Control Title", "Finding Status", "Applicable",
        "N/A Justification", "Auditor Comment", "Required Evidence", "Last Updated"
    ]
    ws_resp.append(resp_headers)
    for idx in range(1, len(resp_headers) + 1):
        c = ws_resp.cell(row=1, column=idx)
        c.fill = header_fill
        c.font = header_font

    responses_qs = AuditResponse.objects.filter(audit__in=audits_list).select_related(
        'audit__organization', 'control__domain'
    ).order_by('audit_id', 'control__domain__order', 'control__order')

    for r in responses_qs:
        ws_resp.append([
            r.id,
            r.audit_id,
            r.audit.organization.name,
            r.control.domain.code,
            r.control.domain.name,
            r.control.control_id,
            r.control.title,
            r.status,
            "Yes" if r.applicable and r.status != AuditResponse.STATUS_NOT_APPLICABLE else "No",
            r.na_justification,
            r.comment,
            r.control.required_evidence,
            r.updated_at.strftime("%Y-%m-%d %H:%M"),
        ])

    # Sheet 3: Corrective Actions
    ws_capa = wb.create_sheet(title="Corrective Actions")
    capa_headers = [
        "CAPA ID", "Organization", "Control ID", "Control Title", "Finding Status",
        "Action Title", "Owner", "Due Date", "State", "Closure Note"
    ]
    ws_capa.append(capa_headers)
    for idx in range(1, len(capa_headers) + 1):
        c = ws_capa.cell(row=1, column=idx)
        c.fill = header_fill
        c.font = header_font

    capas_qs = CorrectiveAction.objects.filter(response__audit__in=audits_list).select_related(
        'response__audit__organization', 'response__control'
    ).order_by('due_date')

    for ca in capas_qs:
        ws_capa.append([
            ca.id,
            ca.response.audit.organization.name,
            ca.response.control.control_id,
            ca.response.control.title,
            ca.response.status,
            ca.title,
            ca.owner,
            ca.due_date.isoformat(),
            ca.state,
            ca.closure_note,
        ])

    # Auto-width columns across sheets
    for ws in [ws_audits, ws_resp, ws_capa]:
        for col in ws.columns:
            max_len = max(len(str(cell.value or '')) for cell in col)
            ws.column_dimensions[col[0].column_letter].width = min(max(max_len + 3, 12), 48)

    if save_to_disk:
        os.makedirs(DEFAULT_WORKBOOK_PATH.parent, exist_ok=True)
        wb.save(DEFAULT_WORKBOOK_PATH)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def query_database_bot(raw_query: str, audits_qs) -> Dict[str, Any]:
    """
    Searches across accessible Audits, Domains, Controls, AuditResponses, and CorrectiveActions
    and returns structured findings plus a concise 'Small Outlook' explanation of what it is.
    """
    q = (raw_query or '').strip()
    if not q:
        return {
            'query': '',
            'intent': 'help',
            'outlook_title': 'Cyber Dec 365 Database Lookup Bot',
            'outlook_summary': (
                'Ask for any control ID (e.g. A.8.2 or 6.1), ISO domain (e.g. A.5, Physical, Clauses 4-10), '
                'finding severity (Major NC, Minor NC, OFI), organization name, or keyword (e.g. encryption, access, CAPA).'
            ),
            'matches': [],
            'domain_cards': [],
            'audit_cards': [],
            'capa_cards': [],
            'total_hits': 0,
        }

    q_lower = q.lower()
    audits_list = list(audits_qs.select_related('organization', 'standard', 'auditor'))

    # 1. Detect control ID token (e.g. A.8.2, 4.1, 10.2)
    cid_match = re.search(r'\b(A\.\d+\.\d+|\d+\.\d+)\b', q, re.IGNORECASE)
    exact_cid = cid_match.group(1).upper() if cid_match else None

    # 2. Search Domains
    domain_hits = []
    domains_qs = Domain.objects.all().order_by('order')
    for d in domains_qs:
        if (
            d.code.lower() in q_lower
            or q_lower in d.code.lower()
            or q_lower in d.name.lower()
            or any(tok in d.name.lower() for tok in q_lower.split() if len(tok) > 3)
        ):
            ctrl_count = d.controls.count()
            per_audit_scores = []
            for a in audits_list:
                st = calculate_compliance_score(a, domain=d)
                per_audit_scores.append({
                    'audit_id': a.id,
                    'org_name': a.organization.name,
                    'score': st['compliance_pct'],
                    'major_nc': st['counts']['major_nc'],
                    'minor_nc': st['counts']['minor_nc'],
                    'applicable': st['applicable_count'],
                })
            domain_hits.append({
                'domain': d,
                'control_count': ctrl_count,
                'audit_scores': per_audit_scores,
            })

    # 3. Search Audits / Organizations
    audit_hits = []
    for a in audits_list:
        if (
            q_lower in a.organization.name.lower()
            or q_lower in a.scope.lower()
            or q_lower in a.status.lower()
        ):
            st = calculate_compliance_score(a)
            audit_hits.append({'audit': a, 'stats': st})

    # 4. Search Corrective Actions
    capa_qs = CorrectiveAction.objects.filter(response__audit__in=audits_list).select_related(
        'response__audit__organization', 'response__control'
    )
    if 'capa' in q_lower or 'corrective' in q_lower or 'action' in q_lower or 'overdue' in q_lower:
        capa_hits = list(capa_qs[:12])
    else:
        capa_hits = list(capa_qs.filter(
            Q(title__icontains=q)
            | Q(description__icontains=q)
            | Q(owner__icontains=q)
            | Q(state__icontains=q)
            | Q(closure_note__icontains=q)
            | Q(response__control__control_id__icontains=q)
            | Q(response__audit__organization__name__icontains=q)
        )[:12])

    # 5. Search Control Responses across visible audits
    resp_qs = AuditResponse.objects.filter(audit__in=audits_list).select_related(
        'audit', 'audit__organization', 'control', 'control__domain'
    )

    # Check status-intent keywords
    status_terms = {
        'major nc': AuditResponse.STATUS_MAJOR_NC,
        'major': AuditResponse.STATUS_MAJOR_NC,
        'minor nc': AuditResponse.STATUS_MINOR_NC,
        'minor': AuditResponse.STATUS_MINOR_NC,
        'ofi': AuditResponse.STATUS_OFI,
        'no finding': AuditResponse.STATUS_NO_FINDING,
        'not applicable': AuditResponse.STATUS_NOT_APPLICABLE,
        'n/a': AuditResponse.STATUS_NOT_APPLICABLE,
        'not yet assessed': AuditResponse.STATUS_NOT_YET_ASSESSED,
        'pending': AuditResponse.STATUS_NOT_YET_ASSESSED,
    }
    matched_status = None
    for term, st_val in status_terms.items():
        if term in q_lower:
            matched_status = st_val
            break

    if exact_cid:
        matched_resps = list(resp_qs.filter(control__control_id__iexact=exact_cid))
        if not matched_resps:
            matched_resps = list(resp_qs.filter(control__control_id__icontains=exact_cid))
    elif matched_status:
        matched_resps = list(resp_qs.filter(status=matched_status)[:20])
    else:
        tokens = [t for t in re.split(r'\s+', q) if len(t) >= 2]
        query_filter = (
            Q(control__control_id__icontains=q)
            | Q(control__title__icontains=q)
            | Q(control__short_description__icontains=q)
            | Q(control__required_evidence__icontains=q)
            | Q(control__domain__code__icontains=q)
            | Q(control__domain__name__icontains=q)
            | Q(comment__icontains=q)
            | Q(na_justification__icontains=q)
            | Q(audit__organization__name__icontains=q)
        )
        for tok in tokens:
            if tok.lower() not in ('what', 'is', 'the', 'show', 'find', 'tell', 'me', 'about', 'for', 'in', 'all', 'controls', 'status'):
                query_filter |= (
                    Q(control__title__icontains=tok)
                    | Q(control__short_description__icontains=tok)
                    | Q(control__control_id__icontains=tok)
                    | Q(comment__icontains=tok)
                )
        matched_resps = list(resp_qs.filter(query_filter).distinct()[:20])

    # Build the concise "Small Outlook" explaining what the matched item is
    total_hits = len(matched_resps) + len(domain_hits) + len(audit_hits) + len(capa_hits)

    if exact_cid and matched_resps:
        ctrl = matched_resps[0].control
        statuses_summary = ", ".join(f"{r.audit.organization.name}: {r.status}" for r in matched_resps)
        outlook_title = f"Control {ctrl.control_id} — {ctrl.title}"
        outlook_summary = (
            f"{ctrl.short_description} This control sits under {ctrl.domain.code} ({ctrl.domain.name}). "
            f"Expected objective evidence: {ctrl.required_evidence or 'documented policies and audit logs'}. "
            f"Current status across visible audits: {statuses_summary}."
        )
        intent = 'control'
    elif domain_hits and not exact_cid:
        d = domain_hits[0]['domain']
        ctrl_cnt = domain_hits[0]['control_count']
        score_text = "; ".join(
            f"{s['org_name']}: {s['score']}% ({s['major_nc']} Major NC)"
            for s in domain_hits[0]['audit_scores']
        )
        outlook_title = f"Domain {d.code} — {d.name}"
        outlook_summary = (
            f"ISO/IEC 27001:2022 domain covering {ctrl_cnt} controls focused on {d.name.lower()}. "
            f"Compliance breakdown across stored audits: {score_text or 'No active audits recorded'}."
        )
        intent = 'domain'
        if not matched_resps:
            matched_resps = list(resp_qs.filter(control__domain=d)[:20])
    elif matched_status:
        org_names = sorted(set(r.audit.organization.name for r in matched_resps))
        outlook_title = f"Finding Filter — {matched_status}"
        if matched_status == AuditResponse.STATUS_MAJOR_NC:
            meaning = "a systemic breakdown or total absence of a required ISO 27001 control that blocks certification readiness until resolved."
        elif matched_status == AuditResponse.STATUS_MINOR_NC:
            meaning = "a partial or isolated lapse in control implementation that requires a tracked corrective action."
        elif matched_status == AuditResponse.STATUS_OFI:
            meaning = "an Opportunity for Improvement — compliant today (counts toward Compliance %), with an optimization recommendation."
        elif matched_status == AuditResponse.STATUS_NOT_APPLICABLE:
            meaning = "a control excluded from scope via Statement of Applicability (SoA) justification; excluded from Compliance % denominator."
        elif matched_status == AuditResponse.STATUS_NO_FINDING:
            meaning = "full conformance backed by verified objective evidence."
        else:
            meaning = "a control awaiting auditor evaluation."
        outlook_summary = (
            f"'{matched_status}' indicates {meaning} "
            f"Found {len(matched_resps)} matching row(s) across {', '.join(org_names) if org_names else 'no audits'}."
        )
        intent = 'status'
    elif audit_hits:
        top = audit_hits[0]
        a = top['audit']
        st = top['stats']
        readiness = "Not certification-ready (Major NC active)" if st['has_major_nc'] else ("Audit-ready" if st['is_certification_ready'] else "Assessment in progress")
        outlook_title = f"Organization Audit — {a.organization.name}"
        outlook_summary = (
            f"{a.organization.name} ({a.standard.name}:{a.standard.version}, status: {a.status}) covers scope: '{a.scope}'. "
            f"Current compliance score is {st['compliance_pct']}% ({st['assessed_count']}/{st['total_controls']} assessed; {readiness})."
        )
        intent = 'organization'
    elif capa_hits:
        outlook_title = f"Corrective Actions (CAPA) Match — '{q}'"
        outlook_summary = (
            f"Corrective Actions track formal remediation of Major and Minor Non-Conformities with assigned owners and target dates. "
            f"Located {len(capa_hits)} matching CAPA record(s) in the audit database."
        )
        intent = 'capa'
    elif matched_resps:
        first_ctrl = matched_resps[0].control
        outlook_title = f"Search Outlook — '{q}'"
        outlook_summary = (
            f"Matched {len(matched_resps)} control response row(s) in the database. "
            f"Top match is {first_ctrl.control_id} ({first_ctrl.title}): {first_ctrl.short_description}"
        )
        intent = 'keyword'
    else:
        outlook_title = f"No Direct Match for '{q}'"
        outlook_summary = (
            "No matching controls, domains, organizations, or findings were found in your accessible database rows. "
            "Try searching a control ID like 'A.8.2', a domain like 'A.5' or 'Physical', or a finding type like 'Major NC'."
        )
        intent = 'empty'

    return {
        'query': q,
        'intent': intent,
        'outlook_title': outlook_title,
        'outlook_summary': outlook_summary,
        'matches': matched_resps,
        'domain_cards': domain_hits,
        'audit_cards': audit_hits,
        'capa_cards': capa_hits,
        'total_hits': total_hits,
    }
