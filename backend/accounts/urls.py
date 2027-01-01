from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from accounts.views import (
    AccountDeletionRequestView,
    AgriTokenObtainPairView,
    LogoutView,
    MeView,
    PasswordChangeView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    ProfileView,
    RegisterView,
    WorkspaceSwitchView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", AgriTokenObtainPairView.as_view(), name="login"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("password/change/", PasswordChangeView.as_view(), name="password-change"),
    path("password-reset/", PasswordResetRequestView.as_view(), name="password-reset"),
    path("password-reset/confirm/", PasswordResetConfirmView.as_view(),
         name="password-reset-confirm"),
    path("account/deletion-request/", AccountDeletionRequestView.as_view(),
         name="account-deletion-request"),
    path("me/", MeView.as_view(), name="me"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("workspace/", WorkspaceSwitchView.as_view(), name="workspace-switch"),
]
