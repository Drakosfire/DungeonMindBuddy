import os,subprocess,sys,tempfile,time
import psycopg
from lock_holder import FenceError,LockHolder,SourceIdentity

for host in sys.argv[1:]:
    def connect(db,user='postgres',**kw): return psycopg.connect(host=host,dbname=db,user=user,connect_timeout=5,**kw)
    with connect('postgres',autocommit=True) as control:
        control.execute('CREATE ROLE app_runtime LOGIN')
        control.execute('CREATE ROLE app_migrator LOGIN')
        control.execute('CREATE DATABASE app_state')
        row=control.execute("SELECT d.oid::bigint,s.system_identifier::text,current_setting('server_version_num')::int FROM pg_database d,pg_control_system() s WHERE d.datname='app_state'").fetchone()
        identity=SourceIdentity('app_state',row[0],row[1],row[2],'postgres')
        with connect('app_state',autocommit=True) as setup:
            setup.execute('CREATE TABLE public.witness (id integer, payload text)')
            setup.execute('CREATE SEQUENCE public.witness_seq')
            setup.execute("INSERT INTO public.witness SELECT n, md5(n::text)||md5((n*17)::text) FROM generate_series(1,500000) n")
            setup.execute('GRANT SELECT, INSERT ON public.witness TO app_runtime,app_migrator')
            setup.execute('GRANT USAGE, SELECT ON SEQUENCE public.witness_seq TO app_runtime')
        try: LockHolder(f'host={host} dbname=app_state user=postgres',identity,'buddy_pg19_backup_test_1234').acquire()
        except FenceError as e:
            if 'closed admission' not in str(e): raise
        else: raise RuntimeError('open admission accepted')
        existing=connect('app_state','app_runtime',autocommit=True)
        prepared=connect('app_state','app_migrator')
        prepared.execute("INSERT INTO public.witness VALUES (0,'prepared')")
        prepared.execute("PREPARE TRANSACTION 'guard_test'");prepared.close()
        control.execute('ALTER DATABASE app_state CONNECTION LIMIT 0')
        guard=None
        try:
            bad=SourceIdentity(identity.database,identity.database_oid,identity.system_identifier,identity.server_version+1,identity.admin_role)
            try: LockHolder(f'host={host} dbname=app_state user=postgres',bad,'buddy_pg19_backup_test_1234').acquire()
            except FenceError as e:
                if 'identity' not in str(e): raise
            else: raise RuntimeError('wrong identity accepted')
            try: LockHolder(f'host={host} dbname=app_state user=postgres',identity,'buddy_pg19_backup_test_1234').acquire()
            except FenceError as e:
                if 'prepared transactions' not in str(e): raise
            else: raise RuntimeError('prepared transaction accepted')
            with connect('app_state',autocommit=True) as admin:
                admin.execute("ROLLBACK PREPARED 'guard_test'")
            try: LockHolder(f'host={host} dbname=app_state user=postgres',identity,'buddy_pg19_backup_test_1234').acquire()
            except FenceError as e:
                if 'unexpected source session' not in str(e): raise
            else: raise RuntimeError('existing runtime session accepted')
            existing.close()
            with connect('app_state',autocommit=True) as admin:
                admin.execute('CREATE MATERIALIZED VIEW public.unsupported AS SELECT 1 AS id')
            try: LockHolder(f'host={host} dbname=app_state user=postgres',identity,'buddy_pg19_backup_test_1234').acquire()
            except FenceError as e:
                if 'materialized views' not in str(e): raise
            else: raise RuntimeError('unsupported materialized view accepted')
            with connect('app_state',autocommit=True) as admin:
                admin.execute('DROP MATERIALIZED VIEW public.unsupported')
            guard=LockHolder(f'host={host} dbname=app_state user=postgres',identity,'buddy_pg19_backup_test_1234')
            snapshot=guard.acquire();guard.check()
            if not snapshot: raise RuntimeError('missing snapshot')
            with connect('app_state',autocommit=True,application_name='buddy_pg19_backup_test_1234') as one, connect('app_state',autocommit=True,application_name='buddy_pg19_backup_test_1234') as two:
                try: guard.check()
                except FenceError as e:
                    if 'unexpected source session' not in str(e): raise
                else: raise RuntimeError('multiple backup sessions accepted')
            with tempfile.TemporaryDirectory(prefix='holder-test-') as directory:
                env=dict(os.environ,PGUSER='postgres',PGAPPNAME='buddy_pg19_backup_test_1234')
                dump=subprocess.Popen(['pg_dump','-Fc','-h',host,'-d','app_state','--snapshot',snapshot,'--file',directory+'/snapshot.dump'],env=env,stderr=subprocess.PIPE,text=True)
                deadline=time.monotonic()+15
                while time.monotonic()<deadline:
                    if dump.poll() is not None: raise RuntimeError('dump finished before active-session check')
                    active=guard.observer.execute("SELECT count(*) FROM pg_stat_activity WHERE application_name='buddy_pg19_backup_test_1234'").fetchone()[0]
                    if active: break
                    time.sleep(.02)
                else: raise RuntimeError('dump session absent')
                guard.check()
                _,stderr=dump.communicate(timeout=60)
                if dump.returncode or os.stat(directory+'/snapshot.dump').st_size==0: raise RuntimeError('dump failed: '+stderr)
                guard.check()
            guard.holder.rollback()
            try: guard.check()
            except FenceError as e:
                if 'required source relation lock' not in str(e): raise
            else: raise RuntimeError('lost relation locks accepted')
            guard.close()
            guard=LockHolder(f'host={host} dbname=app_state user=postgres',identity,'buddy_pg19_backup_test_1234')
            guard.acquire()
            with connect('app_state',autocommit=True) as intruder:
                intruder.execute("SET lock_timeout='500ms'")
                for query in ("INSERT INTO public.witness VALUES (0,'blocked')","SELECT nextval('public.witness_seq')"):
                    try: intruder.execute(query)
                    except psycopg.errors.LockNotAvailable: pass
                    else: raise RuntimeError('lock failed to block write')
                try: guard.check()
                except FenceError as e:
                    if 'unexpected source session' not in str(e): raise
                else: raise RuntimeError('unexpected admin session accepted')
                intruder.execute('CREATE TABLE public.privileged_drift (id integer)')
            try: guard.check()
            except FenceError as e:
                if 'catalog changed' not in str(e): raise
            else: raise RuntimeError('fresh observer missed catalog drift')
            with connect('app_state',autocommit=True) as admin:
                admin.execute('SELECT pg_terminate_backend(%s)',(guard.holder_pid,))
            try: guard.check()
            except psycopg.Error: pass
            else: raise RuntimeError('lost holder accepted')
            guard.close();guard=None
            if control.execute("SELECT datconnlimit FROM pg_database WHERE datname='app_state'").fetchone()[0] != 0:
                raise RuntimeError('admission unexpectedly reopened')
            print(f'{host}: identity_admission_and_quiescence_refusals=PASS multiple_backup_sessions_refused=PASS unsupported_objects_refused=PASS snapshot_dump=PASS locks_and_lock_loss=PASS unexpected_admin=PASS ddl_drift=PASS holder_loss=PASS admission_stays_closed=PASS',flush=True)
        finally:
            existing.close()
            if guard is not None: guard.close()
            control.execute('ALTER DATABASE app_state CONNECTION LIMIT -1')
