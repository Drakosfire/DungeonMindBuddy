import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import Mock


class AppFenceBackupClientsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        program = Path('deploy/production/app-fence-program')
        for name in ('operator.py', 'dogfood_engine_transport.py'):
            shutil.copyfile(program / name, self.root / name)
        (self.root / 'release.json').write_text(json.dumps({
            'app_fence_protocol': 'buddy_app_fence_packet_v2',
            'source_schema': '20261202_0226',
            'target_schema': '20261205_0227',
            'backup_tool': 'sha256:' + 'a' * 64,
        }))
        sys.path.insert(0, str(self.root))
        spec = importlib.util.spec_from_file_location('test_fence_operator', self.root / 'operator.py')
        self.operator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.operator)
        self.operator.child = Mock()

    def tearDown(self):
        sys.path.remove(str(self.root))
        sys.modules.pop('dogfood_engine_transport', None)
        self.temp.cleanup()

    def report(self, dump, restore):
        self.operator.child.return_value = json.dumps({'pg_dump': dump, 'pg_restore': restore})

    def test_matching_client_majors_use_network_free_backup_image(self):
        for server, version in (('160014', '16.16'), ('190000', '19.0')):
            with self.subTest(server=server):
                self.report('pg_dump (PostgreSQL) ' + version + ' (Debian)',
                            'pg_restore (PostgreSQL) ' + version + ' (Debian)')
                result = self.operator.verify_backup_clients(server)
                self.assertEqual(2, len(result))
                args, kwargs = self.operator.child.call_args
                self.assertEqual(('sha256:' + 'a' * 64, {}), args)
                self.assertEqual('none', kwargs['network'])
                compile(kwargs['code'], '<backup-client-probe>', 'exec')

    def test_mismatched_malformed_and_missing_versions_refuse(self):
        for report in (
            {'pg_dump': 'pg_dump (PostgreSQL) 16.16', 'pg_restore': 'pg_restore (PostgreSQL) 19.0'},
            {'pg_dump': 'pg_dump (PostgreSQL) 190.0', 'pg_restore': 'pg_restore (PostgreSQL) 19.0'},
            {'pg_dump': 'pg_dump (PostgreSQL) 19.0'},
            {'pg_dump': None, 'pg_restore': 'pg_restore (PostgreSQL) 19.0'},
        ):
            with self.subTest(report=report):
                self.operator.child.return_value = json.dumps(report)
                with self.assertRaises(AssertionError):
                    self.operator.verify_backup_clients('190000')

    def test_invalid_server_version_and_probe_failure_refuse(self):
        with self.assertRaisesRegex(AssertionError, 'server version'):
            self.operator.verify_backup_clients('19')
        self.operator.child.assert_not_called()
        self.operator.child.side_effect = RuntimeError('isolated operation failed')
        with self.assertRaisesRegex(RuntimeError, 'isolated operation failed'):
            self.operator.verify_backup_clients('190000')


if __name__ == '__main__':
    unittest.main()
