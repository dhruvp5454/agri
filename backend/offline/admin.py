"""Offline ledger admin.

`payload` is deliberately excluded from every `list_display`, `search_fields` and `ordering`
here: an offline queue can carry free-text farm notes, and the dashboard list must not echo
them. It stays read-only in the object view so an auditor can still see the recorded outcome
without it becoming a searchable or list-surfaceable field.
"""
from django.contrib import admin

from offline.models import SyncBatch, SyncMutation


class SyncMutationInline(admin.TabularInline):
    model = SyncMutation
    extra = 0
    # `payload` is not in `fields` at all, so a batch change page never shows stored notes.
    fields = ("client_mutation_id", "method", "path", "resource", "result_status",
              "result_ref", "error", "applied_at")
    readonly_fields = ("client_mutation_id", "method", "path", "resource", "result_status",
                       "result_ref", "error", "applied_at")


@admin.register(SyncBatch)
class SyncBatchAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "client_batch_id", "device_label", "status",
                    "mutation_count", "applied_count", "failed_count", "requested_at",
                    "completed_at")
    list_filter = ("status", "device_label")
    search_fields = ("client_batch_id", "device_label", "user__username")
    # Payload never appears in a list; counts and status are derived, so read-only here.
    readonly_fields = ("mutation_count", "applied_count", "failed_count", "status",
                       "completed_at", "created_at", "updated_at")
    inlines = [SyncMutationInline]


@admin.register(SyncMutation)
class SyncMutationAdmin(admin.ModelAdmin):
    list_display = ("id", "batch", "user", "client_mutation_id", "resource", "method",
                    "path", "result_status", "result_ref", "applied_at", "created_at")
    list_filter = ("resource", "method", "result_status")
    # `payload` is excluded from search so a stored farm note cannot be surfaced in results.
    search_fields = ("client_mutation_id", "path", "resource", "error", "result_ref",
                     "user__username")
    readonly_fields = ("applied_at", "created_at", "updated_at")
