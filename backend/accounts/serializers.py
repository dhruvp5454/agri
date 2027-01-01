from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from accounts.models import (
    CONTROLLED_ROLES,
    AccountDeletionRequest,
    FarmerProfile,
    Role,
    SELF_SERVICE_ROLES,
    UserRole,
)
from accounts.services import create_account, workspace_for


class UserRoleSerializer(serializers.ModelSerializer):
    label = serializers.SerializerMethodField()

    class Meta:
        model = UserRole
        fields = ["role", "label", "is_approved", "note", "created_at"]
        read_only_fields = fields

    def get_label(self, obj) -> str:
        return Role(obj.role).label


class FarmerProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = FarmerProfile
        fields = [
            "id", "full_name", "phone", "location", "state",
            "preferred_language", "farming_experience_years", "avatar",
            "theme_preference", "completion_percent", "active_role", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "completion_percent", "active_role", "created_at", "updated_at"]

    def validate_phone(self, value):
        if value and not value.replace("+", "", 1).replace("-", "", 1).replace(" ", "", 1).isdigit():
            raise serializers.ValidationError("Phone may contain digits, spaces, + and - only.")
        return value

    def validate_farming_experience_years(self, value):
        if value is not None and (value < 0 or value > 80):
            raise serializers.ValidationError("Experience must be between 0 and 80 years.")
        return value


class AuthUserSerializer(serializers.ModelSerializer):
    """Login/`me` payload: the account plus every workspace it may open.

    `roles` carries unapproved grants too (with `is_approved: false`) so the client can
    show 'expert, pending verification' instead of silently hiding the request.
    """

    profile = FarmerProfileSerializer(read_only=True)
    roles = serializers.SerializerMethodField()
    workspace = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "username", "email", "first_name", "last_name", "date_joined",
            "is_staff", "profile", "roles", "workspace",
        ]
        read_only_fields = fields

    def get_roles(self, obj) -> list:
        grants = UserRole.objects.filter(user=obj).order_by("role")
        return UserRoleSerializer(grants, many=True).data

    def get_workspace(self, obj) -> str:
        return workspace_for(obj)


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True)
    email = serializers.EmailField(required=True)
    role = serializers.ChoiceField(
        choices=[(value, Role(value).label) for value in SELF_SERVICE_ROLES],
        default=Role.FARMER,
        write_only=True,
    )

    class Meta:
        model = User
        fields = ["username", "email", "password", "password_confirm", "first_name", "last_name", "role"]

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("An account with this username already exists.")
        return value

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate_role(self, value):
        if value in CONTROLLED_ROLES:
            raise serializers.ValidationError(
                f"The {Role(value).label} workspace is assigned by an administrator "
                "after verification, not chosen during registration."
            )
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        role = validated_data.pop("role", Role.FARMER)
        return create_account(role=role, **validated_data)


class WorkspaceSerializer(serializers.Serializer):
    """Body for POST /auth/workspace/ - the switch a signed-in user may request."""

    role = serializers.ChoiceField(choices=Role.choices)


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, validators=[validate_password])
    new_password_confirm = serializers.CharField(write_only=True)

    def validate_current_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Your current password is not correct.")
        return value

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password_confirm": "Passwords do not match."})
        if attrs["new_password"] == attrs["current_password"]:
            raise serializers.ValidationError(
                {"new_password": "Choose a password different from the current one."})
        return attrs


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, validators=[validate_password])
    new_password_confirm = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password_confirm": "Passwords do not match."})
        return attrs


class AccountDeletionRequestSerializer(serializers.Serializer):
    """Owner-initiated closure. `confirmation` is a typed word, not a checkbox."""

    password = serializers.CharField(write_only=True)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=500)
    confirmation = serializers.CharField(write_only=True)

    def validate_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Your password is not correct.")
        return value

    def validate_confirmation(self, value):
        if value.strip().upper() != "DELETE":
            raise serializers.ValidationError('Type DELETE to confirm.')
        return value


class AccountDeletionRequestReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccountDeletionRequest
        fields = ["id", "status", "reason", "created_at", "reviewed_at", "review_note"]
        read_only_fields = fields
