from django.contrib import admin

from assistant.models import Conversation, Message


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    fields = ["role", "mode", "content", "knowledge_entry", "provider_model", "created_at"]
    readonly_fields = ["created_at"]


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ["id", "title", "farmer", "language", "created_at", "updated_at"]
    list_filter = ["language"]
    search_fields = ["title", "farmer__username"]
    inlines = [MessageInline]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ["id", "conversation", "role", "mode", "knowledge_entry",
                    "provider_model", "created_at"]
    list_filter = ["role", "mode"]
    search_fields = ["content", "conversation__title"]
