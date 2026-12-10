from django.apps import AppConfig
from django.db.backends.signals import connection_created


def _enable_sqlite_fk(sender, connection, **kwargs):
    if connection.vendor == "sqlite":
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA foreign_keys = ON")


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"

    def ready(self):
        connection_created.connect(_enable_sqlite_fk, weak=False)
