from django.db import models

from core.models import TimeStampedModel

REMOVED_CONTENT_PLACEHOLDER = (
    "This post was hidden by a moderator. The text is no longer shown."
)


class Post(TimeStampedModel):
    """A farmer community thread: question, showcase, price talk or pest alert."""

    class Category(models.TextChoices):
        QUESTION = "question", "Question"
        SHOWCASE = "showcase", "Showcase"
        PRICE_DISCUSSION = "price_discussion", "Price discussion"
        PEST_ALERT = "pest_alert", "Pest alert"
        GENERAL = "general", "General"

    author = models.ForeignKey(
        "auth.User", on_delete=models.CASCADE, related_name="posts"
    )
    title = models.CharField(max_length=200)
    content = models.TextField()
    category = models.CharField(
        max_length=20, choices=Category.choices, default=Category.GENERAL
    )
    crop = models.CharField(max_length=100, blank=True)
    is_pinned = models.BooleanField(default=False, db_index=True)
    is_removed = models.BooleanField(
        default=False, db_index=True, help_text="Moderation flag; hides the body text."
    )
    views = models.PositiveIntegerField(default=0)
    likes_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-is_pinned", "-created_at"]
        indexes = [models.Index(fields=["category", "crop"]), models.Index(fields=["author"])]

    def __str__(self):
        return self.title

    @property
    def owner(self):
        """Alias so core.permissions.IsOwner understands the author field."""
        return self.author


class Like(TimeStampedModel):
    user = models.ForeignKey("auth.User", on_delete=models.CASCADE, related_name="post_likes")
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="likes")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "post"],
                name="unique_user_post_like",
                violation_error_message="You have already liked this post.",
            )
        ]

    def __str__(self):
        return f"{self.user.username} likes {self.post.title}"


class Reply(TimeStampedModel):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="replies")
    author = models.ForeignKey(
        "auth.User", on_delete=models.CASCADE, related_name="replies"
    )
    content = models.TextField()
    is_accepted_answer = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Reply by {self.author.username} on {self.post.title}"

    @property
    def owner(self):
        return self.author


class PostReport(TimeStampedModel):
    """A farmer's flag on a post; staff review the queue in the admin."""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(
        "auth.User", on_delete=models.CASCADE, related_name="post_reports"
    )
    reason = models.TextField()

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "post reports"

    def __str__(self):
        return f"Report on {self.post.title} by {self.reporter.username}"
