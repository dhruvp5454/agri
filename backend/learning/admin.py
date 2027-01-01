from django.contrib import admin

from learning.models import Article, Bookmark


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ["title", "category", "language", "difficulty", "crop", "published", "views", "author"]
    list_filter = ["category", "language", "difficulty", "published"]
    search_fields = ["title", "body_markdown", "crop"]
    prepopulated_fields = {"slug": ["title"]}
    ordering = ["-created_at"]


@admin.register(Bookmark)
class BookmarkAdmin(admin.ModelAdmin):
    list_display = ["user", "article", "created_at"]
    search_fields = ["user__username", "article__title"]
