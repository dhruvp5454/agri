from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ai_engine.assistant import provider
from assistant import services
from assistant.models import Conversation, Message
from assistant.serializers import (
    ChatRequestSerializer,
    ConversationSerializer,
    MessageSerializer,
)
from core.exceptions import api_error_response
from core.permissions import IsFarmer

RETRY_HINT = (
    "The AI service did not answer. Please retry in a moment, or rephrase the question - "
    "if your account has no AI key configured, AgriSathi answers from the offline knowledge base."
)


class ChatView(APIView):
    """POST /api/v1/assistant/chat/ - one assistant turn, persisted in a conversation.

    Throttled at the `chat` scope (20/min per user). With no AI key configured the
    reply comes from the curated offline knowledge base and is labelled
    `mode: "fallback"`; with a key configured a provider failure returns HTTP 502
    plus retry guidance instead of crashing or faking an answer.
    """

    permission_classes = [IsAuthenticated, IsFarmer]
    throttle_scope = "chat"

    def post(self, request):
        serializer = ChatRequestSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        conversation = None
        conversation_id = serializer.validated_data.get("conversation_id")
        if conversation_id:
            conversation = get_object_or_404(
                Conversation, pk=conversation_id, farmer=request.user
            )

        try:
            outcome = services.respond(
                user=request.user,
                message_text=serializer.validated_data["message"],
                conversation=conversation,
                include_farm_context=serializer.validated_data.get("farm_context", False),
                language=serializer.validated_data.get("language"),
            )
        except services.AssistantUpstreamError as exc:
            return api_error_response(
                "ai_provider_unavailable",
                f"{exc.message} {RETRY_HINT}",
                {"retry_recommended": bool(exc.retryable), "upstream_status": exc.status_code},
                status_code=status.HTTP_502_BAD_GATEWAY,
            )

        return Response(
            {
                "success": True,
                "reply": outcome["reply"],
                "mode": outcome["mode"],
                "conversation_id": outcome["conversation"].id,
                "message_id": outcome["answer"].id,
                "user_message_id": outcome["question"].id,
                "knowledge_entry": outcome["knowledge_entry"],
                "model": outcome["model"],
                "ai_configured": provider.is_configured(),
                "created_at": outcome["answer"].created_at,
            },
            status=status.HTTP_200_OK,
        )


class ConversationListView(ListAPIView):
    """GET /api/v1/assistant/conversations/ - the farmer's own chat threads."""

    permission_classes = [IsAuthenticated, IsFarmer]
    serializer_class = ConversationSerializer

    def get_queryset(self):
        queryset = Conversation.objects.filter(farmer=self.request.user).prefetch_related("messages")
        params = self.request.query_params
        language = params.get("language")
        if language:
            queryset = queryset.filter(language=language)
        search = params.get("search")
        if search:
            needle = search.strip()
            queryset = queryset.filter(title__icontains=needle)
        return queryset


class ConversationMessageListView(ListAPIView):
    """GET /api/v1/assistant/conversations/{id}/messages/ - chronological turns."""

    permission_classes = [IsAuthenticated, IsFarmer]
    serializer_class = MessageSerializer

    def get_queryset(self):
        conversation = get_object_or_404(
            Conversation, pk=self.kwargs["pk"], farmer=self.request.user
        )
        return conversation.messages.order_by("created_at", "id")


class ConversationDeleteView(APIView):
    """DELETE /api/v1/assistant/conversations/{id}/ - removes the thread and its messages."""

    permission_classes = [IsAuthenticated, IsFarmer]

    def delete(self, request, pk):
        conversation = get_object_or_404(Conversation, pk=pk, farmer=request.user)
        conversation.delete()
        return Response({"success": True, "deleted": pk}, status=status.HTTP_204_NO_CONTENT)
