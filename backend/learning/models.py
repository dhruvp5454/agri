from django.db import models
from django.utils.text import slugify

from core.models import TimeStampedModel


def build_unique_slug(model, title, instance_pk=None):
    """Slugify a title and de-duplicate it against existing rows."""
    base = slugify(title)[:200] or "article"
    slug = base
    counter = 2
    while model.objects.filter(slug=slug).exclude(pk=instance_pk).exists():
        slug = f"{base}-{counter}"
        counter += 1
    return slug


class Article(TimeStampedModel):
    """Extension-style agronomy article stored as markdown for the reader."""

    class Category(models.TextChoices):
        CROP_MANAGEMENT = "crop_management", "Crop management"
        SOIL = "soil", "Soil"
        IRRIGATION = "irrigation", "Irrigation"
        PEST_MANAGEMENT = "pest_management", "Pest management"
        SUSTAINABLE_FARMING = "sustainable_farming", "Sustainable farming"
        POST_HARVEST = "post_harvest", "Post harvest"
        ECONOMICS = "economics", "Economics"

    class Language(models.TextChoices):
        EN = "en", "English"
        HI = "hi", "Hindi"
        GU = "gu", "Gujarati"
        MR = "mr", "Marathi"

    class Difficulty(models.TextChoices):
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    category = models.CharField(
        max_length=30, choices=Category.choices, default=Category.CROP_MANAGEMENT
    )
    body_markdown = models.TextField()
    crop = models.CharField(max_length=100, blank=True)
    language = models.CharField(max_length=4, choices=Language.choices, default=Language.EN)
    difficulty = models.CharField(
        max_length=12, choices=Difficulty.choices, default=Difficulty.BEGINNER
    )
    source_reference = models.URLField(
        max_length=500, blank=True,
        help_text="Official extension source (ICAR, KVK, university or department portal).",
    )
    published = models.BooleanField(default=True, db_index=True)
    author = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="articles"
    )
    views = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["category", "language"]),
            models.Index(fields=["published", "slug"]),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = build_unique_slug(Article, self.title, self.pk)
        elif self.pk:
            previous_title = (
                Article.objects.filter(pk=self.pk).values_list("title", flat=True).first()
            )
            if previous_title is not None and previous_title != self.title:
                # A retitled article gets a fresh, still-unique slug.
                self.slug = build_unique_slug(Article, self.title, self.pk)
        elif Article.objects.filter(slug=self.slug).exists():
            self.slug = build_unique_slug(Article, self.title, self.pk)
        super().save(*args, **kwargs)

    @property
    def owner(self):
        """Alias so core.permissions.IsOwner understands the author field."""
        return self.author


class Bookmark(TimeStampedModel):
    """A farmer's saved article."""

    user = models.ForeignKey(
        "auth.User", on_delete=models.CASCADE, related_name="article_bookmarks"
    )
    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="bookmarks")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "article"],
                name="unique_user_article_bookmark",
                violation_error_message="This article is already bookmarked.",
            )
        ]

    def __str__(self):
        return f"{self.user.username} -> {self.article.title}"
