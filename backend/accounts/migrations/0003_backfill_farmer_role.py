"""Give every pre-existing account the base workspace.

The post_save signal only fires on a User write, so rows already in the database when
roles shipped would otherwise hold no grant and fall straight through to a 403.
"""
from django.db import migrations

ROLE = "farmer"


def backfill_grants(apps, schema_editor):
    User = apps.get_model("auth", "User")
    UserRole = apps.get_model("accounts", "UserRole")
    FarmerProfile = apps.get_model("accounts", "FarmerProfile")
    existing = set(UserRole.objects.filter(role=ROLE).values_list("user_id", flat=True))
    missing = [user.pk for user in User.objects.exclude(pk__in=existing)]
    UserRole.objects.bulk_create(
        [UserRole(user_id=pk, role=ROLE, is_approved=True) for pk in missing]
    )
    FarmerProfile.objects.exclude(active_role__isnull=True).update(active_role=ROLE)


def remove_backfilled_grants(apps, schema_editor):
    UserRole = apps.get_model("accounts", "UserRole")
    UserRole.objects.filter(role=ROLE, granted_by__isnull=True).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_farmerprofile_active_role_userrole"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(backfill_grants, remove_backfilled_grants),
    ]
