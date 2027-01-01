from django.apps import AppConfig


class DashboardsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "dashboards"
    verbose_name = "Role dashboards"

    def ready(self):
        from dashboards import integrations

        integrations.load()
