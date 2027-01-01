from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

from accounts.models import AccountDeletionRequest, FarmerProfile, UserRole
from accounts.services import grant_role, revoke_role


class FarmerProfileInline(admin.StackedInline):
    model = FarmerProfile
    can_delete = False
    extra = 0


class UserRoleInline(admin.TabularInline):
    """Workspaces held by this account - where an admin grants Expert or Administrator."""

    model = UserRole
    fk_name = "user"
    extra = 0
    fields = ["role", "is_approved", "note"]
    readonly_fields = ["granted_by"]


class ExtendedUserAdmin(UserAdmin):
    inlines = list(UserAdmin.inlines) + [FarmerProfileInline, UserRoleInline]


@admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    list_display = ["user", "role", "is_approved", "granted_by", "created_at"]
    list_filter = ["role", "is_approved"]
    search_fields = ["user__username", "user__email"]
    actions = ["approve_grants", "revoke_grants"]

    @admin.action(description="Approve selected workspace grants")
    def approve_grants(self, request, queryset):
        for grant in queryset:
            grant_role(grant.user, grant.role, granted_by=request.user, is_approved=True)
        self.message_user(request, f"{queryset.count()} grant(s) approved.")

    @admin.action(description="Revoke selected workspace grants")
    def revoke_grants(self, request, queryset):
        count = sum(revoke_role(grant.user, grant.role) for grant in queryset)
        self.message_user(request, f"{count} grant(s) revoked.")


admin.site.unregister(User)
admin.site.register(User, ExtendedUserAdmin)
admin.site.register(FarmerProfile)


@admin.register(AccountDeletionRequest)
class AccountDeletionRequestAdmin(admin.ModelAdmin):
    list_display = ["user", "status", "created_at", "reviewed_by", "reviewed_at"]
    list_filter = ["status"]
    search_fields = ["user__username", "user__email"]
    readonly_fields = ["user", "reason", "status", "reviewed_by", "reviewed_at",
                       "review_note", "created_at", "updated_at"]

    def has_add_permission(self, request):
        # Requests come from the account holder, never from an administrator.
        return False
