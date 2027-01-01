from django.db import models

from core.models import TimeStampedModel


class Conversation(TimeStampedModel):
    """A chat thread owned by one farmer."""

    class Language(models.TextChoices):
        EN = "en", "English"
        HI = "hi", "Hindi"
        GU = "gu", "Gujarati"
        MR = "mr", "Marathi"

    farmer = models.ForeignKey(
        "auth.User", on_delete=models.CASCADE, related_name="conversations"
    )
    title = models.CharField(max_length=140, blank=True)
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.EN)

    class Meta:
        ordering = ["-updated_at", "-created_at"]
        indexes = [models.Index(fields=["farmer", "updated_at"])]

    def __str__(self):
        return self.title or f"Chat with {self.farmer.username}"

    @property
    def message_count(self):
        return self.messages.count()


class Message(TimeStampedModel):
    """One turn in a conversation, labelled with how it was answered.

    `mode` is the honest provenance marker: "ai" = external model reply,
    "fallback" = curated offline knowledge base (prefixed text).
    """

    class Role(models.TextChoices):
        USER = "user", "Farmer"
        ASSISTANT = "assistant", "Assistant"

    class Mode(models.TextChoices):
        AI = "ai", "AI generated"
        FALLBACK = "fallback", "Offline knowledge base"
        HUMAN = "human", "Written by the farmer"

    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    role = models.CharField(max_length=10, choices=Role.choices)
    content = models.TextField()
    mode = models.CharField(max_length=12, choices=Mode.choices, default=Mode.FALLBACK)
    #: Knowledge-base entry id when mode="fallback" (empty for AI replies).
    knowledge_entry = models.CharField(max_length=60, blank=True)
    #: Model name when mode="ai" (empty for fallback replies).
    provider_model = models.CharField(max_length=80, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["conversation", "created_at"]),
            models.Index(fields=["role"]),
        ]

    def __str__(self):
        return f"{self.role}: {self.content[:60]}"
