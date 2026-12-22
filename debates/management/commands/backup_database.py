from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone

BACKUP_DIR = Path(settings.BASE_DIR) / "backups"


class Command(BaseCommand):
    help = "Create a consistent SQLite backup using SQLite's online backup API."

    def add_arguments(self, parser):
        parser.add_argument("--output", help="Optional filename inside the local backups folder.")

    def handle(self, *args, **options):
        if connection.vendor != "sqlite":
            raise CommandError("This backup command currently supports SQLite only.")
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        filename = options.get("output") or f"debatecore-{timezone.now().strftime('%Y%m%d-%H%M%S-%f')}.sqlite3"
        if Path(filename).name != filename or not filename.lower().endswith((".sqlite3", ".db")):
            raise CommandError("--output must be a filename ending in .sqlite3 or .db; directory paths are not allowed.")
        destination = BACKUP_DIR / filename
        if destination.exists():
            raise CommandError(f"Backup already exists: {destination}")
        connection.ensure_connection()
        try:
            import sqlite3
            target = sqlite3.connect(destination)
            try:
                connection.connection.backup(target)
            finally:
                target.close()
            check = sqlite3.connect(destination)
            try:
                result = check.execute("PRAGMA integrity_check").fetchone()[0]
            finally:
                check.close()
            if result != "ok":
                destination.unlink(missing_ok=True)
                raise CommandError(f"Backup integrity check failed: {result}")
        except Exception:
            destination.unlink(missing_ok=True)
            raise
        self.stdout.write(self.style.SUCCESS(f"Verified SQLite backup created: {destination}"))
