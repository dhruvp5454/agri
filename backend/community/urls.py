from django.urls import path
from rest_framework.routers import DefaultRouter

from community.views import PostReplyListCreateView, PostReportCreateView, PostViewSet, ReplyAcceptView

router = DefaultRouter()
router.register("community/posts", PostViewSet, basename="community-post")

urlpatterns = [
    path("community/posts/<int:pk>/replies/", PostReplyListCreateView.as_view(),
         name="community-post-replies"),
    path("community/posts/<int:pk>/report/", PostReportCreateView.as_view(),
         name="community-post-report"),
    path("community/replies/<int:pk>/accept/", ReplyAcceptView.as_view(),
         name="community-reply-accept"),
] + router.urls
