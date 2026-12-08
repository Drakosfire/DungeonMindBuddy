import sys,time
import psycopg
from lock_holder import LockHolder,SourceIdentity,FenceError
host=sys.argv[1]
c=psycopg.connect(host=host,dbname='postgres',user='postgres',autocommit=True)
c.execute("ALTER SYSTEM SET autovacuum = 'off'")
c.execute('SELECT pg_reload_conf()')
time.sleep(1)
c.execute('CREATE DATABASE witness')
d=psycopg.connect(host=host,dbname='witness',user='postgres',autocommit=True)
d.execute('CREATE TABLE public.witness (id int, value text)')
d.execute("INSERT INTO public.witness SELECT n,md5(n::text) FROM generate_series(1,300000) n")
d.execute('DELETE FROM public.witness WHERE id % 2 = 0')
d.close()
row=c.execute("SELECT d.oid::bigint,s.system_identifier::text,current_setting('server_version_num')::int FROM pg_database d, pg_control_system() s WHERE d.datname='witness'").fetchone()
c.execute('ALTER DATABASE witness CONNECTION LIMIT 0')
h=LockHolder(f'postgresql://postgres@{host}:5432/witness',SourceIdentity('witness',*row,'postgres'),'buddy_pg19_autovacuum_probe')
try:
 h.acquire()
 # A separate superuser session cannot run ordinary maintenance on the held
 # application table, even though it bypasses the database connection limit.
 with psycopg.connect(host=host,dbname='witness',user='postgres',autocommit=True) as maintenance:
  maintenance.execute("SET lock_timeout = '250ms'")
  for command in ('VACUUM public.witness', 'ANALYZE public.witness'):
   try: maintenance.execute(command)
   except psycopg.errors.LockNotAvailable: pass
   else: raise RuntimeError(f'{command} unexpectedly acquired the fenced table')
 h.check(allow_backup=False)
 print(f'{host}: vacuum_and_analyze_blocked_by_holder=PASS',flush=True)
 c.execute("ALTER SYSTEM SET autovacuum = 'on'")
 c.execute('SELECT pg_reload_conf()')
 deadline=time.monotonic()+90
 observed=0
 while time.monotonic()<deadline:
  try:
   h.check(allow_backup=False)
  except FenceError as e:
   if 'autovacuum worker' not in str(e): raise
   print(f'{host}: guard_observed_autovacuum_and_refused={e}',flush=True)
   observed=1
   break
  time.sleep(.01)
 if not observed: raise RuntimeError('no autovacuum worker observed by guard within deadline')
finally:
 h.close();c.close()
