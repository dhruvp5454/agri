from rest_framework import serializers

from community.models import REMOVED_CONTENT_PLACEHOLDER, Post, PostReport, Reply
from community.services import can_moderate, can_see_removed_body


class ReplySerializer(serializers.ModelSerializer):
    author = serializers.StringRelatedField(read_only=True)
    post = serializers.IntegerField(source="post_id", read_only=True)

    class Meta:
        model = Reply
        fields = [
            "id", "post", "author", "content", "is_accepted_answer",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "author", "is_accepted_answer", "created_at", "updated_at"]

    def validate_content(self, value):
        value = (value or "").strip()
        if len(value) < 3:
            raise serializers.ValidationError("Write a real reply before submitting.")
        return value


class PostReportSerializer(serializers.ModelSerializer):
    reporter = serializers.StringRelatedField(read_only=True)
    post = serializers.IntegerField(source="post_id", read_only=True)

    class Meta:
        model = PostReport
        fields = ["id", "post", "reporter", "reason", "created_at"]
        read_only_fields = ["id", "reporter", "created_at"]

    def validate_reason(self, value):
        value = (value or "").strip()
        if len(value) < 5:
            raise serializers.ValidationError("Tell moderators what is wrong with the post.")
        return value


class PostSerializer(serializers.ModelSerializer):
    author = serializers.StringRelatedField(read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    reply_count = serializers.SerializerMethodField()
    is_liked_by_me = serializers.SerializerMethodField()
    can_view_body = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = [
            "id", "author", "title", "content", "category", "category_display", "crop",
            "is_pinned", "is_removed", "can_view_body", "views", "likes_count",
            "is_liked_by_me", "reply_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "author", "views", "likes_count", "created_at", "updated_at"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if not can_moderate(getattr(request, "user", None)):
            # Pinning and removal are staff actions only.
            self.fields["is_pinned"].read_only = True
            self.fields["is_removed"].read_only = True

    def _user(self):
        return getattr(self.context.get("request"), "user", None)

    def get_is_liked_by_me(self, obj):
        user = self._user()
        if not (user and user.is_authenticated):
            return False
        return obj.likes.filter(user=user).exists()

    def get_reply_count(self, obj):
        annotated = getattr(obj, "reply_count", None)
        if annotated is not None:
            return annotated
        return obj.replies.count()

    def get_can_view_body(self, obj):
        return can_see_removed_body(obj, self._user())

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.is_removed and not data["can_view_body"]:
            data["content"] = REMOVED_CONTENT_PLACEHOLDER
        return data

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Title is required.")
        return value

    def validate_content(self, value):
        value = (value or "").strip()
        if len(value) < 5:
            raise serializers.ValidationError("Add some detail so others can help.")
        return value

    def validate_category(self, value):
        if value not in dict(Post.Category.choices):
            raise serializers.ValidationError("Unknown category.")
        return value
