import os
from django.db import models
from django.contrib.auth.models import User
from accounts.models import Organization
from standards.models import Standard, Control


class Audit(models.Model):
    STATUS_DRAFT = 'Draft'
    STATUS_IN_PROGRESS = 'In Progress'
    STATUS_COMPLETED = 'Completed'

    STATUS_CHOICES = [
        (STATUS_DRAFT, 'Draft'),
        (STATUS_IN_PROGRESS, 'In Progress'),
        (STATUS_COMPLETED, 'Completed'),
    ]

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='audits')
    standard = models.ForeignKey(Standard, on_delete=models.PROTECT, related_name='audits')
    auditor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='audits_conducted')
    scope = models.CharField(
        max_length=500,
        default='Corporate Headquarters, Cloud Infrastructure, and Core SaaS Products'
    )
    start_date = models.DateField()
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default=STATUS_DRAFT, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-start_date', '-id']
        indexes = [
            models.Index(fields=['organization', 'status']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f"{self.organization.name} - {self.standard.name}:{self.standard.version} ({self.status})"

    @property
    def is_editable(self):
        return self.status != self.STATUS_COMPLETED


class AuditResponse(models.Model):
    STATUS_MAJOR_NC = 'Major NC'
    STATUS_MINOR_NC = 'Minor NC'
    STATUS_OFI = 'OFI'
    STATUS_NO_FINDING = 'No Finding'
    STATUS_NOT_APPLICABLE = 'Not Applicable'
    STATUS_NOT_YET_ASSESSED = 'Not Yet Assessed'

    STATUS_CHOICES = [
        (STATUS_NOT_YET_ASSESSED, 'Not Yet Assessed'),
        (STATUS_NO_FINDING, 'No Finding'),
        (STATUS_OFI, 'OFI'),
        (STATUS_MINOR_NC, 'Minor NC'),
        (STATUS_MAJOR_NC, 'Major NC'),
        (STATUS_NOT_APPLICABLE, 'Not Applicable'),
    ]

    audit = models.ForeignKey(Audit, on_delete=models.CASCADE, related_name='responses')
    control = models.ForeignKey(Control, on_delete=models.CASCADE, related_name='responses')
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default=STATUS_NOT_YET_ASSESSED, db_index=True)
    comment = models.TextField(blank=True)
    applicable = models.BooleanField(default=True)
    na_justification = models.TextField(blank=True)
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('audit', 'control')
        ordering = ['control__domain__order', 'control__order', 'control__control_id']
        indexes = [
            models.Index(fields=['audit', 'status']),
        ]

    def __str__(self):
        return f"{self.audit.organization.name} | {self.control.control_id} | {self.status}"


def evidence_upload_path(instance, filename):
    return f"evidence/audit_{instance.response.audit_id}/control_{instance.response.control_id}/{filename}"


class Evidence(models.Model):
    response = models.ForeignKey(AuditResponse, on_delete=models.CASCADE, related_name='evidence_files')
    file = models.FileField(upload_to=evidence_upload_path)
    file_name = models.CharField(max_length=255, blank=True)
    file_size = models.PositiveIntegerField(default=0)
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-uploaded_at']

    def save(self, *args, **kwargs):
        if not self.file_name and self.file:
            self.file_name = os.path.basename(self.file.name)
        if self.file and hasattr(self.file, 'size') and not self.file_size:
            self.file_size = self.file.size
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.file_name} ({self.response.control.control_id})"


class CorrectiveAction(models.Model):
    STATE_OPEN = 'Open'
    STATE_IN_PROGRESS = 'In Progress'
    STATE_CLOSED = 'Closed'

    STATE_CHOICES = [
        (STATE_OPEN, 'Open'),
        (STATE_IN_PROGRESS, 'In Progress'),
        (STATE_CLOSED, 'Closed'),
    ]

    response = models.ForeignKey(AuditResponse, on_delete=models.CASCADE, related_name='corrective_actions')
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    owner = models.CharField(max_length=150)
    due_date = models.DateField()
    state = models.CharField(max_length=20, choices=STATE_CHOICES, default=STATE_OPEN, db_index=True)
    closure_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['due_date', 'state']
        indexes = [
            models.Index(fields=['state', 'due_date']),
        ]

    def __str__(self):
        return f"{self.response.control.control_id} - {self.title} [{self.state}]"


class ActivityLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='activity_logs')
    action = models.CharField(max_length=120)
    object_repr = models.CharField(max_length=255)
    details = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        u = self.user.username if self.user else 'System'
        return f"{self.timestamp:%Y-%m-%d %H:%M} | {u} | {self.action}"
