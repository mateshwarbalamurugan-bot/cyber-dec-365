from datetime import date, timedelta
from django.core.management.base import BaseCommand
from django.core.management import call_command
from django.contrib.auth.models import User, Group
from accounts.models import Organization, UserProfile
from standards.models import Standard, Control
from audits.models import Audit, AuditResponse, CorrectiveAction, ActivityLog
from audits.services.database_bot import export_audits_workbook


class Command(BaseCommand):
    help = "Seed Cyber Dec 365 demo users, organizations, audits, corrective actions, and Excel database"

    def handle(self, *args, **options):
        self.stdout.write("Seeding Cyber Dec 365 demo data...")
        call_command('import_checklist')

        standard = Standard.objects.get(name="ISO/IEC 27001", version="2022")
        controls = list(Control.objects.filter(domain__standard=standard).order_by('domain__order', 'order'))

        # 1. Django Role Groups
        group_admin, _ = Group.objects.get_or_create(name='Admin')
        group_auditor, _ = Group.objects.get_or_create(name='Auditor')
        group_client, _ = Group.objects.get_or_create(name='Client')

        # 2. Client Organizations (avoiding generic placeholder names)
        vanguard_org, _ = Organization.objects.get_or_create(
            name="Vanguard Cloud Systems",
            defaults={'industry': 'Enterprise SaaS', 'contact_email': 'security@vanguardcloud.io'},
        )
        zenith_org, _ = Organization.objects.get_or_create(
            name="Zenith Finance",
            defaults={'industry': 'FinTech & Payments', 'contact_email': 'grc@zenithfinance.com'},
        )

        # 3. Demo Users
        admin_user, _ = User.objects.get_or_create(
            username="admin",
            defaults={'email': 'admin@cyberdec365.local', 'first_name': 'System', 'last_name': 'Admin'},
        )
        admin_user.set_password("admin123")
        admin_user.is_staff = True
        admin_user.is_superuser = True
        admin_user.save()
        admin_user.groups.add(group_admin)
        admin_user.profile.role = UserProfile.ROLE_ADMIN
        admin_user.profile.organization = None
        admin_user.profile.save()

        auditor_user, _ = User.objects.get_or_create(
            username="auditor",
            defaults={'email': 'lead.auditor@cyberdec365.local', 'first_name': 'Elena', 'last_name': 'Vance'},
        )
        auditor_user.set_password("auditor123")
        auditor_user.is_staff = True
        auditor_user.save()
        auditor_user.groups.add(group_auditor)
        auditor_user.profile.role = UserProfile.ROLE_AUDITOR
        auditor_user.profile.organization = None
        auditor_user.profile.save()

        client_user, _ = User.objects.get_or_create(
            username="client",
            defaults={'email': 'ciso@vanguardcloud.io', 'first_name': 'Marcus', 'last_name': 'Chen'},
        )
        client_user.set_password("client123")
        client_user.is_staff = False
        client_user.save()
        client_user.groups.add(group_client)
        client_user.profile.role = UserProfile.ROLE_CLIENT
        client_user.profile.organization = vanguard_org
        client_user.profile.save()

        # 4. Audit 1: Completed Audit for Vanguard Cloud Systems (mixed statuses + 2 CAPAs)
        vanguard_audit, _ = Audit.objects.update_or_create(
            organization=vanguard_org,
            standard=standard,
            defaults={
                'auditor': auditor_user,
                'scope': "Multi-tenant SaaS Control Plane, Customer Data Pipeline, and Cloud Operations",
                'start_date': date.today() - timedelta(days=28),
                'status': Audit.STATUS_COMPLETED,
            },
        )

        vanguard_na = {'A.7.1', 'A.7.2', 'A.7.4', 'A.7.10'}
        vanguard_minor = {'A.6.3', 'A.7.3'}
        vanguard_ofi = {'5.2', '7.4', 'A.5.23', 'A.8.28'}

        for ctrl in controls:
            cid = ctrl.control_id
            if cid in vanguard_minor:
                status = AuditResponse.STATUS_MINOR_NC
                comment = "Security awareness refresher completion rate is 76% against the 95% annual target."
                app = True
                just = ""
            elif cid in vanguard_ofi:
                status = AuditResponse.STATUS_OFI
                comment = "Automate dependency and SAST gate reporting inside weekly engineering release digests."
                app = True
                just = ""
            elif cid in vanguard_na:
                status = AuditResponse.STATUS_NOT_APPLICABLE
                comment = "Physical data center perimeter and media handling delegated to cloud infrastructure provider."
                app = False
                just = "Fully cloud-hosted workload with zero on-premise server facilities."
            else:
                status = AuditResponse.STATUS_NO_FINDING
                comment = "Verified documented policy, owner assignment, and current operational evidence."
                app = True
                just = ""

            AuditResponse.objects.update_or_create(
                audit=vanguard_audit,
                control=ctrl,
                defaults={
                    'status': status,
                    'comment': comment,
                    'applicable': app,
                    'na_justification': just,
                    'updated_by': auditor_user,
                },
            )

        # 2 Corrective Actions for Vanguard Cloud Systems
        r_a63 = AuditResponse.objects.filter(audit=vanguard_audit, control__control_id='A.6.3').first()
        if r_a63:
            CorrectiveAction.objects.update_or_create(
                response=r_a63,
                title="Enforce Automated 14-Day LMS Training Escalation",
                defaults={
                    'description': "Configure HRIS webhook to remind overdue staff and pause non-essential SSO access past 30 days.",
                    'owner': "Marcus Chen (Security Lead)",
                    'due_date': date.today() + timedelta(days=12),
                    'state': CorrectiveAction.STATE_IN_PROGRESS,
                    'closure_note': "Okta workflow rule staged in sandbox; rollout scheduled Monday.",
                },
            )

        r_a73 = AuditResponse.objects.filter(audit=vanguard_audit, control__control_id='A.7.3').first()
        if r_a73:
            CorrectiveAction.objects.update_or_create(
                response=r_a73,
                title="Quarterly Clear-Desk & Screen-Lock Walk-Through Sign-off",
                defaults={
                    'description': "Institute quarterly floor inspections at headquarters and MDM 5-minute idle lock enforcement.",
                    'owner': "Facilities & IT Ops",
                    'due_date': date.today() + timedelta(days=18),
                    'state': CorrectiveAction.STATE_OPEN,
                    'closure_note': "",
                },
            )

        # 5. Audit 2: In-Progress Audit for Zenith Finance (includes 1 Major NC to demonstrate warning banner)
        zenith_audit, _ = Audit.objects.update_or_create(
            organization=zenith_org,
            standard=standard,
            defaults={
                'auditor': auditor_user,
                'scope': "Core Banking Ledger, Instant Payment Gateway API, and Treasury Workstations",
                'start_date': date.today() - timedelta(days=6),
                'status': Audit.STATUS_IN_PROGRESS,
            },
        )

        zenith_assessed = {
            '4.1', '4.2', '4.3', '4.4', '5.1', '5.2', '5.3', '6.1', '6.2', '7.3', '7.5',
            'A.5.1', 'A.5.2', 'A.5.3', 'A.5.8', 'A.5.15', 'A.5.23',
            'A.6.1', 'A.6.2', 'A.6.3',
            'A.7.1', 'A.7.2', 'A.7.4', 'A.7.10',
            'A.8.1', 'A.8.2', 'A.8.3', 'A.8.8', 'A.8.24',
        }
        for ctrl in controls:
            cid = ctrl.control_id
            if cid == 'A.8.2':
                status = AuditResponse.STATUS_MAJOR_NC
                comment = "Shared root bastion credentials found with no quarterly privileged access recertification."
                app = True
                just = ""
            elif cid in zenith_assessed:
                if cid in {'6.1', 'A.5.15', 'A.8.8'}:
                    status = AuditResponse.STATUS_MINOR_NC
                    comment = "Vulnerability SLA tracking missed 14-day critical patch window on two staging nodes."
                    app = True
                    just = ""
                elif cid in {'4.2', '5.3', 'A.5.23'}:
                    status = AuditResponse.STATUS_OFI
                    comment = "Consolidate vendor cloud risk questionnaires into a single annual review schedule."
                    app = True
                    just = ""
                elif cid in {'A.7.4', 'A.7.10'}:
                    status = AuditResponse.STATUS_NOT_APPLICABLE
                    comment = "Payment cluster operates in third-party tier-4 colocation facility."
                    app = False
                    just = "Managed colocation facility holds independent ISO 27001 physical certification."
                else:
                    status = AuditResponse.STATUS_NO_FINDING
                    comment = "Reviewed approved policy artifacts and live evidence sample."
                    app = True
                    just = ""
            else:
                status = AuditResponse.STATUS_NOT_YET_ASSESSED
                comment = ""
                app = True
                just = ""

            AuditResponse.objects.update_or_create(
                audit=zenith_audit,
                control=ctrl,
                defaults={
                    'status': status,
                    'comment': comment,
                    'applicable': app,
                    'na_justification': just,
                    'updated_by': auditor_user if status != AuditResponse.STATUS_NOT_YET_ASSESSED else None,
                },
            )

        r_a82 = AuditResponse.objects.filter(audit=zenith_audit, control__control_id='A.8.2').first()
        if r_a82:
            CorrectiveAction.objects.update_or_create(
                response=r_a82,
                title="Eliminate Shared Bastion Keys & Enforce Hardware MFA on PAM",
                defaults={
                    'description': "Decommission shared SSH keys, enforce ephemeral session certificates, and run quarterly IAM recertification.",
                    'owner': "Platform Engineering Lead",
                    'due_date': date.today() + timedelta(days=7),
                    'state': CorrectiveAction.STATE_OPEN,
                    'closure_note': "",
                },
            )

        # 6. Activity Log Entries (seed only if empty to stay idempotent)
        if ActivityLog.objects.count() == 0:
            ActivityLog.objects.create(
                user=auditor_user,
                action="Audit Completed",
                object_repr=f"{vanguard_org.name} ({standard.name}:{standard.version})",
                details="Finalized assessment with 2 Minor NCs and 4 OFIs; report archived read-only.",
            )
            ActivityLog.objects.create(
                user=client_user,
                action="Updated CAPA State: Open -> In Progress",
                object_repr="A.6.3 - Vanguard Cloud Systems",
                details="Okta workflow staged for overdue training escalation.",
            )
            ActivityLog.objects.create(
                user=auditor_user,
                action="Changed Status: Not Yet Assessed -> Major NC",
                object_repr="A.8.2 - Zenith Finance",
                details="Shared privileged bastion credentials identified during infrastructure walk-through.",
            )

        # 7. Sync Excel Audit Database workbook on disk
        export_audits_workbook(Audit.objects.all(), save_to_disk=True)

        self.stdout.write(self.style.SUCCESS(
            "Cyber Dec 365 demo seeded: admin/admin123, auditor/auditor123, client/client123 | "
            "2 organizations, 2 audits, and Excel database synced."
        ))
