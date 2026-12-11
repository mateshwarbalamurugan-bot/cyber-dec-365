"""
Generates data/ISO27001_checklist.xlsx with sheet "Audit Checklist" and columns:
Clause/Section, Control, Control Description, Required Evidence
Grouped across: Clauses 4-10, A.5 Organizational, A.6 People, A.7 Physical, A.8 Technological.
"""
import os
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

# 45 concise, paraphrased ISO/IEC 27001:2022 controls across all 5 required domains
SAMPLE_CONTROLS = [
    # Clauses 4-10
    ("Clauses 4-10", "4.1 Understanding the organization and its context", "Identify internal and external issues relevant to the purpose and strategic direction of the ISMS.", "Context register, PESTLE/SWOT review, board strategy minutes"),
    ("Clauses 4-10", "4.2 Needs and expectations of interested parties", "Determine stakeholders relevant to the ISMS along with their legal, regulatory, and contractual obligations.", "Interested parties register, compliance obligation matrix"),
    ("Clauses 4-10", "4.3 Determining the scope of the ISMS", "Define the physical, logical, and organizational boundaries and applicability of the management system.", "Approved ISMS Scope Statement, network boundary diagram"),
    ("Clauses 4-10", "4.4 Information security management system", "Establish, implement, maintain, and continually improve ISMS processes and their interactions.", "ISMS manual, process interaction map"),
    ("Clauses 4-10", "5.1 Leadership and commitment", "Top management demonstrates commitment by aligning security policy with strategy and providing resources.", "Executive steering committee minutes, approved security budget"),
    ("Clauses 4-10", "5.2 Information security policy", "Maintain an executive-approved information security policy communicated internally and to relevant parties.", "Signed Information Security Policy, intranet publication proof"),
    ("Clauses 4-10", "5.3 Roles, responsibilities and authorities", "Assign and communicate information security governance roles and reporting authorities.", "RACI matrix, security job descriptions, org chart"),
    ("Clauses 4-10", "6.1 Actions to address risks and opportunities", "Operate a repeatable risk assessment and risk treatment process aligned to risk acceptance criteria.", "Risk assessment methodology, Risk Register, Risk Treatment Plan"),
    ("Clauses 4-10", "6.2 Information security objectives", "Set measurable security objectives across relevant functions and track progress.", "Annual security OKRs/KPI dashboard, quarterly measurement logs"),
    ("Clauses 4-10", "6.3 Planning of changes", "Assess security impact and resource needs before making planned changes to the ISMS.", "Change advisory board (CAB) tickets, ISMS change log"),
    ("Clauses 4-10", "7.1 Resources", "Provide adequate personnel, budget, and tooling required for ongoing ISMS operations.", "Staffing plan, security tooling inventory, budget sign-off"),
    ("Clauses 4-10", "7.2 Competence", "Verify that personnel performing security-impacting roles hold required skills, training, or certifications.", "Training records, professional certifications, role qualification reviews"),
    ("Clauses 4-10", "7.3 Awareness", "Ensure employees understand the security policy, their contribution, and consequences of nonconformance.", "Annual security awareness completion logs, phishing test metrics"),
    ("Clauses 4-10", "7.4 Communication", "Define what, when, with whom, and how security matters are communicated internally and externally.", "Security communication matrix, incident notification templates"),
    ("Clauses 4-10", "7.5 Documented information", "Control creation, approval, versioning, retention, and distribution of ISMS documentation.", "Document control procedure, version history, review approval logs"),
    ("Clauses 4-10", "8.1 Operational planning and control", "Plan, execute, and verify operational security processes and outsourced process controls.", "Standard operating procedures, vendor SLA governance records"),
    ("Clauses 4-10", "8.2 Information security risk assessment", "Perform risk assessments on a planned cadence and upon major architectural or business changes.", "Dated risk assessment report, risk owner sign-off"),
    ("Clauses 4-10", "8.3 Information security risk treatment", "Execute risk treatment plans and capture residual risk sign-offs from designated owners.", "Statement of Applicability (SoA), signed risk acceptance forms"),
    ("Clauses 4-10", "9.1 Monitoring, measurement, analysis and evaluation", "Measure control effectiveness and ISMS performance using defined metrics and evaluation schedules.", "Monthly security KPI reports, SIEM monitoring dashboards"),
    ("Clauses 4-10", "9.2 Internal audit", "Conduct independent internal audits at planned intervals to verify conformity with standard and internal rules.", "Internal audit schedule, independent auditor report, audit workpapers"),
    ("Clauses 4-10", "9.3 Management review", "Top management reviews ISMS suitability, adequacy, and effectiveness on a planned cadence.", "Management review deck, attendance list, signed action minutes"),
    ("Clauses 4-10", "10.1 Continual improvement", "Continuously enhance the ISMS based on audit findings, incidents, and operational metrics.", "Continual improvement register, post-incident review actions"),
    ("Clauses 4-10", "10.2 Nonconformity and corrective action", "Investigate nonconformities, eliminate root causes, implement corrective actions, and verify effectiveness.", "Corrective Action Register (CAPA), root cause analysis logs"),

    # A.5 Organizational
    ("A.5 Organizational", "A.5.1 Policies for information security", "Define topic-specific security policies approved by leadership and reviewed at planned intervals.", "Policy repository, annual executive sign-off"),
    ("A.5 Organizational", "A.5.2 Information security roles and responsibilities", "Allocate security responsibilities clearly across teams, asset owners, and incident responders.", "Security charter, asset ownership register"),
    ("A.5 Organizational", "A.5.3 Segregation of duties", "Separate conflicting duties and sensitive privileges to reduce fraud or accidental error.", "Prod vs Dev access matrix, dual-approval workflow logs"),
    ("A.5 Organizational", "A.5.7 Threat intelligence", "Collect and analyze threat intelligence relevant to the technology stack to inform defenses.", "Threat feed subscriptions, vulnerability advisory triage logs"),
    ("A.5 Organizational", "A.5.8 Information security in project management", "Embed security gates, threat modeling, and reviews across project lifecycles.", "SDLC security checklist, architecture review sign-offs"),
    ("A.5 Organizational", "A.5.15 Access control", "Enforce identity and access rules governing physical and logical access to information assets.", "Access Control Policy, RBAC matrix, onboarding/access approvals"),
    ("A.5 Organizational", "A.5.23 Information security for cloud services", "Manage acquisition, configuration, monitoring, and exit processes for cloud services.", "Cloud governance policy, provider SOC 2/ISO reports, shared responsibility matrix"),
    ("A.5 Organizational", "A.5.29 Information security during disruption", "Maintain security controls and resilience objectives during business disruptions.", "Business Continuity Plan (BCP), Disaster Recovery test report"),

    # A.6 People
    ("A.6 People", "A.6.1 Screening", "Conduct background verification checks on candidates commensurate with role sensitivity and local law.", "HR background check policy, anonymized verification logs"),
    ("A.6 People", "A.6.2 Terms and conditions of employment", "Include confidentiality and information security obligations in employment and contractor agreements.", "Signed employment contracts, NDA templates"),
    ("A.6 People", "A.6.3 Information security awareness, education and training", "Provide role-appropriate security awareness training at onboarding and regularly thereafter.", "LMS completion exports (>95% target), training syllabus"),
    ("A.6 People", "A.6.4 Disciplinary process", "Maintain a communicated disciplinary process for staff who violate security policies.", "Employee handbook disciplinary clause, HR escalation procedure"),
    ("A.6 People", "A.6.5 Responsibilities after termination or change of employment", "Enforce ongoing confidentiality obligations and revoke access promptly on role change or exit.", "Offboarding checklist, IAM revocation timestamps"),

    # A.7 Physical
    ("A.7 Physical", "A.7.1 Physical security perimeters", "Establish defined physical perimeters protecting facilities that house sensitive information assets.", "Facility floor plan showing security zones, perimeter assessment"),
    ("A.7 Physical", "A.7.2 Physical entry", "Restrict physical entry to authorized personnel using badge controls, visitor logs, and escorts.", "Badge access logs, visitor sign-in logbook"),
    ("A.7 Physical", "A.7.3 Securing offices, rooms and facilities", "Apply clear-desk/clear-screen rules and physical locks for offices and sensitive rooms.", "Clear desk audit logs, server room lock inspection records"),
    ("A.7 Physical", "A.7.4 Physical security monitoring", "Continuously monitor premises for unauthorized entry via alarms and CCTV systems.", "CCTV coverage map, alarm monitoring contract, test logs"),
    ("A.7 Physical", "A.7.10 Storage media", "Control removable and fixed storage media throughout handling, transport, encryption, and disposal.", "Media sanitization certificates, endpoint encryption status"),

    # A.8 Technological
    ("A.8 Technological", "A.8.1 User endpoint devices", "Protect corporate and BYOD endpoints with encryption, MDM policies, and screen locks.", "MDM compliance dashboard, BitLocker/FileVault encryption proof"),
    ("A.8 Technological", "A.8.2 Privileged access rights", "Strictly restrict, vault, and periodically review administrative and root access privileges.", "PAM vault logs, MFA enforcement proof, quarterly admin access review"),
    ("A.8 Technological", "A.8.3 Information access restriction", "Restrict application and database access to authorized users following least-privilege rules.", "IAM role policies, application permission audit"),
    ("A.8 Technological", "A.8.7 Protection against malware", "Deploy centrally managed anti-malware/EDR agents with automated signature and behavioral updates.", "EDR console health report, malware alert triage log"),
    ("A.8 Technological", "A.8.8 Management of technical vulnerabilities", "Continuously scan systems for vulnerabilities and remediate findings within defined SLAs.", "Vulnerability scan reports, patch compliance SLA tracking"),
    ("A.8 Technological", "A.8.9 Configuration management", "Establish, harden, monitor, and drift-check system configurations across servers and cloud.", "CIS benchmark reports, IaC security scan logs"),
    ("A.8 Technological", "A.8.20 Networks security", "Segment, filter, and monitor network traffic across corporate, cloud, and production zones.", "Firewall rule review logs, VPC segmentation diagram, IDS alerts"),
    ("A.8 Technological", "A.8.24 Use of cryptography", "Enforce approved cryptographic algorithms, TLS standards, and key lifecycle management.", "Cryptographic standard policy, TLS scan output, KMS rotation policy"),
    ("A.8 Technological", "A.8.28 Secure coding", "Apply secure coding standards, code reviews, and SAST/DAST gates within engineering pipelines.", "PR review policy, SAST/DAST pipeline reports, OWASP checklist"),
]


def generate_sample_file(filepath="data/ISO27001_checklist.xlsx"):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "Audit Checklist"

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    thin_border = Border(
        left=Side(style='thin', color='CBD5E1'),
        right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'),
        bottom=Side(style='thin', color='CBD5E1'),
    )

    headers = ["Clause/Section", "Control", "Control Description", "Required Evidence"]
    ws.append(headers)

    for col_idx in range(1, 5):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")
        cell.border = thin_border

    for item in SAMPLE_CONTROLS:
        ws.append(list(item))

    for col in ws.columns:
        max_len = max(len(str(cell.value or '')) for cell in col)
        col_letter = col[0].column_letter
        ws.column_dimensions[col_letter].width = min(max(max_len + 4, 15), 62)

    wb.save(filepath)
    print(f"Generated {filepath} with {len(SAMPLE_CONTROLS)} ISO 27001:2022 controls.")


if __name__ == "__main__":
    generate_sample_file()
