from rest_framework import serializers

from learning.models import Article, Bookmark

READING_NOTE = (
    "General extension guidance. Adapt rates, varieties and timings to your soil, "
    "crop and the advice of your local Krishi Vigyan Kendra."
)


class ArticleSerializer(serializers.ModelSerializer):
    author = serializers.StringRelatedField(read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    difficulty_display = serializers.CharField(source="get_difficulty_display", read_only=True)
    is_bookmarked = serializers.SerializerMethodField()
    reading_note = serializers.SerializerMethodField()

    class Meta:
        model = Article
        fields = [
            "id", "title", "slug", "category", "category_display", "body_markdown", "crop",
            "language", "difficulty", "difficulty_display", "source_reference", "published",
            "author", "views", "is_bookmarked", "reading_note", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "slug", "author", "views", "created_at", "updated_at"]

    def get_is_bookmarked(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not (user and user.is_authenticated):
            return False
        return Bookmark.objects.filter(user=user, article=obj).exists()

    def get_reading_note(self, obj):
        return READING_NOTE

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Title is required.")
        return value

    def validate_body_markdown(self, value):
        value = (value or "").strip()
        if len(value) < 40:
            raise serializers.ValidationError(
                "Article body is too short - publish useful, checkable guidance."
            )
        return value

    def validate_source_reference(self, value):
        return (value or "").strip()


class BookmarkSerializer(serializers.ModelSerializer):
    article = ArticleSerializer(read_only=True)
    article_id = serializers.PrimaryKeyRelatedField(
        queryset=Article.objects.filter(published=True), source="article", write_only=True
    )

    class Meta:
        model = Bookmark
        fields = ["id", "article", "article_id", "created_at"]
        read_only_fields = ["id", "created_at"]
