"""Application configuration for the Healthcare API."""

from __future__ import annotations

from django.apps import AppConfig
from django.core.checks import Tags, Warning, register


class ApiConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "api"
    verbose_name = "Healthcare Management System"

    def ready(self):
        from . import signals  # noqa: F401

        register(check_database_configuration, Tags.database)
        register(check_required_settings, Tags.security)


def check_database_configuration(app_configs, **kwargs):
    errors = []
    from django.conf import settings

    if settings.DATABASES["default"].get("CONN_MAX_AGE", 0) < 60:
        errors.append(
            Warning(
                "Database persistent connections are disabled or very low.",
                hint="Set CONN_MAX_AGE to a value suitable for your deployment.",
                id="api.W001",
            )
        )
    return errors


def check_required_settings(app_configs, **kwargs):
    errors = []
    from django.conf import settings

    if not settings.DEBUG and settings.SECRET_KEY.startswith("django-insecure"):
        errors.append(
            Warning(
                "Production SECRET_KEY appears to use the development fallback.",
                hint="Set DJANGO_SECRET_KEY in the environment.",
                id="api.W002",
            )
        )
    return errors
