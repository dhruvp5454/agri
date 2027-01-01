from django.contrib import admin

from support.models import Ticket, TicketMessage


class TicketMessageInline(admin.TabularInline):
    """The thread, internal notes included - an administrator audits both sides of it."""

    model = TicketMessage
    extra = 0
    fields = ("author", "body", "is_internal", "created_at")
    readonly_fields = ("author", "body", "is_internal", "created_at")


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("code", "title", "requester", "assignee", "category", "priority",
                    "status", "first_response_at", "resolved_at", "closed_at", "created_at")
    list_filter = ("status", "priority", "category", "channel")
    search_fields = ("code", "title", "description", "reference", "resolution",
                     "requester__username", "assignee__username")
    # `code` is minted by the model, so nobody types one here either.
    readonly_fields = ("code", "first_response_at", "resolved_at", "closed_at",
                       "created_at", "updated_at")
    inlines = [TicketMessageInline]


@admin.register(TicketMessage)
class TicketMessageAdmin(admin.ModelAdmin):
    list_display = ("id", "ticket", "author", "is_internal", "created_at")
    list_filter = ("is_internal",)
    search_fields = ("body", "author__username", "ticket__code", "ticket__title")
    readonly_fields = ("created_at", "updated_at")
