import sqlite3\nfrom concurrent.futures import ThreadPoolExecutor\nfrom threading import Barrier\nfrom pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import call_command, CommandError
from django.test import TestCase, TransactionTestCase, override_settings
from django.db import connection

from opencode.models import AvailableModel
from debates.models import Debate, DebateParticipant, ModelResponse
from debates.structured_models import StructuredDebateRun, DebateRound, DebateTurn
from debates.judge_models import JudgeEvaluation


class RestartRecoveryTests(TestCase):
    def setUp(self):
        self.model_a = AvailableModel.objects.create(model_id="recovery/a", display_name="Recovery A")
        self.model_b = AvailableModel.objects.create(model_id="recovery/b", display_name="Recovery B")
        self.judge = AvailableModel.objects.create(model_id="recovery/judge", display_name="Recovery Judge")

    def test_recovery_preserves_completed_work_and_marks_inflight_work_partial(self):
        debate = Debate.objects.create(question="Recover safely", status="running")
        completed = DebateParticipant.objects.create(debate=debate, model=self.model_a, status="completed")
        running = DebateParticipant.objects.create(debate=debate, model=self.model_b, status="running")
        run = StructuredDebateRun.objects.create(debate=debate, status="running")
        round_obj = DebateRound.objects.create(run=run, number=1, stage="critique", status="running")
        DebateTurn.objects.create(round=round_obj, participant=completed, status="completed", content="Saved turn")
        DebateTurn.objects.create(round=round_obj, participant=running, status="failed", error_message="Not started")
        evaluation = JudgeEvaluation.objects.create(debate=debate, evaluator_model=self.judge, status="queued")

        call_command("recover_interrupted_runs")

        debate.refresh_from_db()
        running.refresh_from_db()
        run.refresh_from_db()
        round_obj.refresh_from_db()
        evaluation.refresh_from_db()
        self.assertEqual(debate.status, "partial")
        self.assertEqual(running.status, "failed")
        self.assertEqual(running.error_message, "Interrupted by application restart; this participant was not automatically retried.")
        self.assertEqual(run.status, "partial")
        self.assertEqual(round_obj.status, "partial")
        self.assertIn("Interrupted by application restart", round_obj.turns.filter(status="failed").first().error_message)
        self.assertEqual(evaluation.status, "failed")
        self.assertEqual(round_obj.turns.filter(status="completed").count(), 1)

    def test_recovery_marks_already_completed_work_as_completed(self):
        debate = Debate.objects.create(question="Finished before shutdown", status="running")
        participants = [
            DebateParticipant.objects.create(debate=debate, model=model, status="completed")
            for model in (self.model_a, self.model_b)
        ]
        run = StructuredDebateRun.objects.create(debate=debate, status="running")
        for number, stage in enumerate(("critique", "rebuttal", "final"), start=1):
            round_obj = DebateRound.objects.create(run=run, number=number, stage=stage, status="completed")
            for participant in participants:
                DebateTurn.objects.create(round=round_obj, participant=participant, status="completed", content="Saved")
        call_command("recover_interrupted_runs")
        debate.refresh_from_db()
        run.refresh_from_db()
        self.assertEqual(debate.status, "completed")
        self.assertEqual(run.status, "completed")
        self.assertEqual(debate.error_message, "")

    def test_cancelled_structured_run_closes_abandoned_round(self):
        debate = Debate.objects.create(question="Cancelled structured run", status="completed")
        participant = DebateParticipant.objects.create(debate=debate, model=self.model_a, status="completed")
        run = StructuredDebateRun.objects.create(debate=debate, status="cancelled")
        round_obj = DebateRound.objects.create(run=run, number=1, stage="critique", status="running")
        DebateTurn.objects.create(round=round_obj, participant=participant, status="failed", error_message="Not started")
        call_command("recover_interrupted_runs")
        round_obj.refresh_from_db()
        self.assertEqual(round_obj.status, "cancelled")
        self.assertIn("cancelled", round_obj.turns.first().error_message.lower())

    def test_recovery_is_idempotent_and_keeps_cancelled_debate_cancelled(self):
        debate = Debate.objects.create(question="Cancelled", status="cancelled")
        participant = DebateParticipant.objects.create(debate=debate, model=self.model_a, status="running")
        call_command("recover_interrupted_runs")
        call_command("recover_interrupted_runs")
        debate.refresh_from_db()
        participant.refresh_from_db()
        self.assertEqual(debate.status, "cancelled")
        self.assertEqual(participant.status, "cancelled")


