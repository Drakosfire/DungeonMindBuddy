import hashlib
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

from scripts.prepare_pg19_rollback_sql import Refusal, prepare


class RollbackConversionTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.archive = self.root / "archive.dump"
        self.archive.write_bytes(b"archive bytes")
        self.sha = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        self.output = self.root / "rollback.sql"
        self.tool = self.root / "pg_restore"
        self.tool.write_text(
            "#!/usr/bin/python3\n"
            "import os,sys,time\n"
            "if '--version' in sys.argv:\n"
            " print(os.environ.get('FAKE_VERSION', 'pg_restore (PostgreSQL) 19.0'))\n"
            " sys.exit(0)\n"
            "if sys.argv[1:] != ['--file=-']: sys.exit(9)\n"
            "sys.stdin.buffer.read()\n"
            "if os.environ.get('FAKE_FAIL'):\n"
            " print('archive error detail', file=sys.stderr)\n"
            " sys.exit(3)\n"
            "if os.environ.get('FAKE_SLEEP'): time.sleep(3)\n"
            "if os.environ.get('FAKE_ALTER'): open(os.environ['FAKE_ALTER'], 'wb').write(b'changed')\n"
            "if os.environ.get('FAKE_COLLISION'): open(os.environ['FAKE_COLLISION'], 'w').write('keep')\n"
            "sys.stdout.buffer.write(os.environ['FAKE_SQL'].encode())\n"
        )
        self.tool.chmod(0o700)
        self.env = patch.dict(os.environ, {
            "PATH": str(self.root),
            "FAKE_SQL": "-- header\nSET transaction_timeout = 0;\nSELECT 1;\n",
        }, clear=True)
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def convert(self, **kwargs):
        return prepare(self.archive, self.sha, self.output, timeout=1, **kwargs)

    def assert_clean(self):
        self.assertFalse(self.output.exists())
        self.assertEqual([], list(self.root.glob('.pg*')))

    def test_preserves_all_other_sql_and_publishes_private_output(self):
        sha = self.convert()
        content = b"-- header\nSELECT 1;\n"
        self.assertEqual(content, self.output.read_bytes())
        self.assertEqual(hashlib.sha256(content).hexdigest(), sha)
        self.assertEqual(0o600, stat.S_IMODE(self.output.stat().st_mode))
        self.assertEqual([], list(self.root.glob('.pg*')))

    def test_wrong_checksum_and_existing_output_refused(self):
        with self.assertRaisesRegex(Refusal, "SHA-256 mismatch"):
            prepare(self.archive, "0" * 64, self.output, timeout=1)
        self.assert_clean()
        self.output.write_text("leave me")
        with self.assertRaisesRegex(Refusal, "already exists"):
            self.convert()
        self.assertEqual("leave me", self.output.read_text())

    def test_rejects_wrong_client_and_archive_symlink(self):
        for version in ('pg_restore (PostgreSQL) 16.14', 'pg_restore (PostgreSQL) 190.0'):
            os.environ['FAKE_VERSION'] = version
            with self.assertRaisesRegex(Refusal, 'major version 19'):
                self.convert()
            self.assert_clean()
        os.environ['FAKE_VERSION'] = 'pg_restore (PostgreSQL) 19.0'
        link = self.root / 'link.dump'
        link.symlink_to(self.archive)
        with self.assertRaises(OSError):
            prepare(link, self.sha, self.output, timeout=1)
        self.assert_clean()

    def test_rejects_insecure_output_directory(self):
        self.root.chmod(0o755)
        with self.assertRaisesRegex(Refusal, 'private'):
            self.convert()
        self.assert_clean()

    def test_refuses_missing_duplicate_and_late_setting(self):
        for sql in ('SELECT 1;\n', 'SET transaction_timeout = 0;\n' * 2,
                    '--' + 'x' * 4096 + '\nSET transaction_timeout = 0;\n'):
            with self.subTest(sql=sql[:40]):
                os.environ['FAKE_SQL'] = sql
                with self.assertRaises(Refusal):
                    self.convert()
                self.assert_clean()

    def test_client_failure_and_timeout_leave_no_output(self):
        os.environ['FAKE_FAIL'] = '1'
        with self.assertRaisesRegex(Refusal, 'exit status 3: archive error detail'):
            self.convert()
        self.assert_clean()
        del os.environ['FAKE_FAIL']
        os.environ['FAKE_SLEEP'] = '1'
        import subprocess
        with self.assertRaises(subprocess.TimeoutExpired):
            self.convert()
        self.assert_clean()

    def test_changed_archive_and_publication_race_are_refused(self):
        os.environ['FAKE_ALTER'] = str(self.archive)
        with self.assertRaisesRegex(Refusal, 'archive changed'):
            self.convert()
        self.assert_clean()
        del os.environ['FAKE_ALTER']
        self.archive.write_bytes(b'archive bytes')
        os.environ['FAKE_COLLISION'] = str(self.output)
        with self.assertRaises(FileExistsError):
            self.convert()
        self.assertEqual('keep', self.output.read_text())
        self.assertEqual([], list(self.root.glob('.pg*')))


if __name__ == '__main__':
    unittest.main()
