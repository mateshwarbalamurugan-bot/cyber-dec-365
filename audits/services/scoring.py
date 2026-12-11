from typing import Dict, Any, Optional
from audits.models import Audit, AuditResponse
from standards.models import Domain


def calculate_compliance_score(audit: Audit, domain: Optional[Domain] = None) -> Dict[str, Any]:
    """
    Computes ISO 27001 Compliance % and finding distributions according to the rule:
    Compliance % = (No Finding + OFI) / (all applicable controls) * 100
    Excludes controls marked Not Applicable (applicable=False or status='Not Applicable').
    Returns detailed metrics dictionary.
    """
    qs = audit.responses.select_related('control', 'control__domain')
    if domain:
        qs = qs.filter(control__domain=domain)

    responses = list(qs)
    total_controls = len(responses)

    counts = {
        'major_nc': 0,
        'minor_nc': 0,
        'ofi': 0,
        'no_finding': 0,
        'not_applicable': 0,
        'not_yet_assessed': 0,
    }

    for r in responses:
        if r.status == AuditResponse.STATUS_NOT_APPLICABLE or not r.applicable:
            counts['not_applicable'] += 1
        elif r.status == AuditResponse.STATUS_MAJOR_NC:
            counts['major_nc'] += 1
        elif r.status == AuditResponse.STATUS_MINOR_NC:
            counts['minor_nc'] += 1
        elif r.status == AuditResponse.STATUS_OFI:
            counts['ofi'] += 1
        elif r.status == AuditResponse.STATUS_NO_FINDING:
            counts['no_finding'] += 1
        else:
            counts['not_yet_assessed'] += 1

    applicable_count = total_controls - counts['not_applicable']
    compliant_findings = counts['no_finding'] + counts['ofi']

    if applicable_count > 0:
        compliance_pct = round((compliant_findings / applicable_count) * 100, 1)
    else:
        compliance_pct = 0.0

    assessed_count = total_controls - counts['not_yet_assessed']
    progress_pct = round((assessed_count / total_controls * 100), 1) if total_controls > 0 else 0.0

    is_certification_ready = (counts['major_nc'] == 0) and (assessed_count == total_controls)

    return {
        'compliance_pct': compliance_pct,
        'progress_pct': progress_pct,
        'total_controls': total_controls,
        'applicable_count': applicable_count,
        'assessed_count': assessed_count,
        'compliant_count': compliant_findings,
        'counts': counts,
        'has_major_nc': counts['major_nc'] > 0,
        'is_certification_ready': is_certification_ready,
    }


def get_domain_breakdown(audit: Audit) -> list[Dict[str, Any]]:
    """
    Returns compliance scores and stats grouped by domain for radar charts and tables.
    """
    domains = Domain.objects.filter(standard=audit.standard).order_by('order', 'code')
    results = []
    for d in domains:
        stats = calculate_compliance_score(audit, domain=d)
        results.append({
            'domain_id': d.id,
            'code': d.code,
            'name': d.name,
            'stats': stats,
        })
    return results
