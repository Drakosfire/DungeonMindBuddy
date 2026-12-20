"""Focused App-fence transport trust, pins, lock and receipt boundary checks."""
import hashlib
from io import BytesIO
from importlib.machinery import SourceFileLoader
import importlib.util
import json
import os
from pathlib import Path
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / 'deploy/production/deploy-buddy-app-fence'
REV, OLD, REC = 'a' * 40, 'b' * 40, 'c' * 40
IMAGE, OLD_IMAGE, REC_IMAGE = ('sha256:' + letter * 64 for letter in 'abc')
REGISTRY = 'sha256:' + 'd' * 64


@pytest.fixture
def helper():
    loader = SourceFileLoader('app_fence_transport', str(HELPER))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


@pytest.fixture
def packet(tmp_path, helper):
    root = tmp_path / 'policy'
    directory = root / 'app-fence-packets' / REV
    directory.mkdir(parents=True)
    for folder in [root, directory.parent, directory]:
        folder.chmod(0o700)
    release = {'candidate_source': REV, 'candidate_image': IMAGE, 'old_source': OLD,
               'old_image': OLD_IMAGE, 'recovery_source': REC, 'recovery_image': REC_IMAGE}
    qualification = dict(status='accepted', evidence_sha256='e' * 64,
                         candidate_revision=REV, candidate_id=IMAGE,
                         recovery_revision=REC, recovery_id=REC_IMAGE,
                         source_schema='20261125_0211', target_schema='20261125_0212')
    for name, value in [('operator.py', b'# approved operator\n'),
                        ('dogfood_engine_transport.py', b'# approved transport\n'),
                        ('release.json', json.dumps(release).encode()),
                        ('qualification.json', json.dumps(qualification).encode())]:
        (directory / name).write_bytes(value)
        (directory / name).chmod(0o600)
    manifest = dict(schema='buddy_app_fence_packet_v1', candidate_revision=REV,
                    registry_digest=REGISTRY, candidate_id=IMAGE,
                    rollback_revision=OLD, rollback_id=OLD_IMAGE,
                    recovery_revision=REC, recovery_id=REC_IMAGE,
                    source_schema='20261125_0211', target_schema='20261125_0212',
                    guest_build='review=0;graph=1;build=1;plan=1', files={})
    def seal():
        manifest['files'] = {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
                             for name in helper.FILES}
        data = json.dumps(manifest).encode()
        (directory / 'manifest.json').write_bytes(data)
        (directory / 'manifest.json').chmod(0o600)
        return [REV, REGISTRY, IMAGE, OLD, OLD_IMAGE, hashlib.sha256(data).hexdigest()]
    return root, directory, manifest, seal


def test_exact_qualified_packet_is_loaded(helper, packet):
    root, directory, manifest, seal = packet
    args = seal()
    actual, loaded = helper.load_packet(args, root=root, uid=os.getuid())
    assert actual == directory and loaded == manifest


@pytest.mark.parametrize('change', ['candidate', 'rollback', 'qualification', 'schema', 'backward_schema', 'old_recovery', 'extra', 'files', 'duplicate'])
def test_resealed_wrong_contract_is_refused(helper, packet, change):
    root, directory, manifest, seal = packet
    if change == 'candidate':
        p = directory / 'release.json'
        p.write_text(json.dumps(json.loads(p.read_text()) | {'candidate_image': OLD_IMAGE}))
    elif change == 'rollback':
        manifest['rollback_id'] = REC_IMAGE
    elif change == 'qualification':
        p = directory / 'qualification.json'
        p.write_text(json.dumps(json.loads(p.read_text()) | {'recovery_id': OLD_IMAGE}))
    elif change == 'schema':
        manifest['target_schema'] = manifest['source_schema']
    elif change == 'backward_schema':
        manifest['target_schema'] = '20261125_0210'
    elif change == 'old_recovery':
        manifest['recovery_id'], manifest['recovery_revision'] = OLD_IMAGE, OLD
    elif change == 'extra':
        manifest['command'] = 'unapproved command'
    args = seal()
    if change == 'files':
        manifest['files']['../../outside.py'] = 'e' * 64
        data = json.dumps(manifest).encode()
        (directory / 'manifest.json').write_bytes(data)
        args[-1] = hashlib.sha256(data).hexdigest()
    elif change == 'duplicate':
        data = (directory / 'manifest.json').read_bytes()
        data = b'{"schema":"buddy_app_fence_packet_v1",' + data[1:]
        (directory / 'manifest.json').write_bytes(data)
        args[-1] = hashlib.sha256(data).hexdigest()
    with pytest.raises(ValueError):
        helper.load_packet(args, root=root, uid=os.getuid())


@pytest.mark.parametrize('change', ['tamper', 'symlink', 'writable_file', 'writable_dir', 'owner', 'manifest_hash', 'unsealed_code', 'cache_directory'])
def test_untrusted_packet_cannot_be_loaded(helper, packet, change):
    root, directory, manifest, seal = packet
    args = seal()
    uid = os.getuid()
    if change == 'tamper':
        (directory / 'operator.py').write_text('# changed after approval\n')
    elif change == 'symlink':
        p = directory / 'operator.py'
        data = p.read_bytes()
        p.unlink()
        target = root / 'outside.py'
        target.write_bytes(data)
        p.symlink_to(target)
    elif change == 'writable_file':
        (directory / 'operator.py').chmod(0o666)
    elif change == 'writable_dir':
        directory.chmod(0o777)
    elif change == 'owner':
        uid += 1
    elif change == 'unsealed_code':
        (directory / 'sitecustomize.py').write_text('# not reviewed\n')
        (directory / 'sitecustomize.py').chmod(0o600)
    elif change == 'cache_directory':
        (directory / '__pycache__').mkdir(mode=0o700)
    else:
        args[-1] = '0' * 64
    expected = {'tamper': 'packet file digest differs', 'manifest_hash': 'packet digest differs',
                'symlink': 'untrusted packet path', 'writable_file': 'untrusted packet path',
                'writable_dir': 'untrusted packet path', 'owner': 'untrusted packet path', 'unsealed_code': 'unsealed packet code',
                'cache_directory': 'unexpected packet file type'}
    with pytest.raises(ValueError, match=expected[change]):
        helper.load_packet(args, root=root, uid=uid)


@pytest.mark.parametrize('mode', ['valid', 'wrong_fd', 'missing_marker', 'contended'])
def test_inherited_lock_is_real_and_remains_held(tmp_path, mode):
    lock = tmp_path / 'lock'
    lock.touch()
    code = '''
import fcntl,os,sys
from pathlib import Path
from importlib.machinery import SourceFileLoader
import importlib.util
loader=SourceFileLoader('fence',sys.argv[1]);spec=importlib.util.spec_from_loader(loader.name,loader)
m=importlib.util.module_from_spec(spec);loader.exec_module(m)
m.LOCK=Path(sys.argv[2]);mode=sys.argv[3]
fd=os.open(str(m.LOCK)+('.wrong' if mode=='wrong_fd' else ''),os.O_RDWR|os.O_CREAT,0o600)
os.dup2(fd,9)
if mode!='missing_marker':os.environ['BUDDY_DEPLOY_LOCK_HELD']='1'
if mode=='contended':
 other=os.open(m.LOCK,os.O_RDWR);fcntl.flock(other,fcntl.LOCK_EX|fcntl.LOCK_NB)
try:m.require_lock()
except (ValueError,BlockingIOError):
 assert mode!='valid';print('refused')
else:
 assert mode=='valid'
 other=os.open(m.LOCK,os.O_RDWR)
 try:fcntl.flock(other,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError:print('held')
 else:raise AssertionError('deployment lock was not held')
'''
    result = subprocess.run([os.sys.executable, '-c', code, str(HELPER), str(lock), mode],
                            text=True, capture_output=True, timeout=10)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == ('held' if mode == 'valid' else 'refused')


