from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import BasePermission, IsAuthenticated, SAFE_METHODS
from rest_framework.response import Response

from community.models import Like, Post, PostReport, Reply
from community.serializers import PostReportSerializer, PostSerializer, ReplySerializer
from community.services import (
    can_moderate,
    notify_answer_accepted,
    notify_new_reply,
    report_count,
)

_ALLOWED_ORDERING = {
    "created_at", "-created_at", "likes", "-likes", "views", "-views",
    "likes_count", "-likes_count", "title", "-title",
}


class PublicReadOrAuthenticatedWrite(BasePermission):
    """Anyone may read the community feed; only signed-in farmers may post or reply."""

    message = "Sign in to participate in the community."

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_authenticated)


class IsAuthorOrModerator(BasePermission):
    """Object-level: the author may edit their own content, staff may moderate it."""

    message = "You can only change your own posts."

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if not (user and user.is_authenticated):
            return False
        author_id = getattr(obj, "author_id", None)
        return author_id == user.pk or can_moderate(user)


class PostViewSet(viewsets.ModelViewSet):
    """Farmer community feed: public read, author-owned writes, staff moderation."""

    serializer_class = PostSerializer
    permission_classes = [PublicReadOrAuthenticatedWrite, IsAuthorOrModerator]

    def get_queryset(self):
        params = self.request.query_params
        user = self.request.user
        queryset = (
            Post.objects.select_related("author")
            .annotate(reply_count=Count("replies", distinct=True))
        )

        categories = [c for c in params.get("category", "").split(",") if c.strip()]
        if categories:
            queryset = queryset.filter(category__in=categories)

        crop = params.get("crop", "").strip()
        if crop:
            queryset = queryset.filter(crop__iexact=crop)

        search = params.get("search", "").strip()
        if search:
            queryset = queryset.filter(Q(title__icontains=search) | Q(content__icontains=search))

        author = params.get("author", "").strip()
        if author in ("me", "mine"):
            if user and user.is_authenticated:
                queryset = queryset.filter(author=user)
        elif author.isdigit():
            queryset = queryset.filter(author_id=int(author))

        if params.get("has_accepted_answer", "").lower() in ("1", "true", "yes"):
            queryset = queryset.filter(replies__is_accepted_answer=True).distinct()

        ordering = params.get("ordering", "").strip()
        if ordering in ("likes", "-likes"):
            ordering = "likes_count" if ordering == "likes" else "-likes_count"
        if ordering in _ALLOWED_ORDERING:
            queryset = queryset.order_by(ordering)
        else:
            queryset = queryset.order_by("-is_pinned", "-created_at")
        return queryset

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        Post.objects.filter(pk=instance.pk).update(views=F("views") + 1)
        instance.refresh_from_db(fields=["views"])
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def like(self, request, pk=None):
        """Toggle the calling user's like on this post; the count stays denormalised."""
        post = self.get_object()
        like = Like.objects.filter(user=request.user, post=post).first()
        if like:
            like.delete()
            liked = False
        else:
            Like.objects.create(user=request.user, post=post)
            liked = True
        likes_count = post.likes.count()
        Post.objects.filter(pk=post.pk).update(likes_count=likes_count)
        return Response({"post": post.id, "liked": liked, "likes_count": likes_count})


class PostReplyListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/v1/community/posts/<id>/replies/."""

    serializer_class = ReplySerializer
    permission_classes = [PublicReadOrAuthenticatedWrite]

    def get_post(self):
        return get_object_or_404(Post, pk=self.kwargs["pk"])

    def get_queryset(self):
        return (
            Reply.objects.filter(post_id=self.kwargs["pk"])
            .select_related("author")
            .order_by("created_at")
        )

    def create(self, request, *args, **kwargs):
        post = self.get_post()
        if post.is_removed:
            raise ValidationError(
                {"post": "This post is hidden by moderators, so replies are closed."}
            )
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reply = serializer.save(post=post, author=request.user)
        notify_new_reply(reply)
        return Response(
            self.get_serializer(reply, context=self.get_serializer_context()).data,
            status=status.HTTP_201_CREATED,
        )


class ReplyAcceptView(generics.GenericAPIView):
    """POST /api/v1/community/replies/<id>/accept/ - post author or staff only."""

    serializer_class = ReplySerializer
    permission_classes = [IsAuthenticated]

    def post(self, request, pk=None):
        reply = get_object_or_404(Reply.objects.select_related("post", "post__author"), pk=pk)
        post = reply.post
        if not (post.author_id == request.user.pk or can_moderate(request.user)):
            raise PermissionDenied(
                "Only the person who asked the question (or a moderator) can accept an answer."
            )
        raw = request.data.get("accepted", True) if isinstance(request.data, dict) else True
        if isinstance(raw, str):
            accept = raw.lower() in ("1", "true", "yes", "on")
        else:
            accept = bool(raw)

        if accept:
            Reply.objects.filter(post=post, is_accepted_answer=True).exclude(pk=reply.pk).update(
                is_accepted_answer=False
            )
        reply.is_accepted_answer = accept
        reply.save(update_fields=["is_accepted_answer", "updated_at"])
        if accept:
            notify_answer_accepted(reply)
        return Response(
            self.get_serializer(reply, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class PostReportCreateView(generics.CreateAPIView):
    """POST /api/v1/community/posts/<id>/report/ - stores the flag for staff review."""

    serializer_class = PostReportSerializer
    permission_classes = [IsAuthenticated]

    def create(self, request, *args, **kwargs):
        post = get_object_or_404(Post, pk=self.kwargs["pk"])
        data = dict(request.data or {})
        data.pop("post", None)
        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        report = serializer.save(post=post, reporter=request.user)
        return Response(
            {
                "id": report.id,
                "post": post.id,
                "reason": report.reason,
                "reports_on_post": report_count(post),
                "message": "Report saved. The AgriSathi moderation team reviews flags daily.",
            },
            status=status.HTTP_201_CREATED,
        )
