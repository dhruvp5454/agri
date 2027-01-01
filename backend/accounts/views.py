from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from accounts.models import AccountDeletionRequest, FarmerProfile
from accounts.serializers import (
    AccountDeletionRequestReadSerializer,
    AccountDeletionRequestSerializer,
    AuthUserSerializer,
    PasswordChangeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    FarmerProfileSerializer,
    WorkspaceSerializer,
)
from accounts.services import (
    RoleNotHeld,
    revoke_all_tokens,
    switch_workspace,
)
from core.exceptions import api_error_response


class AgriTokenObtainPairView(TokenObtainPairView):
    """JWT login that also returns the authenticated user + profile."""

    def post(self, request, *args, **kwargs):
        from rest_framework.exceptions import APIException
        from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

        from audit import services as audit
        from audit.models import AuditEvent

        serializer = TokenObtainPairSerializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except APIException:
            # A security trail without failed attempts is not much of a trail. The name
            # attempted is kept; the credential never is - nothing here reads the body.
            audit.record(
                AuditEvent.Action.LOGIN_FAILED,
                detail={"attempted": str(request.data.get("username", ""))[:40]},
                request=request,
            )
            raise
        data = dict(serializer.validated_data)
        data["user"] = AuthUserSerializer(serializer.user).data
        audit.record(
            AuditEvent.Action.LOGIN, actor=serializer.user, workspace=None, request=request
        )
        return Response(data)


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def create(self, request, *args, **kwargs):
        from audit import services as audit
        from audit.models import AuditEvent

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        audit.record(
            AuditEvent.Action.REGISTER,
            actor=user,
            target=user,
            detail={"role": request.data.get("role", "")},
            request=request,
        )
        return Response(
            {"success": True, "user": AuthUserSerializer(user).data,
             "message": "Account created. You can now log in."},
            status=status.HTTP_201_CREATED,
        )


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = AuthUserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = FarmerProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        profile, _ = FarmerProfile.objects.get_or_create(user=self.request.user)
        return profile


