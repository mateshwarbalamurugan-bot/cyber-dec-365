from django.contrib import admin
from .models import Audit, AuditResponse, Evidence, CorrectiveAction, ActivityLog


class AuditResponseInline(admin.TabularInline):
    model = AuditResponse
    extra = 0
    fields = ('control', 'status', 'applicable', 'comment')
    readonly_fields = ('control',)
    can_delete = False


@admin.register(Audit)
class AuditAdmin(admin.ModelAdmin):
    list_display = ('organization', 'standard', 'auditor', 'status', 'start_date', 'created_at')
    list_filter = ('status', 'standard', 'organization')
    search_fields = ('organization__name', 'scope')
    inlines = [AuditResponseInline]


@admin.register(AuditResponse)
class AuditResponseAdmin(admin.ModelAdmin):
    list_display = ('audit', 'control', 'status', 'applicable', 'updated_at')
    list_filter = ('status', 'applicable', 'audit__organization', 'control__domain')
    search_fields = ('control__control_id', 'control__title', 'comment')


@admin.register(Evidence)
class EvidenceAdmin(admin.ModelAdmin):
    list_display = ('file_name', 'response', 'file_size', 'uploaded_by', 'uploaded_at')
    list_filter = ('uploaded_at',)


@admin.register(CorrectiveAction)
class CorrectiveActionAdmin(admin.ModelAdmin):
    list_display = ('title', 'response', 'owner', 'due_date', 'state')
    list_filter = ('state', 'due_date')
    search_fields = ('title', 'owner', 'description')


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'user', 'action', 'object_repr')
    list_filter = ('action', 'timestamp')
    readonly_fields = ('user', 'action', 'object_repr', 'details', 'timestamp')
