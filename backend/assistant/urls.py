from django.urls import path

from assistant.views import (
    ChatView,
    ConversationDeleteView,
    ConversationListView,
    ConversationMessageListView,
)

urlpatterns = [
    path("assistant/chat/", ChatView.as_view(), name="assistant-chat"),
    path("assistant/conversations/", ConversationListView.as_view(), name="assistant-conversations"),
    path("assistant/conversations/<int:pk>/messages/",
         ConversationMessageListView.as_view(), name="assistant-conversation-messages"),
    path("assistant/conversations/<int:pk>/",
         ConversationDeleteView.as_view(), name="assistant-conversation-detail"),
]
