from django.contrib import admin

from .models import (
    DiagnosticCampaign,
    DiagnosticInteraction,
    DiagnosticStatusHistory,
    DiagnosticSubmission,
)


@admin.register(DiagnosticCampaign)
class DiagnosticCampaignAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "sector",
        "source",
        "selection_limit",
        "is_active",
        "created_at",
    )
    list_filter = ("sector", "is_active")
    search_fields = ("name", "slug", "sector")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(DiagnosticSubmission)
class DiagnosticSubmissionAdmin(admin.ModelAdmin):
    list_display = (
        "public_id",
        "organization_name",
        "contact_name",
        "campaign",
        "status",
        "score",
        "selected_at",
        "submitted_at",
    )
    list_filter = ("campaign", "status", "submitted_at")
    search_fields = ("organization_name", "contact_name", "contact_phone")
    readonly_fields = (
        "public_id",
        "campaign",
        "organization_name",
        "contact_name",
        "contact_phone",
        "contact_email",
        "answers",
        "submitted_at",
        "source",
        "score",
        "score_details",
        "selected_at",
    )
    list_per_page = 50

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(DiagnosticStatusHistory)
class DiagnosticStatusHistoryAdmin(admin.ModelAdmin):
    list_display = (
        "submission",
        "previous_status",
        "new_status",
        "changed_by",
        "changed_at",
    )
    list_filter = ("new_status", "changed_at")
    readonly_fields = (
        "submission",
        "previous_status",
        "new_status",
        "changed_by",
        "changed_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(DiagnosticInteraction)
class DiagnosticInteractionAdmin(admin.ModelAdmin):
    list_display = (
        "submission",
        "interaction_type",
        "created_by",
        "created_at",
        "scheduled_at",
    )
    list_filter = ("interaction_type", "created_at")
    search_fields = ("submission__organization_name", "body")
    readonly_fields = (
        "submission",
        "interaction_type",
        "body",
        "scheduled_at",
        "created_by",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
