import os
import sqlite3
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, connection
from django.utils import timezone

BACKUP_DIR = Path(settings.BASE_DIR) / "backups"


def _integrity_check(path):
    db = sqlite3.connect(f"file:{Path(path).resolve().as_posix()}?mode=ro", uri=True)
    try:
        return db.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        db.close()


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
            check = _integrity_check(source)
        except sqlite3.DatabaseError as exc:
            raise CommandError(f"Backup is not a valid SQLite database: {exc}") from exc
        if check != "ok":
            raise CommandError(f"Backup failed SQLite integrity_check: {check}")

        database_path.parent.mkdir(parents=True, exist_ok=True)
        safety_path = BACKUP_DIR / f"pre-restore-{timezone.now().strftime('%Y%m%d-%H%M%S-%f')}.sqlite3"
        temp_path = None
        try:
            # The server must be stopped. Closing Django connections avoids replacing an open DB on Windows.
            for db_connection in connections.all():
                db_connection.close()
            if database_path.exists():
                live_db = sqlite3.connect(database_path)
                safety_db = sqlite3.connect(safety_path)
                try:
                    live_db.backup(safety_db)
                finally:
                    safety_db.close()
                    live_db.close()

            fd, temp_name = tempfile.mkstemp(prefix="debatecore-restore-", suffix=".sqlite3", dir=database_path.parent)
            os.close(fd)
            temp_path = Path(temp_name)
            source_db = sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True)
            target_db = sqlite3.connect(temp_path)
            try:
                source_db.backup(target_db)
            finally:
                target_db.close()
                source_db.close()
            if _integrity_check(temp_path) != "ok":
                raise CommandError("Restored temporary database failed integrity_check.")
            for suffix in ("-wal", "-shm"):
                sidecar = Path(str(database_path) + suffix)
                if sidecar.exists():
                    sidecar.unlink()
            os.replace(temp_path, database_path)
        except Exception:
            if temp_path and temp_path.exists():
                temp_path.unlink()
            raise
        self.stdout.write(self.style.SUCCESS(
            f"Database restored from {source.name}. Safety backup: {safety_path if safety_path.exists() else 'not needed'}"
        ))