class LogoutView(APIView):
    """JWT is stateless; this endpoint exists so clients have an explicit
    logout contract. When a refresh token is supplied it is blacklisted too."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        from audit import services as audit
        from audit.models import AuditEvent

        refresh = (request.data or {}).get("refresh")
        if refresh:
            try:
                from rest_framework_simplejwt.tokens import RefreshToken

                RefreshToken(refresh).blacklist()
            except Exception:
                # An expired or already-blacklisted token means the session is over
                # anyway; logout must not fail because of it.
                pass
        audit.record(AuditEvent.Action.LOGOUT, actor=request.user, request=request)
        return Response({"success": True, "message": "Logged out. Discard your tokens."})


class PasswordChangeView(APIView):
    """Change a password after proving the current one, then end every session.

    The access token already in this browser stays valid until it expires; no refresh
    token survives, so the account cannot stay signed in past that window.
    """

    permission_classes = [IsAuthenticated]
    throttle_scope = "auth"

    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        revoked = revoke_all_tokens(request.user)

        from audit import services as audit
        from audit.models import AuditEvent

        audit.record(AuditEvent.Action.PASSWORD_CHANGED, actor=request.user,
                     detail={"tokens_revoked": revoked}, request=request)
        return Response({
            "success": True,
            "message": "Password changed. Sign in again with the new password.",
            "tokens_revoked": revoked,
        })


class PasswordResetRequestView(APIView):
    """Start a password reset. The response never says whether the email exists."""

    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user and user.has_usable_password():
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            base = (settings.FRONTEND_URLS[0] if settings.FRONTEND_URLS
                    else "http://localhost:5173").rstrip("/")
            reset_url = f"{base}/reset-password?uid={uid}&token={token}"
            try:
                send_mail(
                    subject="Reset your AgriSathi password",
                    message=(
                        "Someone asked to reset the password for this AgriSathi account.\n\n"
                        f"Open this link within {settings.PASSWORD_RESET_TIMEOUT // 60} minutes:\n"
                        f"{reset_url}\n\n"
                        "If this was not you, ignore this email; your password has not changed."
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=False,
                )
            except Exception:
                # Do not turn an SMTP failure into an account-existence oracle.
                import logging

                logging.getLogger(__name__).exception("Password reset email failed")
        return Response({
            "success": True,
            "message": "If that email belongs to an account, a reset link has been sent.",
        })


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user_id = force_str(urlsafe_base64_decode(serializer.validated_data["uid"]))
            user = User.objects.get(pk=user_id, is_active=True)
        except (User.DoesNotExist, ValueError, TypeError, OverflowError):
            return api_error_response(
                "invalid_reset_link",
                "This reset link is invalid or has expired. Request a new one.",
                status_code=400,
            )
        if not default_token_generator.check_token(user, serializer.validated_data["token"]):
            return api_error_response(
                "invalid_reset_link",
                "This reset link is invalid or has expired. Request a new one.",
                status_code=400,
            )
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        revoked = revoke_all_tokens(user)

        from audit import services as audit
        from audit.models import AuditEvent

        audit.record(AuditEvent.Action.PASSWORD_RESET, actor=user,
                     detail={"tokens_revoked": revoked}, request=request)
        return Response({
            "success": True,
            "message": "Password reset. Sign in with your new password.",
        })


class AccountDeletionRequestView(APIView):
    """Owner-initiated account closure: request, read, or withdraw.

    Creating a request signs the account out everywhere and marks the profile, but the
    account keeps working until an administrator decides it in the control room. That
    keeps financial records and audit history intact while making the pending state
    visible to its owner.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        record = AccountDeletionRequest.objects.filter(user=request.user).first()
        return Response({
            "success": True,
            "request": AccountDeletionRequestReadSerializer(record).data if record else None,
            "account_state": request.user.profile.account_state,
        })

    def post(self, request):
        record = AccountDeletionRequest.objects.filter(user=request.user).first()
        if record and record.status == AccountDeletionRequest.Status.PENDING:
            return Response({
                "success": True,
                "message": "A deletion request is already awaiting review.",
                "request": AccountDeletionRequestReadSerializer(record).data,
            })
        serializer = AccountDeletionRequestSerializer(
            data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        record, _ = AccountDeletionRequest.objects.update_or_create(
            user=request.user,
            defaults={
                "reason": serializer.validated_data.get("reason", ""),
                "status": AccountDeletionRequest.Status.PENDING,
                "reviewed_by": None,
                "reviewed_at": None,
                "review_note": "",
            },
        )
        profile, _ = FarmerProfile.objects.get_or_create(user=request.user)
        profile.account_state = FarmerProfile.AccountState.DELETION_REQUESTED
        profile.account_state_reason = "Account holder requested closure."
        profile.account_state_changed_at = timezone.localtime()
        profile.save(update_fields=["account_state", "account_state_reason",
                                   "account_state_changed_at", "updated_at"])
        revoked = revoke_all_tokens(request.user)

        from audit import services as audit
        from audit.models import AuditEvent

        audit.record(
            AuditEvent.Action.ACCOUNT_DELETION_REQUESTED,
            actor=request.user,
            target=request.user,
            detail={"reason": record.reason[:200], "tokens_revoked": revoked},
            request=request,
        )
        return Response({
            "success": True,
            "message": "Deletion requested. An administrator will review it; you have been "
                       "signed out on every device.",
            "request": AccountDeletionRequestReadSerializer(record).data,
            "tokens_revoked": revoked,
        }, status=201)

    def delete(self, request):
        record = AccountDeletionRequest.objects.filter(
            user=request.user, status=AccountDeletionRequest.Status.PENDING).first()
        if not record:
            return api_error_response(
                "no_pending_request", "There is no pending deletion request to withdraw.",
                status_code=404,
            )
        record.status = AccountDeletionRequest.Status.WITHDRAWN
        record.save(update_fields=["status", "updated_at"])
        profile, _ = FarmerProfile.objects.get_or_create(user=request.user)
        profile.account_state = FarmerProfile.AccountState.ACTIVE
        profile.account_state_reason = "Deletion request withdrawn by the account holder."
        profile.account_state_changed_at = timezone.localtime()
        profile.save(update_fields=["account_state", "account_state_reason",
                                   "account_state_changed_at", "updated_at"])

        from audit import services as audit
        from audit.models import AuditEvent

        audit.record(
            AuditEvent.Action.ACCOUNT_DELETION_WITHDRAWN,
            actor=request.user,
            target=request.user,
            request=request,
        )
        return Response({"success": True, "message": "Deletion request withdrawn."})


class WorkspaceSwitchView(APIView):
    """POST /api/v1/auth/workspace/ - move an account to another workspace it holds.

    The grant is re-checked here, so switching is not just the client redrawing the
    sidebar: asking for a workspace you were never granted returns HTTP 403.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = WorkspaceSerializer

    def post(self, request):
        from audit import services as audit
        from audit.models import AuditEvent

        serializer = WorkspaceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        asked = serializer.validated_data["role"]
        try:
            workspace = switch_workspace(request.user, asked)
        except RoleNotHeld as exc:
            audit.record(
                AuditEvent.Action.WORKSPACE_DENIED,
                actor=request.user,
                detail={"asked": asked},
                request=request,
            )
            return api_error_response("workspace_not_granted", str(exc), status_code=403)
        audit.record(
            AuditEvent.Action.WORKSPACE_SWITCH,
            actor=request.user,
            workspace=workspace,
            detail={"asked": asked},
            request=request,
        )
        return Response(
            {
                "success": True,
                "workspace": workspace,
                "user": AuthUserSerializer(request.user).data,
                "message": f"Switched to the {workspace} workspace.",
            }
        )
