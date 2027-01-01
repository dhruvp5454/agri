from django.db.models import F, Q
from rest_framework import generics, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission, IsAuthenticated, SAFE_METHODS
from rest_framework.response import Response

from accounts.models import Role
from accounts.services import has_role
from learning.models import Article, Bookmark
from learning.serializers import ArticleSerializer, BookmarkSerializer

_TRUTHY = {"1", "true", "yes", "on"}
_ALLOWED_ORDERING = {
    "created_at", "-created_at", "views", "-views", "title", "-title", "updated_at", "-updated_at",
}


class PublicReadOrVerifiedWriter(BasePermission):
    """Articles are public to read; Django staff or a verified AgriSathi Expert may write.

    An expert grant that is still pending verification cannot publish - `has_role`
    only counts approved grants.
    """

    message = "Learning articles can be created or edited by staff or a verified expert."

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if not (user and user.is_authenticated):
            return False
        return bool(user.is_staff or has_role(user, Role.EXPERT))


class ArticleViewSet(viewsets.ModelViewSet):
    """Learning Centre articles: public read, staff-managed content."""

    serializer_class = ArticleSerializer
    permission_classes = [PublicReadOrVerifiedWriter]

    def get_queryset(self):
        params = self.request.query_params
        user = self.request.user
        is_staff = bool(
            user and user.is_authenticated
            and (user.is_staff or has_role(user, Role.EXPERT))
        )

        queryset = Article.objects.select_related("author")
        if not (is_staff and params.get("include_unpublished", "").lower() in _TRUTHY):
            queryset = queryset.filter(published=True)

        categories = [c for c in params.get("category", "").split(",") if c.strip()]
        if categories:
            queryset = queryset.filter(category__in=categories)

        for field in ("language", "difficulty", "crop"):
            value = params.get(field, "").strip()
            if value:
                if field == "crop":
                    queryset = queryset.filter(crop__iexact=value)
                else:
                    queryset = queryset.filter(**{field: value})

        author = params.get("author", "").strip()
        if author.isdigit():
            queryset = queryset.filter(author_id=int(author))

        search = params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) | Q(body_markdown__icontains=search)
            )

        ordering = params.get("ordering", "").strip()
        if ordering not in _ALLOWED_ORDERING:
            ordering = "-created_at"
        return queryset.order_by(ordering)

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        Article.objects.filter(pk=instance.pk).update(views=F("views") + 1)
        instance.refresh_from_db(fields=["views"])
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @action(detail=True, methods=["post"], url_path="bookmark",
            permission_classes=[IsAuthenticated], serializer_class=ArticleSerializer)
    def bookmark(self, request, pk=None):
        """Toggle the calling farmer's bookmark on this article."""
        article = self.get_object()
        bookmark = Bookmark.objects.filter(user=request.user, article=article).first()
        if bookmark:
            bookmark.delete()
            bookmarked = False
        else:
            Bookmark.objects.create(user=request.user, article=article)
            bookmarked = True
        return Response({"article": article.id, "slug": article.slug, "bookmarked": bookmarked})


class BookmarkListView(generics.ListAPIView):
    """The authenticated farmer's own saved articles."""

    serializer_class = BookmarkSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = (
            Bookmark.objects.filter(user=self.request.user)
            .select_related("article", "article__author")
        )
        category = self.request.query_params.get("category", "").strip()
        if category:
            queryset = queryset.filter(article__category=category)
        return queryset.order_by("-created_at")
