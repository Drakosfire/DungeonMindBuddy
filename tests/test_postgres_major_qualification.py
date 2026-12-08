"""Boundary checks for the isolated PostgreSQL major-version qualification."""

import os
import io
import sys
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stdout
from types import SimpleNamespace
from uuid import uuid4
from unittest import mock

from scripts import benchmark_application_state_service as driver
from scripts.postgres_major_restore_sql import TIMEOUT_SETTING, adapt_synthetic_restore
from scripts import summarize_postgres_major_benchmark as summary

SAFE_DSN = "postgresql://bench:benchmark-only@pg16:5432/buddy_pg_major_benchmark"
RUN_ID = "00000000-0000-4000-8000-000000000001"


class TargetGuardTests(unittest.TestCase):
    def setUp(self):
        self.environment = mock.patch.dict(
            os.environ,
            {driver.WRITE_GUARD_ENV: "1", driver.RUN_ID_ENV: RUN_ID},
            clear=True,
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def test_libpq_query_and_environment_overrides_are_refused(self):
        for dsn in (SAFE_DSN + "?hostaddr=127.0.0.1", SAFE_DSN + "?dbname=other"):
            with self.subTest(dsn=dsn), mock.patch.object(driver, "load_runtime_dsn", return_value=dsn):
                with self.assertRaisesRegex(SystemExit, "Refusing APP-STATE benchmark DSN"):
                    driver._dsn()
        with mock.patch.object(driver, "load_runtime_dsn", return_value=SAFE_DSN):
            with mock.patch.dict(os.environ, {"PGHOSTADDR": "127.0.0.1"}):
                with self.assertRaisesRegex(SystemExit, "Refusing APP-STATE benchmark DSN"):
                    driver._dsn()

    def test_wrong_major_refuses_before_migration(self):
        connection = mock.MagicMock()
        connection.execute.return_value.fetchone.return_value = (
            driver.DATABASE_NAME, driver.DATABASE_USER, 170000
        )
        with mock.patch.object(driver.psycopg, "connect") as connect, mock.patch.object(driver, "upgrade_to_head") as upgrade:
            connect.return_value.__enter__.return_value = connection
            with self.assertRaisesRegex(SystemExit, "unexpected database, role, or server major"):
                driver._prepare(SAFE_DSN, RUN_ID, 32)
            upgrade.assert_not_called()
            self.assertEqual(connection.execute.call_count, 1)

    def test_nonempty_target_refuses_before_migration(self):
        connection = mock.MagicMock()
        connection.execute.return_value.fetchone.side_effect = [
            (driver.DATABASE_NAME, driver.DATABASE_USER, 160015), (True,)
        ]
        with mock.patch.object(driver.psycopg, "connect") as connect, mock.patch.object(driver, "upgrade_to_head") as upgrade:
            connect.return_value.__enter__.return_value = connection
            with self.assertRaisesRegex(SystemExit, "database is not empty"):
                driver._prepare(SAFE_DSN, RUN_ID, 32)
            upgrade.assert_not_called()

    def test_driver_refuses_mutating_inline_warmup(self):
        with mock.patch.object(sys, "argv", ["benchmark", "run", "--clients", "1", "--warmup-seconds", "1"]):
            with self.assertRaises(SystemExit) as exc:
                driver.main()
        self.assertEqual(exc.exception.code, 2)

    def test_conversation_benchmark_rejects_dirty_or_missing_fixture(self):
        for rows, existing in (([], 0), ([(driver._world(RUN_ID, 0), "some-id")], 1)):
            connection = mock.MagicMock()
            connection.execute.return_value.fetchall.return_value = rows
            connection.execute.return_value.fetchone.return_value = (existing,)
            with self.subTest(rows=rows, existing=existing), \
                 mock.patch.object(driver, "_marker", return_value=(32, "head")), \
                 mock.patch.object(driver, "_server_info", return_value=("19.0", "head", 1)), \
                 mock.patch.object(driver.psycopg, "connect") as connect, \
                 mock.patch.object(driver, "AgentConversationService") as service:
                connect.return_value.__enter__.return_value = connection
                with self.assertRaisesRegex(SystemExit, "untouched synthetic starting fixture"):
                    driver._conversation_run(SAFE_DSN, RUN_ID, 1, 1)
                service.assert_not_called()

    def test_contention_benchmark_rejects_dirty_fixture(self):
        connection = mock.MagicMock()
        connection.execute.return_value.fetchone.side_effect = [(1, "some-id"), (1, 1, 1)]
        with mock.patch.object(driver, "_marker", return_value=(32, "head")), \
             mock.patch.object(driver, "_server_info", return_value=("19.0", "head", 1)), \
             mock.patch.object(driver.psycopg, "connect") as connect, \
             mock.patch.object(driver, "AgentConversationService") as service:
            connect.return_value.__enter__.return_value = connection
            with self.assertRaisesRegex(SystemExit, "untouched synthetic starting fixture"):
                driver._contention_run(SAFE_DSN, RUN_ID, 1)
            service.assert_not_called()

    def test_contention_failure_retains_redacted_traceback(self):
        connection = mock.MagicMock()
        conversation_id = uuid4()
        connection.execute.return_value.fetchone.side_effect = [
            (1, conversation_id), (1, 1, 0), (1, 1),
        ]
        fake = mock.MagicMock()
        fake.get_world_pointer.return_value = SimpleNamespace(revision=1, active_conversation_id=conversation_id)
        fake.new_conversation.side_effect = RuntimeError("synthetic failure benchmark-only")
        output = io.StringIO()
        with mock.patch.object(driver, "_marker", return_value=(32, "head")), \
             mock.patch.object(driver, "_server_info", return_value=("19.0", "head", 1)), \
             mock.patch.object(driver.psycopg, "connect") as connect, \
             mock.patch.object(driver, "AgentConversationService", return_value=fake), redirect_stdout(output):
            connect.return_value.__enter__.return_value = connection
            self.assertEqual(driver._contention_run(SAFE_DSN, RUN_ID, 1), 1)
        self.assertIn("RuntimeError: synthetic failure ***", output.getvalue())
        self.assertIn("Traceback", output.getvalue())
        self.assertNotIn("benchmark-only", output.getvalue())


class RestoreAdaptationTests(unittest.TestCase):
    def test_only_expected_preamble_setting_is_removed(self):
        source = b"-- header\n" + TIMEOUT_SETTING + b"COPY data FROM stdin;\nrow\n\\.\n"
        self.assertEqual(adapt_synthetic_restore(source), source.replace(TIMEOUT_SETTING, b"", 1))

    def test_missing_duplicate_and_misplaced_setting_are_refused(self):
        for source in (b"-- no setting\n", TIMEOUT_SETTING * 2, b"x" * 4096 + TIMEOUT_SETTING):
            with self.subTest(size=len(source)), self.assertRaises(ValueError):
                adapt_synthetic_restore(source)

    def test_incomplete_failure_summary_does_not_claim_success(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "run-metadata.json").write_text('{"engine_only": false, "smoke": false}', encoding="utf-8")
            (root / "app-results.jsonl").write_text('{"event": "service_benchmark_failed"}\n', encoding="utf-8")
            report = summary._summarize(root)
            self.assertIn("failed app runs: 1", report)
            self.assertIn("APP-STATE service matrix complete (3 repeats at 1/8/32 clients): no", report)
            self.assertIn("Synthetic fixture restore parity complete: no", report)
            self.assertIn("inspect the originating harness for the tables it covered", report)
            self.assertIn("Conversation lifecycle matrix complete (3 repeats at 1/8/32 clients): no", report)
            self.assertIn("Shared-World contention matrix complete (3 repeats per engine): no", report)

    def test_conversation_matrix_requires_all_operation_samples(self):
        samples = []
        for major in ("16", "19"):
            for clients in (1, 8, 32):
                for repeat in (1, 2, 3):
                    samples.append({
                        "event": "conversation_benchmark", "server_version": f"{major}.0",
                        "clients": clients, "repeat": repeat, "iterations_per_client": 10,
                        "lifecycles": clients * 10, "errors": [],
                        "operations": {name: {"count": clients * 10, "p95_ms": 1.0}
                                       for name in ("read", "accept", "claim", "trace_start", "trace_incomplete", "interrupt")},
                    })
        self.assertTrue(summary._full_conversation_matrix(samples))
        del samples[0]["operations"]["claim"]
        self.assertFalse(summary._full_conversation_matrix(samples))

    def test_contention_matrix_requires_expected_outcomes_and_samples(self):
        samples = [{
            "event": "contention_benchmark", "server_version": f"{major}.0", "repeat": repeat,
            "clients": 2, "rounds": 10, "successes": 10, "expected_conflicts": 10, "errors": [],
            "operations": {kind: {"count": 10, "p95_ms": 1.0} for kind in ("success", "conflict")},
        } for major in (16, 19) for repeat in (1, 2, 3)]
        self.assertTrue(summary._full_contention_matrix(samples))
        samples[0]["expected_conflicts"] = 9
        self.assertFalse(summary._full_contention_matrix(samples))


if __name__ == "__main__":
    unittest.main()
