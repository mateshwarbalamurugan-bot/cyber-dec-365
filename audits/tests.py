from datetime import date
from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from accounts.models import Organization, UserProfile
from standards.models import Standard, Domain, Control
from audits.models import Audit, AuditResponse, Evidence, ActivityLog
from audits.services.scoring import calculate_compliance_score, get_domain_breakdown
from audits.services.database_bot import query_database_bot, export_audits_workbook


class ComplianceScoringTestCase(TestCase):
    def setUp(self):
        self.standard = Standard.objects.create(name="ISO/IEC 27001", version="2022")
        self.domain1 = Domain.objects.create(standard=self.standard, code="Clauses 4-10", name="Management System", order=1)
        self.domain2 = Domain.objects.create(standard=self.standard, code="A.5", name="Organizational Controls", order=2)

        self.c1 = Control.objects.create(domain=self.domain1, control_id="4.1", title="Context", order=1)
        self.c2 = Control.objects.create(domain=self.domain1, control_id="4.2", title="Interested parties", order=2)
        self.c3 = Control.objects.create(domain=self.domain2, control_id="A.5.1", title="Policies", order=1)
        self.c4 = Control.objects.create(domain=self.domain2, control_id="A.5.2", title="Roles", order=2)
        self.c5 = Control.objects.create(domain=self.domain2, control_id="A.5.3", title="Segregation", order=3)

        self.org = Organization.objects.create(name="Vanguard Test Systems")
        self.audit = Audit.objects.create(
            organization=self.org,
            standard=self.standard,
            scope="Testing ISMS",
            start_date=date.today(),
            status=Audit.STATUS_IN_PROGRESS,
        )

        self.r1 = AuditResponse.objects.create(audit=self.audit, control=self.c1, status=AuditResponse.STATUS_NO_FINDING, applicable=True)
        self.r2 = AuditResponse.objects.create(audit=self.audit, control=self.c2, status=AuditResponse.STATUS_OFI, applicable=True)
        self.r3 = AuditResponse.objects.create(audit=self.audit, control=self.c3, status=AuditResponse.STATUS_MINOR_NC, applicable=True)
        self.r4 = AuditResponse.objects.create(audit=self.audit, control=self.c4, status=AuditResponse.STATUS_MAJOR_NC, applicable=True)
        self.r5 = AuditResponse.objects.create(audit=self.audit, control=self.c5, status=AuditResponse.STATUS_NOT_APPLICABLE, applicable=False, na_justification="Outsourced")

    def test_scoring_excludes_not_applicable(self):
        stats = calculate_compliance_score(self.audit)
        self.assertEqual(stats['total_controls'], 5)
        self.assertEqual(stats['applicable_count'], 4)
        self.assertEqual(stats['counts']['not_applicable'], 1)
        self.assertEqual(stats['compliance_pct'], 50.0)
        self.assertTrue(stats['has_major_nc'])
        self.assertFalse(stats['is_certification_ready'])

    def test_perfect_compliance_score(self):
        self.r3.status = AuditResponse.STATUS_NO_FINDING
        self.r3.save()
        self.r4.status = AuditResponse.STATUS_NO_FINDING
        self.r4.save()
        stats = calculate_compliance_score(self.audit)
        self.assertEqual(stats['compliance_pct'], 100.0)
        self.assertFalse(stats['has_major_nc'])
        self.assertTrue(stats['is_certification_ready'])

    def test_domain_breakdown(self):
        breakdown = get_domain_breakdown(self.audit)
        self.assertEqual(len(breakdown), 2)
        d1 = next(d['stats'] for d in breakdown if d['code'] == 'Clauses 4-10')
        d2 = next(d['stats'] for d in breakdown if d['code'] == 'A.5')
        self.assertEqual(d1['compliance_pct'], 100.0)
        self.assertEqual(d2['compliance_pct'], 0.0)


