from django.urls import path
from rest_framework.routers import DefaultRouter

from learning.views import ArticleViewSet, BookmarkListView

router = DefaultRouter()
router.register("learning/articles", ArticleViewSet, basename="learning-article")

urlpatterns = [
    path("learning/bookmarks/", BookmarkListView.as_view(), name="learning-bookmarks"),
] + router.urls
