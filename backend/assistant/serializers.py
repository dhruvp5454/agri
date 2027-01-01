from rest_framework import serializers

from assistant.models import Conversation, Message


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ["id", "conversation", "role", "content", "mode",
                  "knowledge_entry", "provider_model", "created_at"]
        read_only_fields = fields


class ConversationSerializer(serializers.ModelSerializer):
    message_count = serializers.IntegerField(read_only=True)
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = ["id", "title", "language", "message_count", "last_message",
                  "created_at", "updated_at"]
        read_only_fields = fields

    def get_last_message(self, obj):
        last = obj.messages.order_by("-created_at", "-id").first()
        return MessageSerializer(last).data if last else None


class ChatRequestSerializer(serializers.Serializer):
    """POST /api/v1/assistant/chat/ body."""

    message = serializers.CharField(max_length=4000, trim_whitespace=True)
    conversation_id = serializers.IntegerField(required=False, allow_null=True)
    farm_context = serializers.BooleanField(required=False, default=False)
    language = serializers.ChoiceField(choices=Conversation.Language.choices, required=False)

    def validate_message(self, value):
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError("Please ask a question or describe the problem.")
        return value

    def validate_conversation_id(self, value):
        if value is None:
            return None
        conversation = Conversation.objects.filter(
            pk=value, farmer=self.context["request"].user).first()
        if conversation is None:
            raise serializers.ValidationError(
                "Conversation not found. Leave conversation_id empty to start a new chat.")
        return value
