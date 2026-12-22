import os
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, connection
from django.utils import timezone

BACKUP_DIR = Path(settings.BASE_DIR) / "backups"


class Command(BaseCommand):
    help = "Restore a verified SQLite backup. Stop the web server before running this command."

    def add_arguments(self, parser):
        parser.add_argument("--from", dest="source", required=True, help="Backup filename located inside the local backups folder.")
        parser.add_argument("--confirm", action="store_true", help="Confirm replacing the current local database.")

    def handle(self, *args, **options):
        if connection.vendor != "sqlite":
            raise CommandError("This restore command currently supports SQLite only.")
        if not options["confirm"]:
            raise CommandError("Restore is destructive. Stop the server and pass --confirm after verifying the backup.")
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        source_arg = Path(options["source"])
        source = (BACKUP_DIR / source_arg).resolve() if not source_arg.is_absolute() else source_arg.resolve()
        if source.parent != BACKUP_DIR.resolve() or not source.is_file() or source.suffix.lower() not in {".sqlite3", ".db"}:
            raise CommandError("Restore source must be an existing .sqlite3 or .db file directly inside the backups folder.")
        database_path = Path(settings.DATABASES["default"]["NAME"]).resolve()
        if source == database_path:
            raise CommandError("The live database cannot be used as its own restore source.")

        try:
            with sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True) as source_db:
                check = source_db.execute("PRAGMA integrity_check").fetchone()[0]
                if check != "ok":
                    raise CommandError(f"Backup failed SQLite integrity_check: {check}")
        except sqlite3.DatabaseError as exc:
            raise CommandError(f"Backup is not a valid SQLite database: {exc}") from exc

        database_path.parent.mkdir(parents=True, exist_ok=True)
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        safety_name = f"pre-restore-{timezone.now().strftime('%Y%m%d-%H%M%S')}.sqlite3"
        safety_path = BACKUP_DIR / safety_name
        temp_path = None
        try:
            for db_connection in connections.all():
                db_connection.close()
            if database_path.exists():
                with sqlite3.connect(database_path) as live_db, sqlite3.connect(safety_path) as safety_db:
                    live_db.backup(safety_db)
            fd, temp_name = tempfile.mkstemp(prefix="debatecore-restore-", suffix=".sqlite3", dir=database_path.parent)
            os.close(fd)
            temp_path = Path(temp_name)
            with sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True) as source_db, sqlite3.connect(temp_path) as target_db:
                source_db.backup(target_db)
            with sqlite3.connect(temp_path) as check_db:
                check = check_db.execute("PRAGMA integrity_check").fetchone()[0]
            if check != "ok":
                raise CommandError(f"Restored temporary database failed integrity_check: {check}")
            os.replace(temp_path, database_path)
        except Exception:
            if temp_path and temp_path.exists():
                temp_path.unlink()
            raise
        self.stdout.write(self.style.SUCCESS(f"Database restored from {source.name}. Safety backup: {safety_path if safety_path.exists() else 'not needed'}"))