class RolePermissionsAndDatabaseBotTestCase(TestCase):
    def setUp(self):
        self.standard = Standard.objects.create(name="ISO/IEC 27001", version="2022")
        self.domain = Domain.objects.create(standard=self.standard, code="A.8", name="Technological Controls", order=5)
        self.control = Control.objects.create(
            domain=self.domain,
            control_id="A.8.2",
            title="Privileged access rights",
            short_description="Restrict administrative privileges.",
            required_evidence="PAM logs, MFA policy",
        )

        self.org1 = Organization.objects.create(name="Org One")
        self.org2 = Organization.objects.create(name="Org Two")

        self.audit1 = Audit.objects.create(organization=self.org1, standard=self.standard, scope="Scope 1", start_date=date.today(), status=Audit.STATUS_IN_PROGRESS)
        self.response1 = AuditResponse.objects.create(audit=self.audit1, control=self.control, status=AuditResponse.STATUS_NOT_YET_ASSESSED)

        self.audit2 = Audit.objects.create(organization=self.org2, standard=self.standard, scope="Scope 2", start_date=date.today(), status=Audit.STATUS_IN_PROGRESS)
        self.response2 = AuditResponse.objects.create(audit=self.audit2, control=self.control, status=AuditResponse.STATUS_MAJOR_NC)

        self.auditor = User.objects.create_user('auditor_u', password='password123')
        self.auditor.profile.role = UserProfile.ROLE_AUDITOR
        self.auditor.profile.save()

        self.client1 = User.objects.create_user('client_u', password='password123')
        self.client1.profile.role = UserProfile.ROLE_CLIENT
        self.client1.profile.organization = self.org1
        self.client1.profile.save()

    def test_client_isolated_to_own_org(self):
        c = Client()
        c.login(username='client_u', password='password123')
        self.assertEqual(c.get(f'/audits/{self.audit1.id}/').status_code, 200)
        self.assertEqual(c.get(f'/audits/{self.audit2.id}/').status_code, 404)

    def test_client_cannot_change_status(self):
        c = Client()
        c.login(username='client_u', password='password123')
        res = c.post(f'/audits/{self.audit1.id}/responses/{self.response1.id}/update/', {'status': 'No Finding'})
        self.assertEqual(res.status_code, 403)

    def test_auditor_change_logs_activity(self):
        c = Client()
        c.login(username='auditor_u', password='password123')
        res = c.post(f'/audits/{self.audit1.id}/responses/{self.response1.id}/update/', {'status': 'No Finding', 'comment': 'Verified'})
        self.assertEqual(res.status_code, 200)
        self.response1.refresh_from_db()
        self.assertEqual(self.response1.status, AuditResponse.STATUS_NO_FINDING)
        self.assertTrue(ActivityLog.objects.filter(action__icontains='Changed Status').exists())

    def test_completed_audit_is_read_only(self):
        self.audit1.status = Audit.STATUS_COMPLETED
        self.audit1.save()
        c = Client()
        c.login(username='auditor_u', password='password123')
        res = c.post(f'/audits/{self.audit1.id}/responses/{self.response1.id}/update/', {'status': 'Major NC'})
        self.assertEqual(res.status_code, 403)

    def test_upload_validation(self):
        c = Client()
        c.login(username='client_u', password='password123')
        bad = SimpleUploadedFile("bad.exe", b"1234", content_type="application/octet-stream")
        c.post(f'/audits/{self.audit1.id}/responses/{self.response1.id}/evidence/', {'evidence_file': bad})
        self.assertEqual(Evidence.objects.count(), 0)

        good = SimpleUploadedFile("policy.pdf", b"%PDF-1.4", content_type="application/pdf")
        c.post(f'/audits/{self.audit1.id}/responses/{self.response1.id}/evidence/', {'evidence_file': good})
        self.assertEqual(Evidence.objects.count(), 1)

    def test_database_bot_and_excel_export(self):
        # Bot scoped to org1 should only find audit1's response
        res = query_database_bot("A.8.2", Audit.objects.filter(organization=self.org1))
        self.assertEqual(res['intent'], 'control')
        self.assertIn('A.8.2', res['outlook_title'])
        self.assertEqual(len(res['matches']), 1)
        self.assertEqual(res['matches'][0].audit_id, self.audit1.id)

        xlsx_bytes = export_audits_workbook(Audit.objects.all(), save_to_disk=False)
        self.assertGreater(len(xlsx_bytes), 2000)
