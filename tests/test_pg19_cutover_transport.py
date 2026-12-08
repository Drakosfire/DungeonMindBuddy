import hashlib
import fcntl
from importlib.machinery import SourceFileLoader
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest


loader = SourceFileLoader('pg19_transport', 'deploy/production/deploy-buddy-pg19-cutover')
spec = importlib.util.spec_from_loader(loader.name, loader)
transport = importlib.util.module_from_spec(spec)
loader.exec_module(transport)


class Pg19TransportTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.root = self.base / 'buddy-deploy' / 'pg19-cutover'
        self.root.mkdir(mode=0o700, parents=True)
        self.root.parent.chmod(0o700)
        self.operator = b'print("synthetic operator")\n'
        self.pins = {
            'operator_sha256': hashlib.sha256(self.operator).hexdigest(),
            'source_container_id': '1' * 64,
            'target_container_id': '2' * 64,
            'serving_container_id': '3' * 64,
            'source_image_id': 'sha256:' + '4' * 64,
            'target_image_id': 'sha256:' + '5' * 64,
            'serving_image_id': 'sha256:' + '6' * 64,
            'backup_image_id': 'sha256:' + '7' * 64,
        }
        self.qualification = dict(self.pins, status='accepted', evidence_sha256='8' * 64)
        self.write_packet()

    def tearDown(self):
        self.temp.cleanup()

    def write_packet(self):
        qualification = json.dumps(self.qualification, sort_keys=True).encode()
        manifest = dict(self.pins, schema='buddy_pg19_cutover_v1',
                        qualification_sha256=hashlib.sha256(qualification).hexdigest())
        data = json.dumps(manifest, sort_keys=True).encode()
        for name, value in (('manifest.json', data), ('qualification.json', qualification),
                            ('operator.py', self.operator)):
            path = self.root / name
            path.write_bytes(value)
            path.chmod(0o600)
        return hashlib.sha256(data).hexdigest()

    def load(self, digest=None):
        if digest is None:
            digest = hashlib.sha256((self.root / 'manifest.json').read_bytes()).hexdigest()
        data, fd = transport.load_packet(self.root, digest, uid=os.geteuid())
        os.close(fd)
        return data

    def test_valid_packet_and_exact_digest(self):
        self.assertIn(b'buddy_pg19_cutover_v1', self.load())
        with self.assertRaisesRegex(ValueError, 'manifest digest differs'):
            self.load('0' * 64)

    def test_rejects_untrusted_links_modes_and_operator_tamper(self):
        operator = self.root / 'operator.py'
        operator.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'operator digest differs'):
            self.load()
        self.write_packet()
        operator.chmod(0o666)
        with self.assertRaisesRegex(ValueError, 'untrusted cutover file'):
            self.load()
        operator.chmod(0o600)
        hardlink = self.base / 'hardlink'
        os.link(operator, hardlink)
        with self.assertRaisesRegex(ValueError, 'untrusted cutover file'):
            self.load()
        hardlink.unlink()
        operator.unlink()
        operator.symlink_to(self.root / 'manifest.json')
        with self.assertRaisesRegex(ValueError, 'untrusted cutover file'):
            self.load()

    def test_rejects_unaccepted_or_different_qualification(self):
        for field, value in (('status', 'pending'), ('target_container_id', '9' * 64)):
            with self.subTest(field=field):
                original = self.qualification[field]
                self.qualification[field] = value
                self.write_packet()
                with self.assertRaisesRegex(ValueError, 'qualification does not accept'):
                    self.load()
                self.qualification[field] = original
        self.write_packet()
        (self.root / 'qualification.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'qualification digest differs'):
            self.load()

    def test_rejects_duplicate_keys_extra_fields_and_shared_identity(self):
        data = (self.root / 'manifest.json').read_bytes()
        duplicate = data[:-1] + b', "schema":"buddy_pg19_cutover_v1"}'
        with self.assertRaisesRegex(ValueError, 'duplicate manifest key'):
            transport.parse_manifest(duplicate)
        manifest = json.loads(data)
        manifest['arbitrary_path'] = '/tmp/untrusted'
        with self.assertRaisesRegex(ValueError, 'invalid cutover manifest'):
            transport.parse_manifest(json.dumps(manifest).encode())
        del manifest['arbitrary_path']
        manifest['target_container_id'] = manifest['source_container_id']
        with self.assertRaisesRegex(ValueError, 'identities must differ'):
            transport.parse_manifest(json.dumps(manifest).encode())

    def test_rejects_untrusted_parent_directory(self):
        self.root.chmod(0o777)
        with self.assertRaisesRegex(ValueError, 'untrusted cutover directory'):
            self.load()

    def test_requires_the_exact_inherited_lock_file(self):
        lock = self.base / 'lock'
        lock.write_text('')
        lock.chmod(0o600)
        other = self.base / 'other'
        other.write_text('')
        other.chmod(0o600)
        try:
            saved = os.dup(9)
        except OSError:
            saved = None
        raw = os.open(lock, os.O_RDWR)
        fd = fcntl.fcntl(raw, fcntl.F_DUPFD_CLOEXEC, 10)
        os.close(raw)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            os.dup2(fd, 9)
            transport.require_lock(lock, uid=os.geteuid())
            wrong = os.open(other, os.O_RDWR)
            try:
                os.dup2(wrong, 9)
                with self.assertRaisesRegex(ValueError, 'inherited deployment lock'):
                    transport.require_lock(lock, uid=os.geteuid())
            finally:
                os.close(wrong)
        finally:
            os.close(fd)
            if saved is None:
                os.close(9)
            else:
                os.dup2(saved, 9)
                os.close(saved)


class Pg19ActionsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.digest = 'a' * 64
        self.fingerprints = self.root / 'deploy/production/pg19-cutover-releases'
        self.fingerprints.mkdir(parents=True)
        (self.fingerprints / (self.digest + '.sha256')).write_text(self.digest + '\n')
        ssh = self.root / 'ssh'
        ssh.write_text('''#!/usr/bin/python3
import os,sys
open(os.environ['MOCK_SSH_LOG'], 'w').write(sys.argv[-1])
if os.environ.get('MOCK_BAD_RECEIPT') != '1':
 print('BUDDY_PG19_CUTOVER_COMPLETE ' + sys.argv[-1].split()[-1])
if os.environ.get('MOCK_SSH_FAIL') == '1': sys.exit(7)
''')
        ssh.chmod(0o700)
        workflow = Path('.github/workflows/deploy-buddy-pg19-cutover.yml').read_text()
        self.script = textwrap.dedent(workflow.split('        run: |\n', 1)[1])
        self.env = dict(os.environ, PATH=str(self.root) + ':/usr/bin:/bin', TMPDIR=str(self.root),
                        MANIFEST=self.digest, DEPLOY_HOST='synthetic.example',
                        DEPLOY_KEY='synthetic', KNOWN_HOSTS='synthetic',
                        MOCK_SSH_LOG=str(self.root / 'ssh.log'))

    def tearDown(self):
        self.temp.cleanup()

    def run_workflow(self, **overrides):
        return subprocess.run(['bash', '-c', self.script], cwd=self.root,
                              env=dict(self.env, **overrides), capture_output=True, text=True)

    def test_dispatches_only_the_digest_and_requires_completion_receipt(self):
        result = self.run_workflow()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual('pg19-cutover ' + self.digest, (self.root / 'ssh.log').read_text())
        self.assertNotEqual(0, self.run_workflow(MOCK_BAD_RECEIPT='1').returncode)
        self.assertNotEqual(0, self.run_workflow(MOCK_SSH_FAIL='1').returncode)

    def test_invalid_or_unreviewed_fingerprint_never_connects(self):
        self.assertNotEqual(0, self.run_workflow(MANIFEST='../../bad').returncode)
        self.assertFalse((self.root / 'ssh.log').exists())
        (self.fingerprints / (self.digest + '.sha256')).write_text('incorrect\n')
        self.assertNotEqual(0, self.run_workflow().returncode)
        self.assertFalse((self.root / 'ssh.log').exists())

    def test_symlinked_fingerprint_directory_never_connects(self):
        actual = self.fingerprints.with_name('real-fingerprints')
        self.fingerprints.rename(actual)
        self.fingerprints.symlink_to(actual, target_is_directory=True)
        self.assertNotEqual(0, self.run_workflow().returncode)
        self.assertFalse((self.root / 'ssh.log').exists())


if __name__ == '__main__':
    unittest.main()