class SQLiteBackupCommandTests(TransactionTestCase):
    def test_backup_creates_integrity_checked_file(self):
        with TemporaryDirectory() as directory:
            with patch("debates.management.commands.backup_database.BACKUP_DIR", Path(directory)):
                call_command("backup_database", "--output", "test-backup.sqlite3")
            backup = Path(directory) / "test-backup.sqlite3"
            self.assertTrue(backup.exists())
            import sqlite3
            db = sqlite3.connect(backup)
            try:
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            finally:
                db.close()

    def test_backup_rejects_path_traversal(self):
        with TemporaryDirectory() as directory:
            with patch("debates.management.commands.backup_database.BACKUP_DIR", Path(directory)):
                with self.assertRaises(CommandError):
                    call_command("backup_database", "--output", "../outside.sqlite3")

    def test_restore_requires_explicit_confirmation(self):
        with TemporaryDirectory() as directory:
            with patch("debates.management.commands.restore_database.BACKUP_DIR", Path(directory)):
                with self.assertRaises(CommandError):
                    call_command("restore_database", "--from", "missing.sqlite3")

    def test_restore_replaces_database_and_keeps_pre_restore_safety_copy(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            live_path = root / "live.sqlite3"
            backup_dir = root / "backups"
            backup_dir.mkdir()
            backup_path = backup_dir / "known-good.sqlite3"
            for path, value in ((live_path, "before restore"), (backup_path, "from backup")):
                db = sqlite3.connect(path)
                try:
                    db.execute("CREATE TABLE sample (value TEXT)")
                    db.execute("INSERT INTO sample(value) VALUES (?)", [value])
                    db.commit()
                finally:
                    db.close()

            database_settings = {"default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": str(live_path),
                "OPTIONS": {"timeout": 30},
            }}
            with override_settings(DATABASES=database_settings):
                with patch("debates.management.commands.restore_database.BACKUP_DIR", backup_dir):
                    call_command("restore_database", "--from", "known-good.sqlite3", "--confirm")

            restored = sqlite3.connect(live_path)
            try:
                self.assertEqual(restored.execute("SELECT value FROM sample").fetchone()[0], "from backup")
            finally:
                restored.close()
            safety_files = list(backup_dir.glob("pre-restore-*.sqlite3"))
            self.assertEqual(len(safety_files), 1)
            safety = sqlite3.connect(safety_files[0])
            try:
                self.assertEqual(safety.execute("SELECT value FROM sample").fetchone()[0], "before restore")
            finally:
                safety.close()


class LocalRequestSecurityTests(TestCase):
    def test_sqlite_connection_has_busy_timeout_and_supported_journal_mode(self):
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA busy_timeout")
            self.assertEqual(cursor.fetchone()[0], 30000)
            cursor.execute("PRAGMA journal_mode")
            self.assertIn(cursor.fetchone()[0].lower(), {"wal", "memory", "delete"})


    def test_sqlite_serializes_concurrent_writes_without_losing_rows(self):
        with TemporaryDirectory() as directory:
            database = Path(directory) / "concurrent.sqlite3"
            setup = sqlite3.connect(database)
            try:
                setup.execute("PRAGMA journal_mode=WAL")
                setup.execute("CREATE TABLE writes (value INTEGER)")
                setup.commit()
            finally:
                setup.close()
            barrier = Barrier(2)

            def writer(value):
                db = sqlite3.connect(database, timeout=30)
                try:
                    db.execute("PRAGMA busy_timeout=30000")
                    barrier.wait(timeout=5)
                    db.execute("BEGIN IMMEDIATE")
                    db.execute("INSERT INTO writes(value) VALUES (?)", [value])
                    db.commit()
                finally:
                    db.close()

            with ThreadPoolExecutor(max_workers=2) as pool:
                list(pool.map(writer, (1, 2)))
            check = sqlite3.connect(database)
            try:
                self.assertEqual(check.execute("SELECT COUNT(*) FROM writes").fetchone()[0], 2)
            finally:
                check.close()

    def test_state_changing_debate_endpoint_requires_csrf(self):
        model = AvailableModel.objects.create(model_id="csrf/model", display_name="CSRF Model")
        debate = Debate.objects.create(question="CSRF protection", status="running")
        DebateParticipant.objects.create(debate=debate, model=model, status="running")
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        response = client.post(f"/debates/{debate.pk}/cancel/")
        self.assertEqual(response.status_code, 403)

    @override_settings(OPENCODE_API_KEY="do-not-render-this-secret")
    def test_dashboard_does_not_render_provider_secret(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "do-not-render-this-secret")

    @override_settings(OPENCODE_API_KEY="do-not-render-this-secret")
    def test_exports_do_not_contain_provider_secret(self):
        model = AvailableModel.objects.create(model_id="export/model", display_name="Export Model")
        debate = Debate.objects.create(question="Export privacy", status="completed")
        participant = DebateParticipant.objects.create(debate=debate, model=model, status="completed")
        ModelResponse.objects.create(participant=participant, content="A safe answer.")
        for url in (f"/debates/{debate.pk}/export.json", f"/debates/{debate.pk}/export.md"):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, "do-not-render-this-secret")