@pytest.mark.parametrize('failure', [None, 'retention', 'stale', 'bad_image', 'prepare', 'apply', 'tamper_prepare', 'tamper_apply', 'wrong_live'])
def test_deploy_receipts_follow_real_phase_results(helper, packet, monkeypatch, capsys, failure):
    root, directory, manifest, seal = packet
    args = seal()
    real_load = helper.load_packet
    monkeypatch.setattr(helper, 'CONFIG_ROOT', root)
    monkeypatch.setattr(helper, 'load_packet', lambda values: real_load(values, root=root, uid=os.getuid()))
    monkeypatch.setattr(helper, 'require_lock', lambda: None)
    monkeypatch.setattr(helper, 'require_pull_capacity', lambda: None)
    retained = []
    def retention(value):
        retained.append(value['candidate_id'])
        if failure == 'retention':
            raise RuntimeError('cleanup failed')
    monkeypatch.setattr(helper, 'run_shared_retention', retention)
    identities = iter([f'{OLD} {OLD_IMAGE} healthy', f'{OLD} {OLD_IMAGE} healthy',
                       f'{REV} {IMAGE} healthy' if failure != 'wrong_live' else f'{OLD} {OLD_IMAGE} healthy'])
    monkeypatch.setattr(helper, 'identity', lambda: 'stale' if failure == 'stale' else next(identities))
    calls = []
    def run(argv):
        calls.append(argv)
        if 'inspect' in argv:
            return json.dumps({'Id': OLD_IMAGE if failure == 'bad_image' else IMAGE, 'Os': 'linux', 'Architecture': 'amd64', 'Config': {'Labels': {
                'org.opencontainers.image.revision': REV, 'org.dungeonmindbuddy.serving-parent': OLD,
                'org.dungeonmindbuddy.guest-build': manifest['guest_build']}}})
        return ''
    monkeypatch.setattr(helper, 'run', run)
    phases = []
    def operator(argv, **kwargs):
        assert argv[:-1] == ['/usr/bin/python3', '-E', '-s', '-B', str(directory / 'operator.py')]
        assert kwargs == {'check': True, 'env': helper.ENV, 'pass_fds': (9,)}
        phases.append(argv[-1])
        if failure == 'tamper_' + argv[-1]:
            (directory / 'operator.py').write_text('# changed by phase\n')
        if argv[-1] == failure:
            raise subprocess.CalledProcessError(1, argv)
    monkeypatch.setattr(helper.subprocess, 'run', operator)
    if failure not in (None, 'retention'):
        with pytest.raises((ValueError, subprocess.CalledProcessError)):
            helper.deploy(args)
    else:
        helper.deploy(args)
    output = capsys.readouterr().out
    assert ('BUDDY_LIVE' in output) is (failure in (None, 'retention'))
    assert (root / 'serving').exists() is (failure in (None, 'retention'))
    assert ('BUDDY_STAGED' in output) is (failure not in {'stale', 'bad_image', 'prepare', 'tamper_prepare'})
    if failure == 'stale':
        assert not calls and not phases
    elif failure == 'bad_image':
        assert calls and not phases
    else:
        assert phases == (['prepare'] if failure in {'prepare', 'tamper_prepare'} else ['prepare', 'apply'])
    if failure in (None, 'retention'):
        assert f'BUDDY_STAGED {REV} {IMAGE} {REGISTRY}' in output
        assert (root / 'serving').read_text() == f'BUDDY_LIVE {REV} {IMAGE}\n'
        assert retained == [IMAGE]
        assert ('BUDDY_IMAGE_RETENTION incomplete RuntimeError' in output) is (failure == 'retention')
    else:
        assert retained == []


def test_shared_retention_uses_inherited_lock_and_packet_pins(helper, monkeypatch):
    trusted = []
    calls = []
    monkeypatch.setattr(helper, 'trusted', lambda path: trusted.append(path))
    monkeypatch.setattr(helper.subprocess, 'run', lambda argv, **kw: calls.append((argv, kw)))
    helper.run_shared_retention({'candidate_revision': REV, 'candidate_id': IMAGE, 'rollback_id': OLD_IMAGE})
    assert trusted == [Path('/usr/local/sbin/buddy-image-retention')]
    assert calls == [(['/usr/local/sbin/buddy-image-retention', REV, IMAGE, OLD_IMAGE, '--prune-images'],
                      {'check': True, 'env': helper.ENV, 'pass_fds': (9,)})]


