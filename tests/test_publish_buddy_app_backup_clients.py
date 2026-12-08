import json
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest


class BackupPublisherClientsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.log = self.root / 'docker.jsonl'
        docker = self.root / 'docker'
        docker.write_text('''#!/usr/bin/python3
import json, os, sys
a = sys.argv[1:]
with open(os.environ['MOCK_LOG'], 'a') as f: f.write(json.dumps(a) + "\\n")
if a[0] == 'login': sys.stdin.read()
elif a[:2] == ['image', 'inspect']:
 print(os.environ['BASE_IMAGE_ID'] + (' ' + os.environ['PREDECESSOR'] if 'revision' in a[3] else ''))
elif a[:2] == ['image', 'push']: print('tag digest: sha256:' + 'b' * 64)
elif a[0] == 'run' and '--entrypoint' in a:
 tool = a[a.index('--entrypoint') + 1]
 print(tool + ' (PostgreSQL) ' + os.environ['MOCK_REPORT_MAJOR'] + '.0 (Debian)')
''')
        docker.chmod(0o700)
        workflow = Path('.github/workflows/publish-buddy-app-backup.yml').read_text()
        self.script = textwrap.dedent(workflow.split('        run: |\n', 1)[1])
        self.env = dict(os.environ, PATH=str(self.root) + ':/usr/bin:/bin',
                        TMPDIR=str(self.root), MOCK_LOG=str(self.log),
                        PREDECESSOR='a' * 40, BASE_DIGEST='sha256:' + 'b' * 64,
                        BASE_IMAGE_ID='sha256:' + 'c' * 64, REGISTRY_TOKEN='synthetic',
                        GITHUB_REPOSITORY='example/buddy', GITHUB_ACTOR='example',
                        GITHUB_STEP_SUMMARY=str(self.root / 'summary'))

    def tearDown(self):
        self.temp.cleanup()

    def run_workflow(self, major, reported):
        self.log.unlink(missing_ok=True)
        env = dict(self.env, POSTGRES_MAJOR=major, MOCK_REPORT_MAJOR=reported)
        result = subprocess.run(['bash', '-c', self.script], env=env, capture_output=True, text=True)
        calls = [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []
        return result, calls

    def test_16_default_tag_and_19_separate_tag_are_built_and_checked(self):
        for major in ('16', '19'):
            with self.subTest(major=major):
                result, calls = self.run_workflow(major, major)
                self.assertEqual(0, result.returncode, result.stderr)
                build, = (x for x in calls if x[0] == 'build')
                self.assertIn('POSTGRES_CLIENT_MAJOR=' + major, build)
                self.assertTrue(any(x.startswith('POSTGRES_CLIENT_IMAGE=postgres') for x in build))
                tag = build[build.index('--tag') + 1]
                self.assertEqual(major == '19', tag.endswith('-pg19'))
                tools = [x[x.index('--entrypoint') + 1] for x in calls if '--entrypoint' in x]
                self.assertEqual(['pg_dump', 'pg_restore'], tools)
                self.assertEqual(1, sum(x[:2] == ['image', 'push'] for x in calls))

    def test_mismatched_client_and_unsupported_major_never_push(self):
        for major, reported in (('19', '16'), ('20', '20')):
            with self.subTest(major=major):
                result, calls = self.run_workflow(major, reported)
                self.assertNotEqual(0, result.returncode)
                self.assertFalse(any(x[:2] == ['image', 'push'] for x in calls))
                self.assertIn('does not match' if major == '19' else 'Unsupported', result.stderr)


if __name__ == '__main__':
    unittest.main()
