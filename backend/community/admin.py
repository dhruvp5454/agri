from django.contrib import admin

from community.models import Like, Post, PostReport, Reply


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ["title", "author", "category", "crop", "is_pinned", "is_removed",
                    "views", "likes_count", "created_at"]
    list_filter = ["category", "is_pinned", "is_removed"]
    search_fields = ["title", "content", "crop", "author__username"]
    ordering = ["-created_at"]


@admin.register(Reply)
class ReplyAdmin(admin.ModelAdmin):
    list_display = ["id", "post", "author", "is_accepted_answer", "created_at"]
    list_filter = ["is_accepted_answer"]
    search_fields = ["content", "author__username", "post__title"]


@admin.register(Like)
class LikeAdmin(admin.ModelAdmin):
    list_display = ["user", "post", "created_at"]
    search_fields = ["user__username", "post__title"]


@admin.register(PostReport)
class PostReportAdmin(admin.ModelAdmin):
    list_display = ["post", "reporter", "created_at"]
    search_fields = ["post__title", "reporter__username", "reason"]
