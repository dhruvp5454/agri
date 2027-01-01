from rest_framework.permissions import BasePermission, SAFE_METHODS

from accounts.models import Role
from accounts.services import has_role, is_platform_admin


class HasWorkspace(BasePermission):
    """Gate a view on an approved role grant, enforced here rather than in React.

    Set `role` on a subclass, or `required_role` on the view. Hiding a menu item in the
    client is presentation only - this is what makes a 403 real.
    """

    role = None

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        role = self.role or getattr(view, "required_role", None)
        if role is None:
            return True
        if not has_role(user, role):
            self.message = (
                f"The {Role(role).label} workspace is not enabled on your account."
            )
            return False
        return True


class AnyWorkspace(BasePermission):
    """Allow any of several workspaces; used where one endpoint serves two dashboards."""

    roles: tuple = ()

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        allowed = tuple(self.roles) or tuple(getattr(view, "required_roles", ()))
        if not allowed:
            return True
        if not any(has_role(user, role) for role in allowed):
            labels = ", ".join(Role(role).label for role in allowed)
            self.message = f"This action needs one of these workspaces: {labels}."
            return False
        return True


class IsFarmer(HasWorkspace):
    role = Role.FARMER


class IsBuyer(HasWorkspace):
    role = Role.BUYER


class IsEquipmentProvider(HasWorkspace):
    role = Role.EQUIPMENT


class IsTransporter(HasWorkspace):
    role = Role.TRANSPORTER


class IsWarehouseOperator(HasWorkspace):
    role = Role.WAREHOUSE


class IsCooperativeManager(HasWorkspace):
    role = Role.COOPERATIVE


class IsFieldOfficer(HasWorkspace):
    role = Role.FIELD_OFFICER


class IsSupportStaff(HasWorkspace):
    """`has_role` only counts approved grants, so an unverified staff account is excluded."""

    role = Role.SUPPORT


class IsExpert(HasWorkspace):
    """`has_role` only counts approved grants, so an unverified expert is excluded."""

    role = Role.EXPERT


class IsAdminRole(BasePermission):
    """AgriSathi administrator: holds the ADMIN workspace or is a Django superuser."""

    message = "AgriSathi administrators only."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and is_platform_admin(user))


class IsOwnerOrAdmin(BasePermission):
    """Object-level access for the record owner and for administrators."""

    def has_object_permission(self, request, view, obj):
        if IsAdminRole().has_permission(request, view):
            return True
        return IsOwner().has_object_permission(request, view, obj)


class IsOwner(BasePermission):
    """Object-level authorization: access allowed only to the record's owner.

    Works with objects exposing either `.owner` or `.farmer` pointing at request.user,
    or with a plain user object (profiles).
    """

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        owner = getattr(obj, "owner", None) or getattr(obj, "farmer", None) or getattr(obj, "user", None)
        return owner == user


class IsOwnerOrReadOnly(BasePermission):
    """Read for any authenticated user, mutate only for the owner."""

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return IsOwner().has_object_permission(request, view, obj)
