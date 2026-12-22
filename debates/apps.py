import logging
from django.apps import AppConfig
from django.db.backends.signals import connection_created

logger = logging.getLogger(__name__)


def configure_sqlite_connection(sender, connection, **kwargs):
    if connection.vendor != "sqlite":
        return
    try:
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA busy_timeout = 30000")
            cursor.execute("PRAGMA synchronous = NORMAL")
            cursor.execute("PRAGMA journal_mode = WAL")
    except Exception:
        # SQLite in-memory test databases may not support WAL; timeout remains configured.
        logger.debug("Could not enable SQLite WAL for this connection.", exc_info=True)


class DebatesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "debates"

    def ready(self):
        connection_created.connect(configure_sqlite_connection, dispatch_uid="debatecore_sqlite_pragmas")
