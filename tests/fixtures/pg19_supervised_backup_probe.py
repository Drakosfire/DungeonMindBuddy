import contextlib,io,json,os,select,signal,subprocess,sys,tempfile,threading,time,uuid
from pathlib import Path
import psycopg
from application_state.cli import upgrade_to_head
from application_state.authority import restore_authority,compute_fingerprint,compare_fingerprints
from application_state.content.service import create_plan,get_plan
from lock_holder import SourceIdentity
from supervised_backup import BackupFailure,SupervisedBackup

for host in sys.argv[1:]:
    def connect(db,**kw): return psycopg.connect(host=host,dbname=db,user='postgres',connect_timeout=5,**kw)
    dsn=f'postgresql://postgres@{host}:5432/app_state'; target='postgresql://postgres@pg19:5432/'+('witness16' if host=='pg16' else 'witness19')
    with connect('postgres',autocommit=True) as control, psycopg.connect('postgresql://postgres@pg19:5432/postgres',autocommit=True) as target_control:
        control.execute('CREATE DATABASE app_state')
        target_control.execute('CREATE DATABASE '+('witness16' if host=='pg16' else 'witness19'))
        buf=io.StringIO()
        try:
            with contextlib.redirect_stdout(buf),contextlib.redirect_stderr(buf): upgrade_to_head(dsn=dsn)
        except BaseException:
            print(buf.getvalue(),file=sys.stderr);raise
        identifier=str(uuid.uuid4());create_plan(title='Synthetic supervised witness',campaign_id='supervisor-test',document_id=identifier)
        with connect('app_state',autocommit=True) as setup:
            setup.execute('CREATE TABLE public.synthetic_bulk (id integer, payload text)')
            setup.execute("INSERT INTO public.synthetic_bulk SELECT n, md5(n::text)||md5((n*17)::text) FROM generate_series(1,500000) n")
        row=control.execute("SELECT d.oid::bigint,s.system_identifier::text,current_setting('server_version_num')::int FROM pg_database d,pg_control_system() s WHERE d.datname='app_state'").fetchone()
        identity=SourceIdentity('app_state',row[0],row[1],row[2],'postgres')
        control.execute('ALTER DATABASE app_state CONNECTION LIMIT 0')
        try:
            with tempfile.TemporaryDirectory(prefix='guarded-backup-') as tmp:
                out=Path(tmp)
                for bad_dsn in (f'postgresql://postgres@{host},other:5432/app_state',dsn+'?sslmode=disable'):
                    try: SupervisedBackup(bad_dsn,identity,'buddy_pg19_backup_test_1234')
                    except BackupFailure: pass
                    else: raise RuntimeError('ambiguous source DSN accepted')
                # Sequence locking must not invoke arbitrary DDL event-trigger code.
                with connect('app_state',autocommit=True) as event_setup:
                    event_setup.execute("CREATE FUNCTION public.event_probe() RETURNS event_trigger LANGUAGE plpgsql AS $$ BEGIN NULL; END $$")
                    event_setup.execute("CREATE EVENT TRIGGER pg19_event_probe ON ddl_command_end EXECUTE FUNCTION public.event_probe()")
                try:
                    try: SupervisedBackup(dsn,identity,'buddy_pg19_event_test_1234',start_timeout=30).start()
                    except BackupFailure as error:
                        if 'event triggers' not in str(error): raise
                    else: raise RuntimeError('enabled event trigger accepted')
                finally:
                    with connect('app_state',autocommit=True) as event_setup:
                        event_setup.execute('DROP EVENT TRIGGER pg19_event_probe')
                        event_setup.execute('DROP FUNCTION public.event_probe()')
                with connect('app_state',autocommit=True) as blob_setup:
                    blob_oid=blob_setup.execute('SELECT lo_create(0)').fetchone()[0]
                try:
                    try: SupervisedBackup(dsn,identity,'buddy_pg19_blob_test_1234',start_timeout=30).start()
                    except BackupFailure as error:
                        if 'large objects' not in str(error): raise
                    else: raise RuntimeError('large objects accepted')
                finally:
                    with connect('app_state',autocommit=True) as blob_setup:
                        blob_setup.execute('SELECT lo_unlink(%s)',(blob_oid,))
                session=SupervisedBackup(dsn,identity,'buddy_pg19_backup_test_1234',start_timeout=120,heartbeat_timeout=5,heartbeat_interval=.1)
                os.environ['PGOPTIONS']='-c default_transaction_read_only=on'
                try:
                    session.start()
                    with tempfile.TemporaryFile() as error_sink:
                        for argv in (['sh','-c','true'],['pg_dump','-j2']):
                            try: session.run_guarded(argv,env=os.environ.copy(),stderr=error_sink,timeout=10)
                            except BackupFailure as error:
                                if 'single-process' not in str(error): raise
                            else: raise RuntimeError('unsupported helper accepted')
                    sha=session.backup(out/'authority.dump',timeout=120);session.check()
                    assert (out/'authority.dump.sha256').read_text().split()[0]==sha
                    marker=json.loads((out/'authority.dump.accepted.json').read_text())
                    assert marker=={'schema':'buddy_pg19_supervised_backup_v1','archive':'authority.dump','sha256':sha}
                    assert all((out/x).stat().st_mode & 0o777 == 0o600 for x in ('authority.dump','authority.dump.sha256','authority.dump.fingerprint.json','authority.dump.accepted.json'))
                    del os.environ['PGOPTIONS']
                    result=restore_authority(target_dsn=target,source_dsn=dsn,backup_path=out/'authority.dump',timeout_seconds=120)
                    assert result.ready; session.check()
                    os.environ['DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL']=target
                    assert get_plan(identifier).title=='Synthetic supervised witness'
                    os.environ['DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL']=dsn
                    try: session.backup(out/'authority.dump',timeout=120)
                    except BackupFailure as e:
                        if 'already exists' not in str(e): raise
                    else: raise RuntimeError('existing destination accepted')
                finally:
                    os.environ.pop('PGOPTIONS',None);session.close()
                assert not compare_fingerprints(compute_fingerprint(dsn),compute_fingerprint(target))
                # Kill the exact worker only after a real pg_dump is connected.
                lost=SupervisedBackup(dsn,identity,'buddy_pg19_backup_loss_1234',start_timeout=120,heartbeat_timeout=2,heartbeat_interval=.05).start()
                errors=[]
                def backup():
                    try: lost.backup(out/'interrupted.dump',timeout=120)
                    except BaseException as error: errors.append(error)
                thread=threading.Thread(target=backup);thread.start()
                deadline=time.monotonic()+30
                while time.monotonic()<deadline:
                    if not thread.is_alive(): raise RuntimeError('backup ended before loss injection: '+repr(errors))
                    active=control.execute("SELECT count(*) FROM pg_stat_activity WHERE datname='app_state' AND application_name='buddy_pg19_backup_loss_1234'").fetchone()[0]
                    if active: break
                    time.sleep(.02)
                else: raise RuntimeError('backup connection absent')
                os.kill(lost.worker.pid,signal.SIGKILL);thread.join(15)
                if thread.is_alive(): raise RuntimeError('backup not cancelled after holder loss')
                if len(errors)!=1 or not isinstance(errors[0],BackupFailure): raise RuntimeError('holder loss not reported: '+repr(errors))
                for name in ('interrupted.dump','interrupted.dump.sha256','interrupted.dump.fingerprint.json'):
                    if (out/name).exists(): raise RuntimeError('failed backup was published')
                deadline=time.monotonic()+5
                while time.monotonic()<deadline:
                    if control.execute("SELECT count(*) FROM pg_stat_activity WHERE datname='app_state' AND application_name='buddy_pg19_backup_loss_1234'").fetchone()[0]==0: break
                    time.sleep(.05)
                else: raise RuntimeError('cancelled dump connection remains')
                lost.close()
                assert control.execute("SELECT datconnlimit FROM pg_database WHERE datname='app_state'").fetchone()[0]==0
                # A frozen worker cannot answer a new nonce; the live dump must stop.
                stalled=SupervisedBackup(dsn,identity,'buddy_pg19_backup_stall_1234',start_timeout=120,heartbeat_timeout=1,heartbeat_interval=.05).start()
                stall_errors=[]
                def stalled_backup():
                    try: stalled.backup(out/'stalled.dump',timeout=120)
                    except BaseException as error: stall_errors.append(error)
                worker=threading.Thread(target=stalled_backup);worker.start()
                deadline=time.monotonic()+30
                while time.monotonic()<deadline:
                    if not worker.is_alive(): raise RuntimeError('backup ended before stall injection: '+repr(stall_errors))
                    if control.execute("SELECT count(*) FROM pg_stat_activity WHERE datname='app_state' AND application_name='buddy_pg19_backup_stall_1234'").fetchone()[0]: break
                    time.sleep(.02)
                else: raise RuntimeError('stall backup connection absent')
                os.kill(stalled.worker.pid,signal.SIGSTOP);worker.join(10)
                if worker.is_alive(): raise RuntimeError('stalled holder did not cancel backup')
                if len(stall_errors)!=1 or not isinstance(stall_errors[0],BackupFailure) or 'timed out' not in str(stall_errors[0]): raise RuntimeError('stall not reported: '+repr(stall_errors))
                if any((out/name).exists() for name in ('stalled.dump','stalled.dump.sha256','stalled.dump.fingerprint.json')): raise RuntimeError('stalled backup was published')
                os.kill(stalled.worker.pid,signal.SIGCONT);stalled.close()
                assert control.execute("SELECT datconnlimit FROM pg_database WHERE datname='app_state'").fetchone()[0]==0
                # Holder startup diagnostics retain type/traceback but not a password.
                secret_dsn=f'postgresql://postgres:synthetic%40secret@{host}:5432/app_state'
                wrong=SourceIdentity(identity.database,identity.database_oid+1,identity.system_identifier,identity.server_version,identity.admin_role)
                try: SupervisedBackup(secret_dsn,wrong,'buddy_pg19_backup_badid_1234',start_timeout=120).start()
                except BackupFailure as error:
                    if 'FenceError' not in str(error) or 'traceback' not in str(error) or ('synthetic@secret' in str(error) or 'synthetic%40secret' in str(error)): raise
                else: raise RuntimeError('wrong source identity accepted')
                # A failing pg_dump must leave no output and redact its password.
                failing=SupervisedBackup(secret_dsn,identity,'buddy_pg19_backup_fail_1234',start_timeout=120,heartbeat_timeout=3,heartbeat_interval=.05).start()
                fake=out/'fake-bin';fake.mkdir();tool=fake/'pg_dump'
                tool.write_text('#!/bin/sh\nif [ "$1" = --version ]; then echo "pg_dump (PostgreSQL) 19.0"; exit 0; fi\necho "synthetic diagnostic $PGPASSWORD synthetic%40secret" >&2; exit 23\n');tool.chmod(0o700)
                old_path=os.environ['PATH'];os.environ['PATH']=str(fake)+':'+old_path
                try:
                    try: failing.backup(out/'failed.dump',timeout=30)
                    except BackupFailure as error:
                        if 'exit status 23' not in str(error) or 'synthetic diagnostic' not in str(error) or ('synthetic@secret' in str(error) or 'synthetic%40secret' in str(error)): raise
                    else: raise RuntimeError('failing pg_dump accepted')
                    if any((out/name).exists() for name in ('failed.dump','failed.dump.sha256','failed.dump.fingerprint.json')): raise RuntimeError('failed dump was published')
                    tool.write_text('#!/bin/sh\nif [ "$1" = --version ]; then echo "pg_dump (PostgreSQL) 19.0"; fi\nexit 0\n');tool.chmod(0o700)
                    try: failing.backup(out/'fake-success.dump',timeout=30)
                    except BackupFailure as error:
                        if 'no backup session was observed' not in str(error): raise
                    else: raise RuntimeError('backup without source session accepted')
                    if any((out/name).exists() for name in ('fake-success.dump','fake-success.dump.sha256','fake-success.dump.fingerprint.json')): raise RuntimeError('fake backup was published')
                finally:
                    os.environ['PATH']=old_path;failing.close()
                # A crash after the archive link must not leave an acceptance marker.
                crash_code='''import json,os,signal,sys
from lock_holder import SourceIdentity
import supervised_backup as module
i=SourceIdentity(**json.loads(sys.argv[2]))
s=module.SupervisedBackup(sys.argv[1],i,'buddy_pg19_publish_crash_1234',start_timeout=120,heartbeat_timeout=3,heartbeat_interval=.05).start()
original=module.os.link
def crash_after_archive(source,destination,**kwargs):
    original(source,destination,**kwargs)
    if str(destination)==sys.argv[3]: os.kill(os.getpid(),signal.SIGKILL)
module.os.link=crash_after_archive
s.backup(sys.argv[3],timeout=120)
'''
                from dataclasses import asdict
                crash=subprocess.run([sys.executable,'-c',crash_code,dsn,json.dumps(asdict(identity)),str(out/'publish-crash.dump')],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=150)
                if crash.returncode != -signal.SIGKILL: raise RuntimeError('publication crash was not injected: '+crash.stderr)
                if not (out/'publish-crash.dump').exists() or (out/'publish-crash.dump.accepted.json').exists(): raise RuntimeError('publication crash acceptance boundary failed')
                deadline=time.monotonic()+8
                while time.monotonic()<deadline:
                    if not control.execute("SELECT count(*) FROM pg_stat_activity WHERE datname='app_state' AND application_name IN ('buddy_pg19_holder','buddy_pg19_observer')").fetchone()[0]: break
                    time.sleep(.05)
                else: raise RuntimeError('holder survived publication crash')
                # Kill the supervisor while its holder is still starting, before readiness.
                startup_code='''import json,sys
from lock_holder import SourceIdentity
from supervised_backup import SupervisedBackup
i=SourceIdentity(**json.loads(sys.argv[2]))
print('starting',flush=True)
SupervisedBackup(sys.argv[1],i,'buddy_pg19_startloss_1234',start_timeout=120).start()
print('ready',flush=True)
'''
                startup=subprocess.Popen([sys.executable,'-c',startup_code,dsn,json.dumps(asdict(identity))],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
                try:
                    if not select.select([startup.stdout],[],[],30)[0] or startup.stdout.readline().strip()!='starting': raise RuntimeError('startup supervisor not started')
                    deadline=time.monotonic()+30
                    while time.monotonic()<deadline:
                        if startup.poll() is not None: raise RuntimeError('startup supervisor exited early')
                        children=Path(f'/proc/{startup.pid}/task/{startup.pid}/children').read_text().split()
                        if children and control.execute("SELECT count(*) FROM pg_stat_activity WHERE datname='app_state' AND application_name='buddy_pg19_holder'").fetchone()[0]: break
                        time.sleep(.005)
                    else: raise RuntimeError('starting holder not observed')
                    os.kill(int(children[0]),signal.SIGSTOP)
                    if select.select([startup.stdout],[],[],0)[0]: raise RuntimeError('holder reached readiness before startup failure injection')
                    os.kill(startup.pid,signal.SIGKILL);startup.wait(timeout=5)
                    deadline=time.monotonic()+8
                    while time.monotonic()<deadline:
                        if not control.execute("SELECT count(*) FROM pg_stat_activity WHERE datname='app_state' AND application_name IN ('buddy_pg19_holder','buddy_pg19_observer')").fetchone()[0]: break
                        time.sleep(.05)
                    else: raise RuntimeError('holder survived supervisor death during startup')
                finally:
                    if startup.poll() is None: startup.kill();startup.wait(timeout=5)
                    startup.stdout.close();startup.stderr.close()
                # Kill the supervisor itself while pg_dump is connected; its child must die.
                parent_code='''import json,sys
from lock_holder import SourceIdentity
from supervised_backup import SupervisedBackup
i=SourceIdentity(**json.loads(sys.argv[2]))
s=SupervisedBackup(sys.argv[1],i,'buddy_pg19_parentloss_1234',start_timeout=120,heartbeat_timeout=3,heartbeat_interval=.05).start()
print('ready',flush=True)
s.backup(sys.argv[3],timeout=120)
'''
                parent=subprocess.Popen([sys.executable,'-c',parent_code,dsn,json.dumps(asdict(identity)),str(out/'parentloss.dump')],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
                try:
                    if not select.select([parent.stdout],[],[],120)[0] or parent.stdout.readline().strip()!='ready': raise RuntimeError('parent-loss supervisor not ready')
                    deadline=time.monotonic()+30
                    while time.monotonic()<deadline:
                        if parent.poll() is not None: raise RuntimeError('supervisor ended before parent-loss injection')
                        if control.execute("SELECT count(*) FROM pg_stat_activity WHERE datname='app_state' AND application_name='buddy_pg19_parentloss_1234'").fetchone()[0]: break
                        time.sleep(.02)
                    else: raise RuntimeError('parent-loss dump connection absent')
                    os.kill(parent.pid,signal.SIGKILL);parent.wait(timeout=5)
                    deadline=time.monotonic()+8
                    while time.monotonic()<deadline:
                        count=control.execute("SELECT count(*) FROM pg_stat_activity WHERE datname='app_state' AND application_name IN ('buddy_pg19_parentloss_1234','buddy_pg19_holder','buddy_pg19_observer')").fetchone()[0]
                        if count==0: break
                        time.sleep(.05)
                    else: raise RuntimeError('orphaned holder or dump connection after supervisor death')
                    if any((out/name).exists() for name in ('parentloss.dump','parentloss.dump.sha256','parentloss.dump.fingerprint.json')): raise RuntimeError('parent-loss backup was published')
                    assert control.execute("SELECT datconnlimit FROM pg_database WHERE datname='app_state'").fetchone()[0]==0
                finally:
                    if parent.poll() is None: parent.kill();parent.wait(timeout=5)
                    parent.stdout.close();parent.stderr.close()
                print(f'{host}: snapshot_backup_and_restore=PASS fingerprint_and_plan=PASS private_modes=PASS existing_output_and_unsupported_helpers_refused=PASS holder_loss_cancels_dump=PASS holder_stall_cancels_dump=PASS supervisor_loss_kills_dump=PASS source_identity_ambiguity_refused=PASS missing_source_session_refused=PASS holder_failure_redacted=PASS failed_dump_redacted=PASS no_failed_publication=PASS admission_remains_closed=PASS',flush=True)
        finally:
            control.execute('ALTER DATABASE app_state CONNECTION LIMIT -1')
