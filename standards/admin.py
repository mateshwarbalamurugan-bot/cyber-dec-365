from django.contrib import admin
from .models import Standard, Domain, Control


class ControlInline(admin.TabularInline):
    model = Control
    extra = 0
    fields = ('control_id', 'title', 'order')


@admin.register(Standard)
class StandardAdmin(admin.ModelAdmin):
    list_display = ('name', 'version', 'created_at')


@admin.register(Domain)
class DomainAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'standard', 'order')
    list_filter = ('standard',)
    inlines = [ControlInline]


@admin.register(Control)
class ControlAdmin(admin.ModelAdmin):
    list_display = ('control_id', 'title', 'domain', 'order')
    list_filter = ('domain__standard', 'domain')
    search_fields = ('control_id', 'title', 'short_description')