def test_pinned_helper_installer_refuses_bad_bundle_and_recovers_partial_install(tmp_path):
    source = tmp_path / 'source'
    dest = tmp_path / 'sbin'
    binary = tmp_path / 'bin'
    source.mkdir(); dest.mkdir(); binary.mkdir()
    names = ('buddy-image-retention', 'stage-buddy-release', 'deploy-buddy-app-fence',
             'activate-buddy-release', 'deploy-buddy-release')
    for name in names:
        (source / name).write_text('new ' + name)
        (dest / name).write_text('old ' + name)
        (dest / name).chmod(0o644)
    new = [hashlib.sha256((source / name).read_bytes()).hexdigest() for name in names]
    old = [hashlib.sha256((dest / name).read_bytes()).hexdigest() for name in names]
    installer = (ROOT / 'deploy/production/install-buddy-helpers').read_text()
    installer = installer.replace('/usr/local/sbin', str(dest)).replace(
        '/run/lock/buddy-production-deploy.lock', str(tmp_path / 'lock')).replace(
        '$EUID == 0', '1 == 1').replace('"$owner" == 0', '"$owner" == "$(id -u)"').replace(
        '"$lock_owner" == 0', '"$lock_owner" == "$(id -u)"').replace(
        'opened.st_uid != 0', 'opened.st_uid != os.getuid()').replace(
        'install -o root -g root -m 0755', 'install -m 0755').replace(
        'export PATH=/usr/sbin:/usr/bin:/sbin:/bin', 'export PATH="$TEST_BIN:$PATH"')
    script = tmp_path / 'installer'
    script.write_text(installer)
    mv = binary / 'mv'
    mv.write_text('#!/bin/bash\nif [[ ${FAIL_ONCE:-0} == 1 && "$*" == *stage-buddy-release* && ! -e "$FAIL_MARKER" ]]; then touch "$FAIL_MARKER"; exit 1; fi\nexec /usr/bin/mv "$@"\n')
    mv.chmod(0o755)
    for name in ('sitecustomize.py', 'fcntl.py'):
        (binary / name).write_text(f"from pathlib import Path\nPath({str(tmp_path / 'injected')!r}).touch()\n")
    env = dict(os.environ, TEST_BIN=str(binary), FAIL_MARKER=str(tmp_path / 'failed'), PYTHONPATH=str(binary))
    protected = tmp_path / 'protected'
    protected.write_text('do not truncate')
    (tmp_path / 'lock').symlink_to(protected)
    result = subprocess.run(['bash', str(script), str(source), *new, *old], env=env, capture_output=True, text=True)
    assert result.returncode != 0 and protected.read_text() == 'do not truncate'
    assert [hashlib.sha256((dest / name).read_bytes()).hexdigest() for name in names] == old
    (tmp_path / 'lock').unlink()
    foreign = tmp_path / 'foreign-installer'
    foreign.write_text(installer.replace('opened.st_uid != os.getuid()', 'opened.st_uid != os.getuid() + 1'))
    result = subprocess.run(['bash', str(foreign), str(source), *new, *old], env=env, capture_output=True, text=True)
    assert result.returncode != 0 and 'untrusted deployment lock' in result.stderr
    assert [hashlib.sha256((dest / name).read_bytes()).hexdigest() for name in names] == old
    bad = new.copy(); bad[2] = '0' * 64
    result = subprocess.run(['bash', str(script), str(source), *bad, *old], env=env, capture_output=True, text=True)
    assert result.returncode != 0 and 'new hash mismatch' in result.stderr
    assert [hashlib.sha256((dest / name).read_bytes()).hexdigest() for name in names] == old
    result = subprocess.run(['bash', str(script), str(source), *new, *old], env=env | {'FAIL_ONCE': '1'}, capture_output=True, text=True)
    assert result.returncode != 0
    assert hashlib.sha256((dest / names[0]).read_bytes()).hexdigest() == new[0]
    result = subprocess.run(['bash', str(script), str(source), *new, *old], env=env, cwd=binary, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert not (tmp_path / 'injected').exists()
    assert [hashlib.sha256((dest / name).read_bytes()).hexdigest() for name in names] == new


def test_documented_retry_refuses_symlink_and_foreign_lock(tmp_path):
    runbook = (ROOT / 'Docs/Runbooks/RUNBOOK-buddy-actions-cutover.md').read_text()
    source = runbook.split('sudo /usr/bin/python3 -I - "${fence_pins[@]}" <<\'EOF\'\n', 1)[1].split('\nEOF', 1)[0]
    lock = tmp_path / 'lock'
    source = source.replace('/run/lock/buddy-production-deploy.lock', str(lock))
    protected = tmp_path / 'protected'
    protected.write_text('do not truncate')
    lock.symlink_to(protected)
    result = subprocess.run([os.sys.executable, '-c', source], capture_output=True, text=True)
    assert result.returncode != 0 and protected.read_text() == 'do not truncate'
    lock.unlink()
    source = source.replace('opened.st_uid != 0', 'opened.st_uid != os.getuid() + 1')
    result = subprocess.run([os.sys.executable, '-c', source], capture_output=True, text=True)
    assert result.returncode != 0 and 'Untrusted Buddy deployment lock' in result.stderr


@pytest.mark.parametrize('failure', [None, 'restore', 'auth', 'packet'])
def test_v2_qualification_gates_shared_retention(helper, packet, monkeypatch, capsys, failure):
    root, directory, manifest, seal = packet
    args = seal()
    manifest = dict(manifest, schema=helper.REUSABLE_SCHEMA)
    monkeypatch.setattr(helper, 'CONFIG_ROOT', root)
    monkeypatch.setattr(helper, 'require_lock', lambda: None)
    identities = iter([f'{OLD} {OLD_IMAGE} healthy', f'{OLD} {OLD_IMAGE} healthy', f'{REV} {IMAGE} healthy'])
    monkeypatch.setattr(helper, 'identity', lambda: next(identities))
    monkeypatch.setattr(helper, 'load_packet', lambda values: (directory, manifest))
    monkeypatch.setattr(helper, 'pull_backup_tool', lambda value: None)
    monkeypatch.setattr(helper, 'pull_if_needed', lambda ref, image_id: None)
    image = {'Id': IMAGE, 'Os': 'linux', 'Architecture': 'amd64', 'Config': {'Labels': {
        'org.opencontainers.image.revision': REV, 'org.dungeonmindbuddy.serving-parent': OLD,
        'org.dungeonmindbuddy.guest-build': manifest['guest_build']}}}
    monkeypatch.setattr(helper, 'run', lambda argv: json.dumps(image) if 'inspect' in argv else '')
    monkeypatch.setattr(helper.subprocess, 'run', lambda *args, **kwargs: None)
    events = []
    def qualify(_directory, _manifest):
        events.append('qualify')
        if failure:
            raise ValueError(failure)
    monkeypatch.setattr(helper, 'release_storage_cleanup', qualify)
    monkeypatch.setattr(helper, 'run_shared_retention', lambda value: events.append('retain'))
    helper.deploy(args)
    output = capsys.readouterr().out
    assert (root / 'serving').read_text() == f'BUDDY_LIVE {REV} {IMAGE}\n'
    assert events == (['qualify', 'retain'] if failure is None else ['qualify'])
    assert ('BUDDY_IMAGE_RETENTION skipped' in output) is (failure is not None)


@pytest.mark.parametrize('failure', [None, 'identity', 'qualification'])
def test_retry_shared_retention_rechecks_sealed_candidate_and_qualification(helper, packet, monkeypatch, capsys, failure):
    _, directory, manifest, seal = packet
    args = seal()
    manifest = dict(manifest, schema=helper.REUSABLE_SCHEMA)
    events = []
    monkeypatch.setattr(helper, 'require_lock', lambda: events.append('lock'))
    monkeypatch.setattr(helper, 'load_packet', lambda values: (directory, manifest))
    monkeypatch.setattr(helper, 'identity', lambda: 'stale' if failure == 'identity' else f'{REV} {IMAGE} healthy')
    def cleanup(_directory, _manifest):
        events.append('cleanup')
        if failure == 'qualification':
            raise ValueError('unqualified')
    monkeypatch.setattr(helper, 'release_storage_cleanup', cleanup)
    monkeypatch.setattr(helper, 'run_shared_retention', lambda value: events.append('retain'))
    if failure:
        with pytest.raises(ValueError):
            helper.retry_shared_retention(args)
        assert 'retain' not in events
    else:
        helper.retry_shared_retention(args)
        assert events == ['lock', 'cleanup', 'retain']
        assert f'BUDDY_IMAGE_RETENTION_RETRIED {REV} {IMAGE}' in capsys.readouterr().out


def test_dispatcher_accepts_only_fixed_fence_grammar(tmp_path):
    entry = tmp_path / 'entry'
    stub = tmp_path / 'fence'
    stub.write_text('#!/bin/bash\nprintf "%s\\n" "$BUDDY_DEPLOY_LOCK_HELD" "$@"\ncat\n')
    stub.chmod(0o755)
    entry.write_text((ROOT / 'deploy/production/deploy-buddy-release').read_text()
                     .replace('/run/lock/buddy-production-deploy.lock', str(tmp_path / 'lock'))
                     .replace('/usr/local/sbin/deploy-buddy-app-fence', str(stub)))
    good = f'app-fence {REV} {REGISTRY} {IMAGE} {OLD} {OLD_IMAGE} ' + 'e' * 64
    data = '{"manifest.json":"example"}'
    result = subprocess.run(['bash', str(entry), good], input=data,
                            text=True, capture_output=True, timeout=10)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == ['1', REV, REGISTRY, IMAGE, OLD, OLD_IMAGE, 'e' * 64, data]
    for bad in [good + ' extra', good + '\n', good.replace(REV, '../operator', 1), good.replace('app-fence', 'app-fence;false', 1)]:
        result = subprocess.run(['bash', str(entry), bad], text=True, capture_output=True, timeout=10)
        assert result.returncode != 0 and not result.stdout


def test_workflow_uses_same_queue_and_pinned_receipts():
    import yaml
    workflow = yaml.load((ROOT / '.github/workflows/deploy-buddy-app-fence.yml').read_text(), Loader=yaml.BaseLoader)
    ordinary = yaml.load((ROOT / '.github/workflows/deploy-buddy.yml').read_text(), Loader=yaml.BaseLoader)
    assert workflow['permissions'] == {'contents': 'read'}
    assert workflow['concurrency'] == ordinary['concurrency']
    job = workflow['jobs']['deploy']
    assert job['environment'] == 'buddy-production' and job['if'] == "github.ref == 'refs/heads/main'"
    run = job['steps'][1]['run']
    for script in (ordinary['jobs']['deploy']['steps'][0]['run'], run):
        assert script.count('ssh -') == 1
        assert '-o ConnectionAttempts=2 -o ConnectTimeout=15' in script
        assert '-o StrictHostKeyChecking=yes' in script
        subprocess.run(['bash', '-n'], input=script, text=True, check=True)
    assert 'persist-credentials' in job['steps'][0]['with']
    assert 'app-fence-releases' in run and '< "$ssh_dir/release.json"' in run
    assert 'ssh -n' not in run
    assert 'secrets[format(' in job['steps'][1]['env']['RELEASE_DATA']
    assert 'unset RELEASE_DATA' in run
    assert '${{ inputs.' not in run
    assert 'BUDDY_STAGED $REVISION $CANDIDATE_ID $REGISTRY_DIGEST' in run
    assert 'BUDDY_LIVE $REVISION $CANDIDATE_ID' in run
    assert 'BUDDY_IMAGE_RETENTION_COMPLETE $REVISION $CANDIDATE_ID' in run
    assert 'Buddy is live, but image retention did not complete' in run
    assert 'check_public /api/auth/current-user 401' in job['steps'][2]['run']


def test_ordinary_image_dispatch_keeps_existing_protocol(tmp_path):
    entry = tmp_path / 'entry'
    docker = tmp_path / 'docker'
    docker.write_text(f'#!/bin/bash\nprintf "%s\\n" "{OLD} {OLD_IMAGE} healthy"\n')
    docker.chmod(0o755)
    stage = tmp_path / 'stage'
    stage.write_text('#!/bin/bash\nprintf "normal-stage %s\\n" "$*"\n')
    stage.chmod(0o755)
    activate = tmp_path / 'activate'
    activate.write_text('#!/bin/bash\nprintf "normal-live %s\\n" "$*"\n')
    activate.chmod(0o755)
    source = (ROOT / 'deploy/production/deploy-buddy-release').read_text()
    source = source.replace('export PATH=/usr/sbin:/usr/bin:/sbin:/bin', f'export PATH={tmp_path}:/usr/bin:/bin')
    source = source.replace('/run/lock/buddy-production-deploy.lock', str(tmp_path / 'lock'))
    source = source.replace('/usr/local/sbin/stage-buddy-release', str(stage))
    source = source.replace('/usr/local/sbin/activate-buddy-release', str(activate))
    entry.write_text(source)
    request = f'{REV} {REGISTRY} {IMAGE} {OLD} {OLD_IMAGE} default'
    result = subprocess.run(['bash', str(entry), request], text=True, capture_output=True, timeout=10)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [f'normal-stage {request}', f'normal-live {REV}']


@pytest.mark.parametrize('operation,timeout', [('pull', 600), ('inspect', 30)])
def test_docker_failure_preserves_diagnostics_and_bounds(helper, monkeypatch, capsys, operation, timeout):
    def fail(argv, **kwargs):
        assert kwargs['timeout'] == timeout and kwargs['env'] == helper.ENV
        raise subprocess.CalledProcessError(1, argv, stderr='Docker operation was denied')
    monkeypatch.setattr(helper.subprocess, 'run', fail)
    with pytest.raises(subprocess.CalledProcessError):
        helper.run(['/usr/bin/docker', operation])
    assert 'Docker operation was denied' in capsys.readouterr().err


@pytest.mark.parametrize('change', [None, 'script', 'invalid_digest', 'policy', 'oversize', 'tampered_release'])
def test_authenticated_release_staging(helper, packet, change):
    root, directory, manifest, seal = packet
    if change == 'policy':
        path = directory / 'release.json'
        release = json.loads(path.read_text())
        path.write_text(json.dumps(release | {'backup_tool': 'untrusted-image'}))
    args = seal()
    program = root / 'app-fence-programs' / manifest['files']['operator.py']
    program.mkdir(parents=True)
    program.chmod(0o700)
    program.parent.chmod(0o700)
    for name in helper.PROGRAMS:
        (program / name).write_bytes((directory / name).read_bytes())
        (program / name).chmod(0o600)
        (directory / name).unlink()
    policy = program / 'policy.json'
    policy.write_text('{}')
    policy.chmod(0o600)
    data = {name: (directory / name).read_text() for name in helper.DATA_FILES}
    for name in data:
        (directory / name).unlink()
    directory.rmdir()
    if change == 'script':
        data['operator.py'] = 'assert False'
    elif change == 'invalid_digest':
        args[-1] = 'f' * 64
    elif change == 'tampered_release':
        data['release.json'] += ' '
    elif change == 'oversize':
        data['release.json'] += ' ' * helper.MAX_REQUEST_BYTES

    request = json.dumps(data).encode()
    if change:
        message = {
            'script': 'three reviewed JSON files',
            'invalid_digest': 'submitted manifest digest differs',
            'policy': 'installed program policy',
            'oversize': 'exceeds bounds',
            'tampered_release': 'packet file digest differs',
        }[change]
        with pytest.raises(ValueError, match=message):
            helper.stage_release_data(args, request, root=root, uid=os.getuid())
        assert not directory.exists()
        return

    helper.stage_release_data(args, request, root=root, uid=os.getuid())
    assert helper.load_packet(args, root=root, uid=os.getuid()) == (directory, manifest)
    journal = directory / 'journal.json'
    journal.write_text('{"phase":"drained"}')
    journal.chmod(0o600)
    helper.stage_release_data(args, request, root=root, uid=os.getuid())
    assert journal.read_text() == '{"phase":"drained"}'


def test_request_read_returns_at_most_one_byte_beyond_limit(helper):
    stream = BytesIO(b'a' * (helper.MAX_REQUEST_BYTES + 100))
    assert len(helper.read_request(stream)) == helper.MAX_REQUEST_BYTES + 1

@pytest.mark.parametrize(('matches', 'automatic'), [(True, True), (False, True), (True, False)])
def test_workflow_checks_private_payload_against_reviewed_fingerprint(tmp_path, matches, automatic):
    import sys
    import yaml

    workflow = yaml.safe_load((ROOT / '.github/workflows/deploy-buddy-app-fence.yml').read_text())
    shell = workflow['jobs']['deploy']['steps'][1]['run']
    script = shell.split("<<'PYTHON'\n", 1)[1].split('\nPYTHON\n', 1)[0]
    manifest = '{"test":true}\n'
    digest = hashlib.sha256(manifest.encode()).hexdigest()
    directory = tmp_path / 'deploy/production/app-fence-releases'
    directory.mkdir(parents=True)
    (directory / f'{REV}.sha256').write_text((digest if matches else 'f' * 64) + '\n')
    private = tmp_path / 'release-data'
    private.write_text(json.dumps({
        'manifest.json': manifest,
        'release.json': json.dumps({
            'status': 'ACTIONS_PREFLIGHT_AND_FINAL_ARCHIVE_REQUIRED' if automatic else 'manual',
        }),
        'qualification.json': '{}\n',
    }))
    result = subprocess.run([sys.executable, '-', str(private)], input=script, text=True,
                            capture_output=True, cwd=tmp_path,
                            env={**os.environ, 'REVISION': REV, 'PACKET_DIGEST': digest},
                            timeout=10)
    assert (result.returncode == 0) is (matches and automatic)
    assert not result.stdout
    if not matches:
        assert 'does not match the reviewed manifest fingerprint' in result.stderr


@pytest.mark.parametrize("change", [None, "schema-pair", "backup", "policy", "recovery"])
def test_reusable_staging_binds_release_pins_to_the_fixed_operator(helper, packet, change):
    root, directory, manifest, seal = packet
    backup = "sha256:" + "7" * 64
    manifest.update(schema=helper.REUSABLE_SCHEMA, backup_registry_digest="sha256:" + "8" * 64,
                    backup_id=backup, recovery_id=IMAGE, recovery_revision=REV)
    fixed = {"app_fence_protocol": helper.REUSABLE_SCHEMA, "postgres_server_version": "160014"}
    release = dict(candidate_source=REV, candidate_image=IMAGE, old_source=OLD, old_image=OLD_IMAGE,
                   recovery_source=REV, recovery_image=IMAGE, backup_tool=backup,
                   source_schema=manifest["source_schema"], target_schema=manifest["target_schema"], **fixed)
    qualification_path = directory / "qualification.json"
    qualification = json.loads(qualification_path.read_text()) | {"recovery_id": IMAGE, "recovery_revision": REV}
    qualification_path.write_text(json.dumps(qualification))
    if change == "schema-pair":
        release["target_schema"] = "20261125_0213"
    elif change == "backup":
        release["backup_tool"] = "sha256:" + "9" * 64
    elif change == "policy":
        release["postgres_server_version"] = "160001"
    elif change == "recovery":
        manifest.update(recovery_id=REC_IMAGE, recovery_revision=REC)
    (directory / "release.json").write_text(json.dumps(release))
    args = seal()
    program = root / "app-fence-programs" / manifest["files"]["operator.py"]
    program.mkdir(parents=True, mode=0o700)
    program.parent.chmod(0o700)
    policy = program / "policy.json"
    policy.write_text(json.dumps(fixed))
    policy.chmod(0o600)
    for name in helper.PROGRAMS:
        (directory / name).rename(program / name)
    if change is None:
        loader = SourceFileLoader("packet_builder", str(HELPER.with_name("build_app_fence_packet.py")))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        builder = importlib.util.module_from_spec(spec)
        loader.exec_module(builder)
        pins = root / "pins.json"
        pins.write_text(json.dumps({name: value for name, value in manifest.items() if name != "files"}))
        output = root / "packaged"
        fingerprint = builder.build(pins, directory / "release.json", qualification_path, program, output)
        encoded = (output / "release-data.json").read_bytes()
        assert json.loads(encoded)["qualification.json"] == qualification_path.read_text()
        assert json.loads(encoded)["release.json"] == (directory / "release.json").read_text()
        assert (output / (REV + ".sha256")).read_text() == fingerprint + "\n"
        assert (output / "release-data.json").stat().st_mode & 0o777 == 0o600
        args[-1] = fingerprint

    request = {}
    for name in helper.DATA_FILES:
        data = directory / name
        request[name] = data.read_text()
        data.unlink()
    directory.rmdir()
    kwargs = {"root": root, "uid": os.getuid()}
    if change:
        encoded = json.dumps(request).encode()
        expected = {
            "schema-pair": "reusable operator release pin differs",
            "backup": "reusable operator release pin differs",
            "policy": "installed program policy",
            "recovery": "fixed recovery configuration",
        }[change]
        with pytest.raises(ValueError, match=expected):
            helper.stage_release_data(args, encoded, **kwargs)
        assert not directory.exists()
    else:
        helper.stage_release_data(args, encoded, **kwargs)
        assert helper.load_packet(args, **kwargs) == (directory, manifest)


@pytest.mark.parametrize("bad_pin", [None, "id", "purpose", "predecessor"])
def test_reusable_backup_is_pulled_only_by_digest_and_joined_to_exact_predecessor(helper, monkeypatch, bad_pin):
    monkeypatch.setattr(helper, 'require_pull_capacity', lambda: None)
    manifest = dict(backup_registry_digest=REGISTRY, backup_id=IMAGE, rollback_revision=OLD, rollback_id=OLD_IMAGE)
    image = {"Id": IMAGE, "Os": "linux", "Architecture": "amd64", "Config": {"Labels": {
        "org.dungeonmindbuddy.image-purpose": "app-fence-backup",
        "org.opencontainers.image.revision": OLD,
        "org.dungeonmindbuddy.backup-parent-id": OLD_IMAGE,
    }}}
    if bad_pin == "id":
        image["Id"] = REC_IMAGE
    elif bad_pin == "purpose":
        image["Config"]["Labels"]["org.dungeonmindbuddy.image-purpose"] = "other"
    elif bad_pin == "predecessor":
        image["Config"]["Labels"]["org.dungeonmindbuddy.backup-parent-id"] = REC_IMAGE
    commands = []

    def run(args):
        commands.append(args)
        return json.dumps(image) if "inspect" in args else ""

    monkeypatch.setattr(helper, "run", run)
    if bad_pin:
        with pytest.raises(ValueError, match="approved predecessor"):
            helper.pull_backup_tool(manifest)
    else:
        helper.pull_backup_tool(manifest)
    assert len(commands) == 3
    assert all(command[-1] == "ghcr.io/drakosfire/dungeonmindbuddy@" + REGISTRY for command in commands)


@pytest.mark.parametrize('free,allowed', [(8 * 1024 ** 3 - 1, False), (8 * 1024 ** 3, True)])
def test_pull_capacity_checks_docker_storage_root(helper, monkeypatch, tmp_path, free, allowed):
    monkeypatch.setattr(helper, 'run', lambda argv: str(tmp_path))
    monkeypatch.setattr(helper.os, 'statvfs', lambda path: type('Capacity', (), {'f_bavail': free, 'f_frsize': 1})())
    if allowed:
        helper.require_pull_capacity()
    else:
        with pytest.raises(ValueError, match='less than 8 GiB'):
            helper.require_pull_capacity()


@pytest.mark.parametrize('backup', [False, True])
def test_low_capacity_refuses_fence_image_pull(helper, packet, monkeypatch, tmp_path, backup):
    root, directory, manifest, seal = packet
    args = seal()
    if backup:
        manifest = dict(manifest, schema=helper.REUSABLE_SCHEMA, backup_registry_digest=REGISTRY, backup_id=IMAGE)
    monkeypatch.setattr(helper, 'require_lock', lambda: None)
    monkeypatch.setattr(helper, 'identity', lambda: f'{OLD} {OLD_IMAGE} healthy')
    monkeypatch.setattr(helper, 'load_packet', lambda values: (directory, manifest))
    monkeypatch.setattr(helper.os, 'statvfs', lambda path: type('Capacity', (), {'f_bavail': 1, 'f_frsize': 1})())
    commands = []
    def run(argv):
        commands.append(argv)
        return str(tmp_path)
    monkeypatch.setattr(helper, 'run', run)
    with pytest.raises(ValueError, match='less than 8 GiB'):
        helper.deploy(args)
    assert commands and all('pull' not in command for command in commands)


def test_existing_fence_image_still_checks_capacity(helper, monkeypatch):
    commands = []
    def run(argv):
        commands.append(argv)
        return IMAGE
    monkeypatch.setattr(helper, 'run', run)
    def refuse():
        raise helper.CapacityError('Docker storage has less than 8 GiB free')
    monkeypatch.setattr(helper, 'require_pull_capacity', refuse)
    with pytest.raises(helper.CapacityError, match='less than 8 GiB'):
        helper.pull_if_needed('ghcr.io/drakosfire/dungeonmindbuddy@' + REGISTRY, IMAGE)
    assert len(commands) == 1 and 'inspect' in commands[0]


def test_fence_reports_capacity_drop_after_pull(helper, monkeypatch, tmp_path):
    capacities = iter([8 * 1024 ** 3, 1, 1])
    monkeypatch.setattr(helper.os, 'statvfs', lambda path: type('Capacity', (), {'f_bavail': next(capacities), 'f_frsize': 1})())
    commands = []
    def run(argv):
        commands.append(argv)
        if 'info' in argv:
            return str(tmp_path)
        if 'inspect' in argv and any('pull' in command for command in commands):
            return IMAGE
        return ''
    monkeypatch.setattr(helper, 'run', run)
    with pytest.raises(ValueError, match='less than 8 GiB'):
        helper.pull_if_needed('ghcr.io/drakosfire/dungeonmindbuddy@' + REGISTRY, IMAGE)
    with pytest.raises(ValueError, match='less than 8 GiB'):
        helper.pull_if_needed('ghcr.io/drakosfire/dungeonmindbuddy@' + REGISTRY, IMAGE)
    assert sum('pull' in command for command in commands) == 1


def test_capacity_error_is_actionable_at_entrypoint():
    source = HELPER.read_text().replace(
        "deploy(sys.argv[1:], read_request(sys.stdin.buffer))",
        "raise CapacityError('Docker storage has less than 8 GiB free; inspect and reclaim storage before retrying')",
    )
    result = subprocess.run([os.sys.executable, '-c', source], capture_output=True, text=True)
    assert result.returncode == 1
    assert 'less than 8 GiB free; inspect and reclaim storage' in result.stderr


@pytest.mark.parametrize("source,target", [
    ("20261128_0220", "20261130_0221"),
    ("20261130_0221", "20261201_0222"),
])
def test_one_operator_builds_recovery_proofs_for_two_schema_pairs(tmp_path, monkeypatch, source, target):
    program = Path(HELPER).parent / "app-fence-program"
    for name in ("operator.py", "dogfood_engine_transport.py"):
        (tmp_path / name).write_bytes((program / name).read_bytes())
    (tmp_path / "release.json").write_text(json.dumps(dict(
        app_fence_protocol="buddy_app_fence_packet_v2", source_schema=source, target_schema=target)))
    monkeypatch.syspath_prepend(str(tmp_path))
    loader = SourceFileLoader("released_operator", str(tmp_path / "operator.py"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    operator = importlib.util.module_from_spec(spec)
    loader.exec_module(operator)
    assert (operator.SOURCE_SCHEMA, operator.TARGET_SCHEMA) == (source, target)
    assert source in operator.OLD_READER_PROOF and target in operator.OLD_READER_PROOF
    assert source in operator.MIGRATE and target in operator.MIGRATE
    assert target in operator.RECOVERY_READER_PROOF
    for proof in (operator.MIGRATE, operator.RECOVERY_BOOT, operator.OLD_READER_PROOF, operator.RECOVERY_READER_PROOF):
        compile(proof, "app_fence_proof", "exec")


@pytest.mark.parametrize("label", [
    "review=0;page=0;home=;graph=1;build=1",
    "review=0;page=0;home=;graph=1;build=1;plan=1;play=1;media=1;buddy=1;play-buddy=1;build-proposals=1",
])
def test_operator_uses_sealed_guest_label(tmp_path, monkeypatch, label):
    program = Path(HELPER).parent / "app-fence-program"
    for name in ("operator.py", "dogfood_engine_transport.py"):
        (tmp_path / name).write_bytes((program / name).read_bytes())
    (tmp_path / "release.json").write_text(json.dumps(dict(
        app_fence_protocol="buddy_app_fence_packet_v2",
        source_schema="20261130_0221", target_schema="20261201_0224",
    )))
    (tmp_path / "manifest.json").write_text(json.dumps({"guest_build": label}))
    monkeypatch.syspath_prepend(str(tmp_path))
    loader = SourceFileLoader("released_operator", str(tmp_path / "operator.py"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    operator = importlib.util.module_from_spec(spec)
    loader.exec_module(operator)

    image = {"Id": IMAGE, "Config": {"User": "10001:10001", "Labels": {
        "org.opencontainers.image.revision": REV,
        "org.dungeonmindbuddy.guest-build": label,
    }}}

    def docker(*args):
        assert args == ("image", "inspect", IMAGE)
        return subprocess.CompletedProcess(args, 0, stdout=json.dumps([image]))

    monkeypatch.setattr(operator, "docker", docker)
    assert operator.meta(IMAGE, REV) == image
    image["Config"]["Labels"]["org.dungeonmindbuddy.guest-build"] = label.replace(
        "build=1", "build=0"
    )
    with pytest.raises(AssertionError, match="guest label differs"):
        operator.meta(IMAGE, REV)


@pytest.mark.parametrize("proof", ["matching", "changed", "missing"])
def test_live_recovery_requires_pre_migration_row_parity(tmp_path, monkeypatch, proof):
    program = Path(HELPER).parent / "app-fence-program"
    for name in ("operator.py", "dogfood_engine_transport.py"):
        (tmp_path / name).write_bytes((program / name).read_bytes())
    (tmp_path / "release.json").write_text(json.dumps(dict(
        app_fence_protocol="buddy_app_fence_packet_v2",
        source_schema="20261128_0220", target_schema="20261130_0221",
    )))
    monkeypatch.syspath_prepend(str(tmp_path))
    loader = SourceFileLoader("released_operator", str(tmp_path / "operator.py"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    operator = importlib.util.module_from_spec(spec)
    loader.exec_module(operator)
    before = {str(index): index for index in range(12)}
    current = before | ({"1": 100} if proof == "changed" else {})
    monkeypatch.setattr(operator, "protected_snapshot", lambda *_: current)
    expected = None if proof == "missing" else operator.digest(before)
    if proof == "matching":
        operator.require_preserved_rows("unused", "isolated", expected)
    else:
        with pytest.raises(AssertionError, match="pre-migration"):
            operator.require_preserved_rows("unused", "isolated", expected)


@pytest.mark.parametrize('reference', ['none', 'packet', 'container', 'tag', 'wrong_image', 'absent', 'uninspectable'])
def test_app_fence_cleanup_removes_only_unreferenced_exact_backup_download(helper, monkeypatch, reference):
    backup = 'sha256:' + 'f' * 64
    ref = 'ghcr.io/drakosfire/dungeonmindbuddy@sha256:' + '0' * 64
    manifest = dict(backup_id=backup, backup_registry_digest=ref.split('@')[1],
                    rollback_id=OLD_IMAGE, rollback_revision=OLD)
    calls = []

    def docker(*args):
        calls.append(args)
        if args[:2] == ('image', 'inspect'):
            if reference in ('absent', 'uninspectable'):
                raise subprocess.CalledProcessError(1, args)
            return json.dumps(dict(
                Id=OLD_IMAGE if reference == 'wrong_image' else backup,
                Config={'Labels': {'org.dungeonmindbuddy.image-purpose': 'app-fence-backup',
                                   'org.opencontainers.image.revision': OLD,
                                   'org.dungeonmindbuddy.backup-parent-id': OLD_IMAGE}},
                RepoDigests=[ref], RepoTags=['keep:latest'] if reference == 'tag' else []))
        if args[:2] == ('image', 'ls'):
            return ref if reference == 'uninspectable' else ''
        if args[:2] == ('container', 'ls'):
            return 'a' * 64 if reference == 'container' else ''
        if args[:2] == ('container', 'inspect'):
            return backup
        assert args == ('image', 'rm', '--no-prune', ref)
        return ''

    monkeypatch.setattr(helper, 'docker', docker)
    pins = {backup} if reference == 'packet' else set()
    if reference in ('wrong_image', 'uninspectable'):
        with pytest.raises(ValueError):
            helper.retire_backup_download(manifest, pins)
    else:
        result = helper.retire_backup_download(manifest, pins)
        assert (result == 'retired') == (reference == 'none')
    assert (('image', 'rm', '--no-prune', ref) in calls) == (reference == 'none')


@pytest.mark.parametrize('state', ['disposable', 'pinned', 'ran', 'changed_restart', 'unexpected_write', 'anonymous_volume'])
def test_app_fence_cleanup_preserves_used_or_unproven_recovery_containers(helper, monkeypatch, tmp_path, state):
    cid = 'd' * 64
    manifest = {'target_schema': '20261130_0221', 'recovery_id': REC_IMAGE}
    host = {'RestartPolicy': {'Name': 'unless-stopped'}}
    config = {'Labels': {}}

    def digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

    plan = tmp_path / 'plan.json'
    plan.write_text(json.dumps({'prepared': {'recovery': {
        'id': cid, 'config_hash': digest(config), 'host_hash': digest(host),
    }}}))
    plan.chmod(0o600)
    calls = []

    def docker(*args):
        calls.append(args)
        if args[:2] == ('container', 'ls'):
            return cid
        if args[:2] == ('container', 'inspect'):
            return json.dumps({
                'Id': cid, 'Name': '/buddy-dogfood0221-recovery-' + REC_IMAGE[7:19],
                'Image': REC_IMAGE, 'State': {'Status': 'created',
                                              'StartedAt': '2026-11-30T00:00:00' if state == 'ran' else '0001-01-01'},
                'HostConfig': ({'RestartPolicy': {'Name': 'always'}} if state == 'changed_restart' else host),
                'Config': config,
                'Mounts': [{'Type': 'volume' if state == 'anonymous_volume' else 'bind', 'Destination': '/state'}],
            })
        if args[:2] == ('container', 'diff'):
            return 'A /unexplained' if state == 'unexpected_write' else 'A /state'
        assert args == ('container', 'rm', cid)
        return ''

    monkeypatch.setattr(helper, 'docker', docker)
    monkeypatch.setattr(helper, 'read_bytes', lambda path: path.read_bytes())
    if state in {'disposable', 'pinned'}:
        helper.retire_superseded_recovery(tmp_path, manifest, {cid} if state == 'pinned' else set())
    else:
        with pytest.raises(ValueError, match='disposable|filesystem|mounts'):
            helper.retire_superseded_recovery(tmp_path, manifest, set())
    assert (('container', 'rm', cid) in calls) == (state == 'disposable')


def test_app_fence_cleanup_requires_public_auth_before_reading_retention_records(helper, monkeypatch, tmp_path):
    monkeypatch.setattr(helper, 'require_lock', lambda: None)
    monkeypatch.setattr(helper, 'identity', lambda: f'{REV} {IMAGE} healthy')
    monkeypatch.setattr(helper, 'run', lambda args: '200')
    with pytest.raises(ValueError, match='signed-out auth'):
        helper.release_storage_cleanup(tmp_path, {'candidate_revision': REV, 'candidate_id': IMAGE})


def test_app_fence_cleanup_reports_retirement_before_later_error(helper, monkeypatch, tmp_path, capsys):
    candidate = tmp_path / REV
    older = tmp_path / OLD
    for item in (candidate, older):
        item.mkdir()
    (candidate / 'plan.json').write_text(json.dumps(dict(old_id='old', prepared={})))
    (older / 'journal.json').write_text(json.dumps(dict(phase='candidate_healthy')))
    old_schema = '20261125_0210'
    (older / 'manifest.json').write_text(json.dumps(dict(
        schema=helper.REUSABLE_SCHEMA, candidate_id=OLD_IMAGE, target_schema=old_schema)))
    manifest = dict(candidate_revision=REV, candidate_id=IMAGE,
                    source_schema='20261125_0211', target_schema='20261125_0212')
    monkeypatch.setattr(helper, 'require_lock', lambda: None)
    monkeypatch.setattr(helper, 'identity', lambda: f'{REV} {IMAGE} healthy')
    monkeypatch.setattr(helper, 'run', lambda args: '401')
    monkeypatch.setattr(helper, 'trusted', lambda *_args, **_kw: None)
    monkeypatch.setattr(helper, 'read_bytes', lambda path: path.read_bytes())
    monkeypatch.setattr(helper, 'docker', lambda *_: 'Images 1GB')
    monkeypatch.setattr(helper, 'verified_success', lambda directory, _: dict(
        new_id='live', fresh_restore={'head': manifest['target_schema'] if directory == candidate else old_schema}))
    monkeypatch.setattr(helper, 'retire_backup_download', lambda *_: 'retired')

    def refuse(*_):
        raise ValueError('uncertain recovery container')

    monkeypatch.setattr(helper, 'retire_superseded_recovery', refuse)
    with pytest.raises(ValueError, match='uncertain recovery container'):
        helper.release_storage_cleanup(candidate, manifest)
    assert capsys.readouterr().out.splitlines() == [
        'BUDDY_APP_FENCE_DISK before Images 1GB',
        'BUDDY_APP_FENCE_BACKUP_DOWNLOAD retired',
        'BUDDY_APP_FENCE_DISK after Images 1GB',
    ]


@pytest.mark.parametrize("result", ["success", "backup failure", "restore failure", "wrong head"])
def test_actions_preflight_requires_private_backup_and_isolated_restore(tmp_path, monkeypatch, result):
    program = Path(HELPER).parent / "app-fence-program"
    for name in ("operator.py", "dogfood_engine_transport.py"):
        (tmp_path / name).write_bytes((program / name).read_bytes())
    (tmp_path / "release.json").write_text(json.dumps(dict(
        app_fence_protocol="buddy_app_fence_packet_v2",
        source_schema="20261202_0226", target_schema="20261205_0227",
    )))
    monkeypatch.syspath_prepend(str(tmp_path))
    loader = SourceFileLoader("released_operator", str(tmp_path / "operator.py"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    operator = importlib.util.module_from_spec(spec)
    loader.exec_module(operator)
    calls = []

    def capture(admin, graph_dsn, network, *, purpose):
        calls.append("capture")
        assert (admin, graph_dsn, network, purpose) == ("app", "graph", "production", "preflight")
        if result == "backup failure":
            raise RuntimeError("backup")
        return "/private/preflight"

    def rehearse(backup, *, receipt):
        calls.append("restore")
        assert (backup, receipt) == ("/private/preflight", "accepted-preflight-rehearsal.json")
        if result == "restore failure":
            raise RuntimeError("restore")
        head = operator.TARGET_SCHEMA if result == "success" else operator.SOURCE_SCHEMA
        return {"head": head, "owned_workers_closed": True}

    monkeypatch.setattr(operator, "capture_app_backup", capture)
    monkeypatch.setattr(operator, "final_rehearsal", rehearse)
    if result == "success":
        assert operator.run_preflight("app", "graph", "production")["head"] == operator.TARGET_SCHEMA
    else:
        with pytest.raises((RuntimeError, AssertionError)):
            operator.run_preflight("app", "graph", "production")
    assert calls == (["capture"] if result == "backup failure" else ["capture", "restore"])


@pytest.mark.parametrize("failure", ["rehearsal", "predecessor drift"])
def test_apply_does_not_drain_after_preflight_failure(tmp_path, monkeypatch, failure):
    from copy import deepcopy
    from types import SimpleNamespace

    program = Path(HELPER).parent / "app-fence-program"
    for name in ("operator.py", "dogfood_engine_transport.py"):
        (tmp_path / name).write_bytes((program / name).read_bytes())
    source, target = "20261202_0226", "20261205_0227"
    gate = dict(source_review="PASS", operator_review="PASS", evidence_sha256="a" * 64,
        focused_source_verified=True, full_release_qualification="verified_exact_image_and_migration_scope")
    (tmp_path / "release.json").write_text(json.dumps(dict(
        app_fence_protocol="buddy_app_fence_packet_v2", source_schema=source, target_schema=target,
        preflight=gate, old_image=OLD_IMAGE, candidate_image=IMAGE, candidate_source=REV,
        recovery_image=IMAGE, recovery_source=REV,
    )))
    (tmp_path / "qualification.json").write_text(json.dumps(dict(
        status="accepted", evidence_sha256=gate["evidence_sha256"], source_schema=source, target_schema=target,
        candidate_id=IMAGE, candidate_revision=REV, recovery_id=IMAGE, recovery_revision=REV,
    )))
    monkeypatch.syspath_prepend(str(tmp_path))
    loader = SourceFileLoader("released_operator", str(tmp_path / "operator.py"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    operator = importlib.util.module_from_spec(spec)
    loader.exec_module(operator)
    old = dict(Id="serving", Image=OLD_IMAGE, Config={}, HostConfig={},
        State=dict(StartedAt="start", Health=dict(Status="healthy")),
    )
    prepared = dict(id="prepared", config_hash=operator.digest({}),
        host_hash=operator.digest({}), networks={})
    (tmp_path / "plan.json").write_text(json.dumps(dict(
        old_id="serving", started_at="start", config_hash=operator.digest({}), host_hash=operator.digest({}),
        networks={}, network="production", postgres_version="160014",
        prepared=dict(candidate=prepared, recovery=prepared),
    )))
    calls = []

    def inspect(name):
        if name == "prepared":
            return dict(State=dict(Running=False), Config={}, HostConfig={})
        assert name == operator.SERVICE
        current = deepcopy(old)
        if calls and failure == "predecessor drift":
            current["Id"] = "changed"
        return current

    def docker(*args):
        if args[0] == "info":
            return SimpleNamespace(stdout="/docker")
        assert args[0] == "run" and args[-3:] == ("-Pk", "/backups", "/docker-root")
        return SimpleNamespace(stdout="header\ndisk 0 0 20000000\ndisk 0 0 20000000\n")

    def preflight(*_):
        calls.append("preflight")
        if failure == "rehearsal":
            raise RuntimeError("failed isolated restore")
        return {"head": target}

    monkeypatch.setattr(operator, "inspect", inspect)
    monkeypatch.setattr(operator, "networks", lambda _: {})
    monkeypatch.setattr(operator, "meta", lambda *_: None)
    monkeypatch.setattr(operator, "verify_production_postgres", lambda *_: "160014")
    monkeypatch.setattr(operator, "environment", lambda _: {
        operator.KEY: "postgresql://dmb_app_runtime@app/dmb_app",
        operator.GKEY: "postgresql://dmb_graph_runtime@graph/graph",
    })
    monkeypatch.setattr(operator, "migration_password", lambda _: "fixture-password")
    original_read = Path.read_text
    monkeypatch.setattr(Path, "read_text", lambda self, *a, **kw:
        "fixture-secret" if self.name == "app_migrator.password" else original_read(self, *a, **kw))
    monkeypatch.setattr(operator, "child", lambda *_, code, **kw:
        json.dumps([source]) if "schema_migrations" in code else "1000")
    monkeypatch.setattr(operator, "docker", docker)
    monkeypatch.setattr(operator, "run_preflight", preflight)
    monkeypatch.setattr(operator, "save", lambda *_: pytest.fail("Cutover was entered"))
    expected = "failed isolated restore" if failure == "rehearsal" else "Production changed during preflight"
    with pytest.raises((RuntimeError, AssertionError), match=expected):
        operator.apply()
    assert calls == ["preflight"]


@pytest.mark.parametrize('lane', ['deploy-buddy', 'deploy-buddy-app-fence'])
def test_workflow_transport_diagnostics(tmp_path, lane):
    import yaml

    workflow = yaml.safe_load((ROOT / f'.github/workflows/{lane}.yml').read_text())
    deploy, public = workflow['jobs']['deploy']['steps'][-2:]
    script = deploy['run']
    transport = script[script.index('echo "Buddy SSH start'):script.index('echo "Buddy SSH completed')]
    (tmp_path / 'release.json').write_text('{}')
    env = dict(os.environ, GITHUB_RUN_ID='42', GITHUB_RUN_ATTEMPT='3', ssh_dir=str(tmp_path),
               DEPLOY_HOST='fixture', request='test')
    for message, phase in [
        ('ssh: connect to host private port 22: Connection timed out', 'connect-timeout'),
        ('Host key verification failed.', 'host-key-rejected'),
        ('Permission denied (publickey).', 'authentication-rejected'),
        ('Connection to private closed by remote host', 'outcome-unknown'),
    ]:
        stub = """set -euo pipefail
ssh() {
    [[ "$2" == -E ]] || return 1
    echo "$MESSAGE" > "$3"
    echo called >> "$ssh_dir/calls"
    return 255
}
"""
        result = subprocess.run(['bash', '-c', stub + transport], env=dict(env, MESSAGE=message),
                                text=True, capture_output=True, timeout=5)
        assert result.returncode == 255 and f'phase={phase} ' in result.stdout
        assert 'private' not in result.stdout + result.stderr
        assert (tmp_path / 'calls').read_text() == 'called\n'
        (tmp_path / 'calls').unlink()

    for ready, auth, expected in [('200', '401', 0), ('502', '401', 1), ('200', '502', 1),
                                  ('000', '401', 1), ('302', '401', 1)]:
        stub = """curl() {
    if [[ "${!#}" == */health/ready ]]; then
        echo "$READY"
        [[ "$READY" != 000 ]] || return 28
    else
        echo "$AUTH"
    fi
}
"""
        result = subprocess.run(['bash', '-c', stub + public['run']], env=dict(env, READY=ready, AUTH=auth),
                                text=True, capture_output=True, timeout=5)
        assert result.returncode == expected
        assert f'path=/health/ready HTTP={ready}' in result.stdout
        assert ('path=/api/auth/current-user' in result.stdout) == (ready == '200')
        assert 'run=42 attempt=3 utc=' in result.stdout
        if ready == '000':
            assert 'curl=28' in result.stdout


def test_routine_activation_reuses_locked_deploy_and_requires_operator_pins():
    import yaml

    def workflow(name):
        path = ROOT / f'.github/workflows/{name}.yml'
        return yaml.load(path.read_text(), Loader=yaml.BaseLoader)

    publish = workflow('publish-buddy-image')
    deploy = workflow('deploy-buddy')
    assert publish['on']['workflow_dispatch']['inputs']['activate']['default'] == 'false'
    activation = publish['jobs']['activate']
    assert activation['needs'] == 'publish'
    assert activation['if'] == "inputs.activate && needs.publish.result == 'success'"
    assert activation['uses'] == './.github/workflows/deploy-buddy.yml'
    assert activation['permissions'] == {}
    key = '${{ secrets.BUDDY_DEPLOY_KEY }}'
    assert activation['secrets'] == {'BUDDY_DEPLOY_KEY': key}
    assert deploy['on']['workflow_call']['secrets'] == {'BUDDY_DEPLOY_KEY': {'required': 'true'}}
    assert deploy['jobs']['deploy']['steps'][0]['env']['DEPLOY_KEY'] == key
    assert 'BUDDY_DEPLOY_KEY' not in str(publish['jobs']['publish'])
    assert deploy['jobs']['deploy']['environment'] == 'buddy-production'
    assert deploy['concurrency']['group'] == 'buddy-production-deploy'
    assert activation['with'].keys() == deploy['on']['workflow_call']['inputs'].keys()
    assert activation['with']['forward_only'] == 'false'
    for key in ('candidate_id', 'registry_digest'):
        assert activation['with'][key] == '${{ needs.publish.outputs.' + key + ' }}'
        assert publish['jobs']['publish']['outputs'][key] == '${{ steps.receipt.outputs.' + key + ' }}'
    for key in ('revision', 'rollback_revision', 'rollback_id', 'release_mode', 'document_digest'):
        assert activation['with'][key] == '${{ inputs.' + key + ' }}'

    steps = publish['jobs']['publish']['steps']
    check = next(step for step in steps if step.get('name') == 'Validate compatible activation pins')
    assert check['if'] == 'inputs.activate'
    env = dict(REVISION=REV, PARENT=OLD, ROLLBACK=OLD, IMAGE=OLD_IMAGE,
               MODE='guest-build-proposals-documents-serving', DOCUMENT='5' * 64)
    for change, valid in [
        ({}, True), ({'ROLLBACK': REV}, False), ({'PARENT': REC}, False),
        ({'IMAGE': ''}, False), ({'DOCUMENT': ''}, False), ({'MODE': 'default'}, False),
        ({'MODE': 'default', 'DOCUMENT': '', 'PARENT': ''}, True),
        ({'MODE': 'guest-build', 'DOCUMENT': ''}, False),
        ({'MODE': 'guest-graph-serving', 'DOCUMENT': '', 'PARENT': ''}, False),
        ({'MODE': 'guest-build-serving', 'DOCUMENT': '', 'PARENT': ''}, False),
        ({'MODE': 'guest-build-serving', 'DOCUMENT': ''}, True),
    ]:
        result = subprocess.run(['bash', '-c', check['run']], env=env | change, timeout=5)
        assert (result.returncode == 0) == valid


@pytest.mark.parametrize('manifest', [IMAGE, OLD_IMAGE, 'invalid'])
def test_publish_receipt_matches_the_local_image(tmp_path, manifest):
    import yaml

    workflow = yaml.safe_load((ROOT / '.github/workflows/publish-buddy-image.yml').read_text())
    steps = workflow['jobs']['publish']['steps']
    script = next(step['run'] for step in steps if step.get('id') == 'receipt')
    stub = """
docker() {
    case "$1 $2" in
        "login ghcr.io") cat >/dev/null ;;
        "image push") echo "tag: digest: $DIGEST size: 100" ;;
        "buildx imagetools")
            [[ "$4" == --raw && "$5" == "ghcr.io/drakosfire/dungeonmindbuddy@$DIGEST" ]] || return 1
            printf '{"config":{"digest":"%s"}}' "$MANIFEST" ;;
        "image inspect") echo "$LOCAL_IMAGE" ;;
        *) return 1 ;;
    esac
}
"""
    output = tmp_path / 'output'
    env = dict(os.environ, GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(tmp_path / 'summary'),
               GITHUB_ACTOR='fixture', GITHUB_REPOSITORY='Drakosfire/DungeonMindBuddy',
               DIGEST=REGISTRY, LOCAL_IMAGE=IMAGE, MANIFEST=manifest, REVISION=REV,
               REGISTRY_TOKEN='fixture')
    env.update({key: '0' for key in steps[-1]['env'] if key.startswith('GUEST_')})
    result = subprocess.run(['bash', '-c', stub + script], env=env, timeout=5)
    assert (result.returncode == 0) == (manifest == IMAGE)
    if manifest == IMAGE:
        assert output.read_text().splitlines() == [f'registry_digest={REGISTRY}', f'candidate_id={IMAGE}']
    else:
        assert not output.exists()
