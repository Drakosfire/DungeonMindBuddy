# Source in the owning GitHub Actions step so its EXIT trap covers the tests.
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends postgresql-16 postgresql-client-16
export PATH="/usr/lib/postgresql/16/bin:$PATH"
# Isolate the job from the system cluster and external image registries.
cluster="$(mktemp -d "$RUNNER_TEMP/buddy-postgres.XXXXXXXX")"
initdb -D "$cluster" -U dungeonmind --auth=trust --encoding=UTF8 --locale=C.UTF-8
pg_ctl -D "$cluster" -l "$cluster/server.log" -o "-h 127.0.0.1 -p 54329 -k $cluster" -w start
trap 'pg_ctl -D "$cluster" -m fast -w stop' EXIT
createdb -h 127.0.0.1 -p 54329 -U dungeonmind "$DMB_CI_APP_TEMPLATE_DATABASE"
