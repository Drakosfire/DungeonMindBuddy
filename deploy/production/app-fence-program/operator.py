"""Installed Buddy App-fence operator for reviewed data-only release packets."""

import os, json, subprocess, hashlib, fcntl, stat, time, secrets, datetime, re
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, quote, unquote
import dogfood_engine_transport as transport

ROOT = Path(__file__).resolve().parent
CFG = json.loads((ROOT / "release.json").read_text())
SERVICE = "buddy-buddy-1"
KEY = "DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL"
GKEY = "DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL"
D = ["docker", "--host", "unix:///var/run/docker.sock"]
ENV = {
    "PATH": "/usr/local/bin:/usr/bin:/bin",
    "HOME": "/tmp",
    "DOCKER_CONFIG": "/tmp/docker-config",
}
if not __debug__:
    raise RuntimeError("Buddy App-fence requires assertion checks")
SOURCE_SCHEMA = CFG["source_schema"]
TARGET_SCHEMA = CFG["target_schema"]
if (
    CFG.get("app_fence_protocol") != "buddy_app_fence_packet_v2"
    or not all(
        re.fullmatch(r"[0-9]{8}_[0-9]{4}", revision)
        for revision in (SOURCE_SCHEMA, TARGET_SCHEMA)
    )
    or SOURCE_SCHEMA >= TARGET_SCHEMA
):
    raise ValueError("Invalid installed App-fence schema transition")
OWNER = "app-fence-" + secrets.token_hex(8)
RELEASE_NAME = "buddy-dogfood" + TARGET_SCHEMA.split("_")[1]
RECOVERY_BOOT = 'from functools import wraps\nimport runpy\nimport sys\n\nfrom apps.live_control_server.routes import agent\nfrom apps.live_control_server.services.agent_turn_service import AgentTurnServiceError\n\noriginal_execute_agent_turn = agent.execute_agent_turn\n\n@wraps(original_execute_agent_turn)\ndef pause_agent_turn(body, *args, **kwargs):\n    raise AgentTurnServiceError(\n        "Buddy turns are paused during recovery. Saved replies and citations remain available.",\n        code="buddy_turn_recovery_paused", status_code=503, provider_dispatched=False,\n    )\n\nif sys.argv[1:2] != ["uvicorn"]:\n    raise SystemExit("Recovery requires the installed Uvicorn command.")\nagent.execute_agent_turn = pause_agent_turn\nsys.argv = sys.argv[1:]\nrunpy.run_module("uvicorn", run_name="__main__")\n'


def digest(x):
    return hashlib.sha256(
        json.dumps(x, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def run(args, *, env=None, data=None, ok=True, timeout=300):
    try:
        p = subprocess.run(
            args,
            input=data,
            text=True,
            env=env or ENV,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("bounded operation timed out") from None
    if ok and p.returncode:
        raise RuntimeError("bounded command failed exit=" + str(p.returncode))
    return p


def docker(*args, **kw):
    return run(D + list(args), **kw)


def inspect(x):
    return json.loads(docker("inspect", x).stdout)[0]


def networks(o):
    result = {}
    for n, v in o["NetworkSettings"]["Networks"].items():
        assert (
            not v.get("IPAMConfig") and not v.get("Links") and not v.get("DriverOpts")
        )
        result[n] = {
            "NetworkID": v["NetworkID"],
            "Aliases": v.get("Aliases") or [],
            "GwPriority": v.get("GwPriority", 0),
        }
    return result


def environment(o):
    return dict(x.split("=", 1) for x in o["Config"]["Env"])


def mounts(o):
    return sorted(
        (x["Type"], x["Source"], x["Destination"], x["RW"]) for x in o["Mounts"]
    )


def save(name, x):
    p = ROOT / name
    t = ROOT / (name + "." + secrets.token_hex(6) + ".next")
    fd = os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(x, f, sort_keys=True, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
        os.fchown(f.fileno(), ROOT.stat().st_uid, ROOT.stat().st_gid)
    os.replace(t, p)


def migration_password(text):
    value = text.rstrip("\r\n")
    assert value and "\n" not in value and "\r" not in value, (
        "APP migration credential unavailable or invalid"
    )
    return value


def meta(image, sha):
    # The dispatcher validates this sealed manifest under the deployment lock.
    guest_build = json.loads((ROOT / "manifest.json").read_text())["guest_build"]
    assert type(guest_build) is str and guest_build
    m = json.loads(docker("image", "inspect", image).stdout)[0]
    assert m["Id"] == image
    assert m["Config"]["Labels"]["org.opencontainers.image.revision"] == sha
    assert (
        m["Config"]["Labels"]["org.dungeonmindbuddy.guest-build"]
        == guest_build
    ), "App-fence image guest label differs from the approved packet"
    assert m["Config"]["User"] == "10001:10001"
    return m


def require_postgres_image():
    pin = CFG["postgres_image"]
    assert re.fullmatch(r"sha256:[0-9a-f]{64}", pin), (
        "Verify a full PostgreSQL image ID"
    )
    assert json.loads(docker("image", "inspect", pin).stdout)[0]["Id"] == pin
    return pin


def verify_production_postgres(service, network):
    app_dsn = environment(service)[KEY]
    container_name = urlsplit(app_dsn).hostname
    assert container_name == CFG["production_postgres_container"]
    current = inspect(container_name)
    assert current["State"]["Running"] and current["Image"] == require_postgres_image()
    query = """
import os, psycopg
with psycopg.connect(os.environ['DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL'],
                     options='-c default_transaction_read_only=on') as conn:
 print(conn.execute('SHOW server_version_num').fetchone()[0])
"""
    version = child(
        CFG["candidate_image"], {KEY: app_dsn}, code=query, network=network
    ).strip()
    assert version == CFG["postgres_server_version"], (
        "The source PostgreSQL version changed"
    )
    return version


def verify_backup_clients(server_version):
    """Require the backup image's selected clients to match the source major."""
    assert re.fullmatch(r"[0-9]{6}", server_version), "Invalid PostgreSQL server version"
    expected_major = int(server_version) // 10000
    code = """import json, subprocess
print(json.dumps({name: subprocess.run([name, '--version'], check=True,
    capture_output=True, text=True, timeout=10).stdout.strip()
    for name in ('pg_dump', 'pg_restore')}))
"""
    versions = json.loads(child(CFG["backup_tool"], {}, code=code, network="none"))
    assert type(versions) is dict and set(versions) == {"pg_dump", "pg_restore"}, (
        "Backup client version report is incomplete"
    )
    for name, version in versions.items():
        assert type(version) is str, "Invalid backup client version"
        match = re.fullmatch(
            re.escape(name) + r" \(PostgreSQL\) ([0-9]+)(?:\.[0-9]+)*(?:[ \t][^\r\n]*)?",
            version,
        )
        assert match and int(match.group(1)) == expected_major, (
            "Backup client major does not match the source PostgreSQL server"
        )
    return versions


def prepare():
    assert re.fullmatch(r"sha256:[0-9a-f]{64}", CFG["backup_tool"])
    assert inspect(CFG["backup_tool"])["Id"] == CFG["backup_tool"]
    old = inspect(SERVICE)
    assert (
        old["Image"] == CFG["old_image"]
        and old["State"]["Health"]["Status"] == "healthy"
    )
    assert (
        old["Config"]["Labels"]["org.opencontainers.image.revision"]
        == CFG["old_source"]
    )
    assert old["HostConfig"]["NetworkMode"] == "dmb-worldgraph-private-loopback"
    assert all(
        p["HostIp"] == "127.0.0.1"
        for ports in old["HostConfig"]["PortBindings"].values()
        for p in ports
    )
    assert set(old["NetworkSettings"]["Networks"]) == {
        "dmb-worldgraph-private-loopback",
        "dungeonmind-network",
    }
    plan = {
        "old_id": old["Id"],
        "old_image": old["Image"],
        "started_at": old["State"]["StartedAt"],
        "config_hash": digest(old["Config"]),
        "host_hash": digest(old["HostConfig"]),
        "canonical_host_hash": digest(transport.canonical_host(old["HostConfig"])),
        "mounts": mounts(old),
        "ports": old["HostConfig"]["PortBindings"],
        "network": old["HostConfig"]["NetworkMode"],
        "extra_hosts": old["HostConfig"].get("ExtraHosts") or [],
        "restart_policy": old["HostConfig"]["RestartPolicy"],
        "env_hash": digest(environment(old)),
        "network_endpoints": transport.payload(
            old,
            CFG["candidate_image"],
            meta(CFG["candidate_image"], CFG["candidate_source"]),
        )["NetworkingConfig"]["EndpointsConfig"],
        "networks": networks(old),
        "prepared": {},
    }
    plan["postgres_version"] = verify_production_postgres(old, plan["network"])
    plan["backup_client_versions"] = verify_backup_clients(plan["postgres_version"])
    for kind in ["candidate", "recovery"]:
        image = CFG[kind + "_image"]
        m = meta(image, CFG[kind + "_source"])
        body = transport.payload(old, image, m)
        if kind == "recovery":
            assert old["Config"].get("Entrypoint") in (None, []) and old["Config"][
                "Cmd"
            ] == [
                "uvicorn",
                "apps.live_control_server.hosted_worker:app",
                "--host",
                "0.0.0.0",
                "--port",
                "8000",
            ]
            assert (
                hashlib.sha256(RECOVERY_BOOT.encode()).hexdigest()
                == CFG["recovery_boot_sha256"]
            )
            body["Entrypoint"] = ["python", "-c", RECOVERY_BOOT]
        name = RELEASE_NAME + "-" + kind + "-" + image[7:19]
        existing = docker("inspect", name, ok=False)
        obj = (
            json.loads(existing.stdout)[0]
            if existing.returncode == 0
            else inspect(
                transport.request("POST", "/containers/create?name=" + name, body)["Id"]
            )
        )
        assert (
            not obj["State"]["Running"]
            and obj["Image"] == image
            and mounts(obj) == mounts(old)
        )
        assert transport.canonical_host(obj["HostConfig"]) == transport.canonical_host(
            old["HostConfig"]
        )
        assert obj["Config"] == {
            k: v for k, v in body.items() if k not in {"HostConfig", "NetworkingConfig"}
        }
        plan["prepared"][kind] = {
            "id": obj["Id"],
            "config_hash": digest(obj["Config"]),
            "host_hash": digest(obj["HostConfig"]),
            "canonical_host_hash": digest(transport.canonical_host(obj["HostConfig"])),
            "networks": networks(obj),
        }
    save("plan.json", plan)
    print("prepared_both_stopped=true; production_unchanged=true", flush=True)


def child(image, values, *, code=None, args=(), network, mounts=()):
    name = OWNER + "-helper-" + secrets.token_hex(4)
    flags = [
        "run",
        "--rm",
        "-i",
        "--name",
        name,
        "--label",
        "buddy.test.owner=" + OWNER,
        "--network",
        network,
        "--read-only",
        "--memory",
        "1g",
        "--pids-limit",
        "128",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--tmpfs",
        "/tmp:rw,nosuid,size=128m",
    ]
    save(
        name + "-owner.json",
        {
            "name": name,
            "owner": OWNER,
            "image": image,
            "closure": "unknown_until_verified_absent",
        },
    )
    for k in values:
        flags += ["--env", k]
    for source, target, rw in mounts:
        flags += [
            "--mount",
            "type=bind,src=" + source + ",dst=" + target + ("" if rw else ",readonly"),
        ]
    if code is not None:
        flags += ["--entrypoint", "python"]
    try:
        p = docker(
            *flags,
            image,
            *(["-"] if code is not None else args),
            env=dict(ENV, **values),
            data=code,
            ok=False,
        )
        if p.returncode:
            text = p.stdout + "\n" + p.stderr
            for value in values.values():
                if value:
                    text = text.replace(value, "REDACTED")
                    password = urlsplit(value).password if "://" in value else None
                    if password:
                        text = text.replace(unquote(password), "REDACTED")
            save(name + "-failure.json", {"exit": p.returncode, "diagnostic": text})
            raise RuntimeError("isolated operation failed exit=" + str(p.returncode))
        return p.stdout
    finally:
        ids = docker(
            "ps",
            "-aq",
            "--filter",
            "name=^/" + name + "$",
            "--filter",
            "label=buddy.test.owner=" + OWNER,
        ).stdout.split()
        if ids:
            save(
                name + "-closure.json",
                {
                    "name": name,
                    "ids": ids,
                    "closure": "unknown_manual_inspection_required",
                },
            )
            raise RuntimeError(
                "Named helper remains; inspect exact owned worker before retry"
            )
        assert not docker(
            "ps", "-aq", "--filter", "name=^/" + name + "$"
        ).stdout.split()
        save(name + "-closure.json", {"name": name, "closure": "verified_absent"})


SNAP = """import hashlib,os,json,psycopg
from dataclasses import asdict
from alembic.script import ScriptDirectory
from alembic.util import CommandError
from application_state import cli
from application_state.authority import _DOMAIN_TABLES,_fingerprint_table,DomainFingerprint
url=os.environ['DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL']
def recovery_schema_required(current):
 if current is None: raise RuntimeError('Missing App schema in recovery snapshot')
 script = ScriptDirectory.from_config(cli.alembic_config())
 pending = [current]
 seen = set()
 while pending:
  revision = pending.pop()
  if revision is None or revision in seen: continue
  if revision == '20261202_0225': return True
  seen.add(revision)
  try: node = script.get_revision(revision)
  except CommandError:
   # This exact old serving stamp is admitted by the separately validated
   # App-lineage bridge and predates the recovery episode migration.
   if revision == '20261130_0221': continue
   raise
  if node is None: raise RuntimeError('Unknown App schema in recovery snapshot')
  parents = node.down_revision
  pending.extend(parents if isinstance(parents, tuple) else [parents])
 return False
def snapshot():
 wanted={'content.work_object','content.work_revision','content.working_copy','agent.conversation','agent.turn','agent.turn_reference','agent.turn_rules_execution'}
 with psycopg.connect(url,options='-c default_transaction_read_only=on') as c:
  c.isolation_level=psycopg.IsolationLevel.REPEATABLE_READ
  domains = [spec for spec in _DOMAIN_TABLES if spec[0] in wanted]
  domains += [
      ('agent.command_receipt', 'agent.command_receipt', 'world_id, command_id'),
      ('agent.import_receipt', 'agent.import_receipt', 'world_id, source_import_key'),
      ('mechanics_revision.purge', 'mechanics_revision.purge', 'statblock_id'),
      ('mechanics_revision.pdf_portrait', 'mechanics_revision.pdf_portrait', 'statblock_id, review_id'),
      ('combat.scene_template_version', 'combat.scene_template_version', 'encounter_id, revision'),
  ]
  result = [asdict(_fingerprint_table(c, *spec)) for spec in domains]
  recovery = [('agent.recovery_episode','agent.recovery_episode','episode_id'),
              ('agent.recovery_attempt','agent.recovery_attempt','attempt_id')]
  present = [c.execute('SELECT to_regclass(%s)', (table,)).fetchone()[0] is not None
             for _,table,_ in recovery]
  required = recovery_schema_required(cli._revision_from_connection(c))
  if any(present) and not all(present):
   raise RuntimeError('Incomplete recovery accounting schema')
  if not any(present) and required:
   raise RuntimeError('Recovery accounting schema is missing')
  for domain,table,order in recovery:
   item = (_fingerprint_table(c,domain,table,order) if all(present)
           else DomainFingerprint(domain,0,hashlib.sha256(b'').hexdigest()))
   result.append(asdict(item))
  return result
"""
MIGRATE = (
    SNAP
    + "EXPECTED_SOURCE = "
    + repr(SOURCE_SCHEMA)
    + "\nEXPECTED_TARGET = "
    + repr(TARGET_SCHEMA)
    + "\n"
    + """
current, head = cli._current_and_head(url)
assert current in (EXPECTED_SOURCE, EXPECTED_TARGET) and head == EXPECTED_TARGET
before = snapshot()
cli.upgrade_to_head()
cli.assert_at_head()
assert before == snapshot()
print(json.dumps({'head': cli._alembic_head(), 'domains': len(before), 'targeted_rows_unchanged': True}))
"""
)

OLD_READER_PROOF = (
    "EXPECTED_SOURCE = "
    + repr(SOURCE_SCHEMA)
    + "\nEXPECTED_TARGET = "
    + repr(TARGET_SCHEMA)
    + "\n"
    + 'from application_state import cli\nfrom application_state.config import load_runtime_dsn\nfrom application_state.errors import ApplicationStateMigrationError\nassert cli._alembic_head() == EXPECTED_SOURCE\nassert cli._read_current_revision(load_runtime_dsn()) == EXPECTED_TARGET\ntry:\n    cli.assert_at_head()\nexcept ApplicationStateMigrationError:\n    print("INSTALLED_OLD_READER_FENCED")\nelse:\n    raise AssertionError("Predecessor incorrectly accepted the target schema")\n'
)
RECOVERY_READER_PROOF = (
    "EXPECTED_TARGET = "
    + repr(TARGET_SCHEMA)
    + "\n"
    + 'from functools import wraps\nimport runpy\nimport sys\n\nfrom apps.live_control_server.routes import agent\nfrom apps.live_control_server.services.agent_turn_service import AgentTurnServiceError\n\noriginal_execute_agent_turn = agent.execute_agent_turn\n\n@wraps(original_execute_agent_turn)\ndef pause_agent_turn(body, *args, **kwargs):\n    raise AgentTurnServiceError(\n        "Buddy turns are paused during recovery. Saved replies and citations remain available.",\n        code="buddy_turn_recovery_paused", status_code=503, provider_dispatched=False,\n    )\n\nfrom uuid import uuid4\nfrom application_state import cli\nfrom application_state.agent_conversation import AgentConversationService, types as t\n\ncli.assert_at_head()\nassert cli._alembic_head() == EXPECTED_TARGET\nworld = "app-fence-forward-check-" + uuid4().hex\nservice = AgentConversationService()\nreceipt = service.new_conversation(t.ConversationCommand(world_id=world, command_id=uuid4(),\n    expected_pointer_revision=0, expected_active_conversation_id=None))\nassert service.get_conversation(world, receipt.conversation_id).conversation_id == receipt.conversation_id\ntry:\n    pause_agent_turn(None)\nexcept AgentTurnServiceError as error:\n    assert error.code == "buddy_turn_recovery_paused" and error.provider_dispatched is False\nelse:\n    raise AssertionError("Recovery allowed a new Buddy turn")\nprint("INSTALLED_RECOVERY_READER_AND_RESTORE_OK")\n'
)


def final_rehearsal(backup, *, receipt="accepted-final-rehearsal.json"):
    # Restore only the chosen archive, on a network with no production attachment.
    verify = (
        "EXPECTED_SOURCE = "
        + repr(SOURCE_SCHEMA)
        + "\n"
        + """
import hashlib, json
from pathlib import Path
dump = Path('/backup/app.dump')
with dump.open('rb') as stream:
    checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
assert checksum == Path('/backup/app.dump.sha256').read_text().split()[0]
fingerprint = json.loads(Path('/backup/app.dump.fingerprint.json').read_text())
assert fingerprint['alembic_current'] == fingerprint['alembic_head'] == EXPECTED_SOURCE
print(json.dumps({'sha256': checksum, 'fingerprint': fingerprint['digest']}))
"""
    )
    archive = json.loads(
        child(
            CFG["backup_tool"],
            {},
            code=verify,
            network="none",
            mounts=[(backup, "/backup", False)],
        )
    )
    owner_label = "buddy.test.owner=" + OWNER
    network = OWNER + "-restore-net"
    database = OWNER + "-restore-pg"
    password = secrets.token_hex(24)
    proof = {
        "archive_sha256": archive["sha256"],
        "source_fingerprint": archive["fingerprint"],
    }
    values = {
        KEY: f"postgresql://postgres:{password}@{database}:5432/dmb_app_rehearsal"
    }
    postgres_image = require_postgres_image()
    try:
        docker("network", "create", "--internal", "--label", owner_label, network)
        database_id = docker(
            "run",
            "--rm",
            "-d",
            "--pull",
            "never",
            "--name",
            database,
            "--label",
            owner_label,
            "--network",
            network,
            "--env",
            "POSTGRES_PASSWORD",
            "--env",
            "POSTGRES_DB=dmb_app_rehearsal",
            "--memory",
            "1200m",
            "--pids-limit",
            "128",
            postgres_image,
            env=dict(ENV, POSTGRES_PASSWORD=password),
        ).stdout.strip()
        restored_db = inspect(database_id)
        assert restored_db["Config"]["Labels"]["buddy.test.owner"] == OWNER
        assert restored_db["Image"] == postgres_image
        for _ in range(80):
            ready = docker(
                "exec",
                database_id,
                "pg_isready",
                "-h",
                "127.0.0.1",
                "-U",
                "postgres",
                "-d",
                "dmb_app_rehearsal",
                ok=False,
                timeout=12,
            )
            if ready.returncode == 0:
                break
            time.sleep(0.25)
        else:
            raise RuntimeError("Isolated rehearsal PostgreSQL did not become ready")
        server_version = docker(
            "exec",
            database_id,
            "psql",
            "-X",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "postgres",
            "-d",
            "dmb_app_rehearsal",
            "-Atc",
            "SHOW server_version_num",
        ).stdout.strip()
        assert server_version == CFG["postgres_server_version"], (
            "PostgreSQL rehearsal is not on the source version"
        )
        proof.update(
            postgres_image=postgres_image, postgres_server_version=server_version
        )
        restored = child(
            CFG["backup_tool"],
            values,
            args=(
                "restore",
                "--backup",
                "/backup/app.dump",
                "--timeout-seconds",
                "90",
                "--expect-sha256",
                archive["sha256"],
            ),
            network=network,
            mounts=[(backup, "/backup", False)],
        )
        assert (
            "READY: backup SHA-256 verified; restored fingerprint matches expected"
            in restored
        )
        proof["restore_and_fingerprint_parity"] = True
        migration = json.loads(
            child(CFG["candidate_image"], values, code=MIGRATE, network=network)
            .strip()
            .splitlines()[-1]
        )
        assert migration == {
            "head": TARGET_SCHEMA,
            "domains": 14,
            "targeted_rows_unchanged": True,
        }
        proof.update(migration)
        old = child(CFG["old_image"], values, code=OLD_READER_PROOF, network=network)
        assert "INSTALLED_OLD_READER_FENCED" in old
        recovery = child(
            CFG["recovery_image"], values, code=RECOVERY_READER_PROOF, network=network
        )
        assert "INSTALLED_RECOVERY_READER_AND_RESTORE_OK" in recovery
        proof.update(old_reader_refused=True, recovery_read_restore_ok=True)
    finally:
        # Only containers with this run's owner label may be stopped. A helper left
        # by an interrupted Docker client is treated as uncertain until absent.
        for identifier in docker(
            "ps", "-aq", "--filter", "label=" + owner_label
        ).stdout.split():
            assert inspect(identifier)["Config"]["Labels"]["buddy.test.owner"] == OWNER
            docker("stop", "--time", "12", identifier, ok=False, timeout=22)
        # docker stop can return before automatic removal has completed.
        deadline = time.monotonic() + 5
        while (remaining := deadline - time.monotonic()) > 0:
            if not docker(
                "ps", "-aq", "--filter", "label=" + owner_label, timeout=remaining
            ).stdout.split():
                break
            time.sleep(min(0.25, max(0, deadline - time.monotonic())))
        else:
            raise RuntimeError("Owned rehearsal containers remain after stop")
        networks = docker(
            "network", "ls", "-q", "--filter", "label=" + owner_label
        ).stdout.split()
        for identifier in networks:
            observed = json.loads(docker("network", "inspect", identifier).stdout)[0]
            assert (
                observed["Name"] == network
                and observed["Labels"]["buddy.test.owner"] == OWNER
            )
            assert observed["Internal"] and not observed["Containers"]
            docker("network", "rm", identifier)
        assert not docker(
            "network", "ls", "-q", "--filter", "label=" + owner_label
        ).stdout.strip()
    proof["owned_workers_closed"] = True
    save(receipt, proof)
    return proof


def protected_snapshot(admin, network):
    snapshot = json.loads(
        child(
            CFG["candidate_image"], {KEY: admin},
            code=SNAP + "print(json.dumps(snapshot()))", network=network,
        ).strip().splitlines()[-1]
    )
    assert len(snapshot) == 14, "Incomplete protected App snapshot"
    return snapshot


def require_preserved_rows(admin, network, expected_digest):
    assert expected_digest is not None, "Missing pre-migration App snapshot"
    assert digest(protected_snapshot(admin, network)) == expected_digest, (
        "Protected App rows differ from the pre-migration snapshot"
    )


def capture_app_backup(admin, graph_dsn, network, *, purpose):
    assert purpose in {"preflight", "final"}
    backup = "/srv/dungeonmindbuddy/backups/" + OWNER + "-" + purpose
    mkdir = (
        "import os\np='/backup/"
        + OWNER
        + "-" + purpose + "'\nos.mkdir(p,0o700);os.chown(p,10001,10001)\n"
    )
    docker(
        "run",
        "--rm",
        "--network",
        "none",
        "--read-only",
        "--memory",
        "128m",
        "--pids-limit",
        "32",
        "--user",
        "0:0",
        "--cap-drop",
        "ALL",
        "--cap-add",
        "CHOWN",
        "--cap-add",
        "DAC_OVERRIDE",
        "--security-opt",
        "no-new-privileges",
        "--mount",
        "type=bind,src=/srv/dungeonmindbuddy/backups,dst=/backup",
        "--entrypoint",
        "python",
        CFG["candidate_image"],
        "-c",
        mkdir,
    )
    child(
        CFG["backup_tool"],
        {KEY: admin, GKEY: graph_dsn},
        args=("backup", "--out", "/backup/app.dump"),
        network=network,
        mounts=[(backup, "/backup", True)],
    )
    return backup


def run_preflight(admin, graph_dsn, network):
    backup = capture_app_backup(admin, graph_dsn, network, purpose="preflight")
    proof = final_rehearsal(backup, receipt="accepted-preflight-rehearsal.json")
    assert proof["head"] == TARGET_SCHEMA and proof["owned_workers_closed"] is True
    return proof


def apply():
    qualification = json.loads((ROOT / "qualification.json").read_text())
    gate = CFG["preflight"]
    plan = json.loads((ROOT / "plan.json").read_text())
    assert (
        qualification["status"] == "accepted"
        and gate["source_review"] == "PASS"
        and gate["operator_review"] == "PASS"
    )
    for key in (
        "candidate_id",
        "candidate_revision",
        "recovery_id",
        "recovery_revision",
    ):
        source = {
            "candidate_id": "candidate_image",
            "candidate_revision": "candidate_source",
            "recovery_id": "recovery_image",
            "recovery_revision": "recovery_source",
        }[key]
        assert qualification[key] == CFG[source]
    assert (
        qualification["source_schema"] == SOURCE_SCHEMA
        and qualification["target_schema"] == TARGET_SCHEMA
    )
    assert qualification["evidence_sha256"] == gate["evidence_sha256"]
    assert gate["focused_source_verified"] is True
    assert (
        gate["full_release_qualification"] == "verified_exact_image_and_migration_scope"
    )
    old = inspect(SERVICE)
    assert (
        old["Id"] == plan["old_id"]
        and old["Image"] == CFG["old_image"]
        and old["State"]["StartedAt"] == plan["started_at"]
        and old["State"]["Health"]["Status"] == "healthy"
    )
    assert (
        digest(old["Config"]) == plan["config_hash"]
        and digest(old["HostConfig"]) == plan["host_hash"]
    )
    assert networks(old) == plan["networks"]
    for kind in ["candidate", "recovery"]:
        meta(CFG[kind + "_image"], CFG[kind + "_source"])
        p = plan["prepared"][kind]
        o = inspect(p["id"])
        assert (
            not o["State"]["Running"]
            and digest(o["Config"]) == p["config_hash"]
            and digest(o["HostConfig"]) == p["host_hash"]
            and networks(o) == p["networks"]
        )
    assert verify_production_postgres(old, plan["network"]) == plan["postgres_version"]
    env = environment(old)
    parsed = urlsplit(env[KEY])
    assert (
        parsed.username == "dmb_app_runtime"
        and parsed.path == "/dmb_app"
        and not parsed.query
        and not parsed.fragment
    )
    assert urlsplit(env[GKEY]).username == "dmb_graph_runtime" and env[KEY] != env[GKEY]
    password = migration_password(
        Path("/srv/dungeonmindbuddy/secrets/app_migrator.password").read_text()
    )
    admin = urlunsplit(
        (
            parsed.scheme,
            quote("dmb_app_migrator", safe="")
            + ":"
            + quote(password, safe="")
            + "@"
            + parsed.hostname
            + (":" + str(parsed.port) if parsed.port else ""),
            parsed.path,
            "",
            "",
        )
    )

    def schema():
        return child(
            CFG["candidate_image"],
            {KEY: env[KEY]},
            code="import os,psycopg\nwith psycopg.connect(os.environ['DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL']) as c:print(__import__('json').dumps(sorted(r[0] for r in c.execute('select version_num from application_state.schema_migrations').fetchall())))",
            network=plan["network"],
        ).strip()

    def heads():
        return json.loads(schema())

    def require_runtime_connections_closed():
        code = "import os,json,time,psycopg\nwith psycopg.connect(os.environ['DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL'],autocommit=True,options='-c default_transaction_read_only=on') as c:\n for _ in range(20):\n  count=c.execute(\"select count(*) from pg_stat_activity where datname=current_database() and usename='dmb_app_runtime'\").fetchone()[0]\n  if count==0:break\n  time.sleep(.25)\n else:raise AssertionError('Runtime database connections remain; manual inspection required')\nprint(json.dumps({'runtime_connections':0}))"
        proof = json.loads(
            child(
                CFG["candidate_image"], {KEY: admin}, code=code, network=plan["network"]
            )
        )
        assert proof == {"runtime_connections": 0}

    assert heads() == [SOURCE_SCHEMA]
    size = int(
        child(
            CFG["candidate_image"],
            {KEY: admin},
            code="import os,psycopg\nwith psycopg.connect(os.environ['DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL']) as c:print(c.execute('select pg_database_size(current_database())').fetchone()[0])",
            network=plan["network"],
        ).strip()
    )
    docker_root = docker("info", "--format", "{{.DockerRootDir}}").stdout.strip()
    assert docker_root.startswith("/")
    capacity = docker(
        "run",
        "--rm",
        "--network",
        "none",
        "--read-only",
        "--memory",
        "128m",
        "--pids-limit",
        "32",
        "--user",
        "0:0",
        "--cap-drop",
        "ALL",
        "--mount",
        "type=bind,src=/srv/dungeonmindbuddy/backups,dst=/backups,readonly",
        "--mount",
        "type=bind,src=" + docker_root + ",dst=/docker-root,readonly",
        "--entrypoint",
        "df",
        CFG["candidate_image"],
        "-Pk",
        "/backups",
        "/docker-root",
    ).stdout.splitlines()[1:]
    assert len(capacity) == 2 and size > 0
    rows = [line.split() for line in capacity]
    backup_free = int(rows[0][3]) * 1024
    docker_free = int(rows[1][3]) * 1024
    reserve = 8 * 1024**3
    if rows[0][0] == rows[1][0]:
        assert min(backup_free, docker_free) >= reserve + 9 * size + 3 * 1024**3
    else:
        assert (
            backup_free >= reserve + 4 * size + 1024**3
            and docker_free >= reserve + 5 * size + 2 * 1024**3
        )
    preflight = run_preflight(admin, env[GKEY], plan["network"])
    current = inspect(SERVICE)
    assert (
        current["Id"] == old["Id"]
        and current["State"]["StartedAt"] == plan["started_at"]
        and current["State"]["Health"]["Status"] == "healthy"
        and digest(current["Config"]) == plan["config_hash"]
        and digest(current["HostConfig"]) == plan["host_hash"]
        and networks(current) == plan["networks"]
        and heads() == [SOURCE_SCHEMA]
    ), "Production changed during preflight"
    print("BUDDY_APP_PREFLIGHT_PASSED", CFG["candidate_source"], CFG["candidate_image"], flush=True)
    child(
        CFG["candidate_image"],
        {KEY: env[KEY]},
        code="import os,psycopg\nwith psycopg.connect(os.environ['DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL']) as c:\n c.read_only=True\n assert c.execute(\"select count(*) from agent.turn where status in ('accepted','running') and (claim_expires_at>clock_timestamp() or accepted_at>clock_timestamp()-interval '5 minutes')\").fetchone()[0]==0,'active agent claims'\n",
        network=plan["network"],
    )
    record = {
        "phase": "drain_intent",
        "preflight_restore": preflight,
        "old_id": old["Id"],
        "candidate_image": CFG["candidate_image"],
        "recovery_image": CFG["recovery_image"],
    }
    save("journal.json", record)
    known = {
        plan["old_id"]: (CFG["old_image"], plan["config_hash"]),
        **{
            p["id"]: (CFG[kind + "_image"], p["config_hash"])
            for kind, p in plan["prepared"].items()
        },
    }

    def owned_service(*, allow_missing=False):
        probe = docker("inspect", SERVICE, ok=False)
        if probe.returncode:
            assert allow_missing and record.get("name_transfer_old_id") in known, (
                "unexplained missing service name"
            )
            return None
        current = json.loads(probe.stdout)[0]
        assert current["Id"] in known, "unknown service identity; leave untouched"
        expected_image, expected_config = known[current["Id"]]
        assert (
            current["Image"] == expected_image
            and digest(current["Config"]) == expected_config
        )
        host = dict(current["HostConfig"])
        host["RestartPolicy"] = plan["restart_policy"]
        assert transport.canonical_host(host) == transport.canonical_host(
            old["HostConfig"]
        )
        assert mounts(current) == [tuple(x) for x in plan["mounts"]]
        expected_networks = plan["networks"]
        if current["State"]["StartedAt"].startswith("0001-"):
            matches = [p for p in plan["prepared"].values() if p["id"] == current["Id"]]
            assert len(matches) == 1
            expected_networks = matches[0]["networks"]
        assert networks(current) == expected_networks, (
            "network attachment drift; leave untouched"
        )
        return current

    def drain(obj):
        current = owned_service()
        assert current["Id"] == obj["Id"]
        if not current["State"]["Running"]:
            return
        obj = current
        since = datetime.datetime.now(datetime.timezone.utc).isoformat()
        docker("update", "--restart=no", obj["Id"])
        docker("kill", "--signal", "SIGTERM", obj["Id"])
        for _ in range(300):
            obj = inspect(obj["Id"])
            if not obj["State"]["Running"]:
                break
            time.sleep(2)
        else:
            raise RuntimeError("graceful drain timed out; no forced service kill")
        assert not obj["State"].get("OOMKilled") and obj["State"]["ExitCode"] in (
            0,
            143,
        )
        output = docker("logs", "--since", since, obj["Id"])
        assert (
            "Application shutdown complete" in output.stdout + output.stderr
            and "Finished server process" in output.stdout + output.stderr
        )
        record.setdefault("cleanly_drained_ids", []).append(obj["Id"])
        save("journal.json", record)

    def start(kind):
        p = plan["prepared"][kind]
        obj = inspect(p["id"])
        assert (
            not obj["State"]["Running"]
            and digest(obj["Config"]) == p["config_hash"]
            and digest(obj["HostConfig"]) == p["host_hash"]
            and networks(obj) == p["networks"]
        )
        current = owned_service(allow_missing=True)
        if current is not None:
            assert not current["State"]["Running"]
            record["name_transfer_old_id"] = current["Id"]
            save("journal.json", record)
            docker(
                "rename", current["Id"], RELEASE_NAME + "-stopped-" + current["Id"][:12]
            )
        docker("rename", obj["Id"], SERVICE)
        docker("start", obj["Id"])
        for _ in range(90):
            actual = inspect(obj["Id"])
            assert actual["Image"] == CFG[kind + "_image"]
            if actual["State"].get("Health", {}).get("Status") == "healthy":
                assert (
                    digest(actual["Config"]) == p["config_hash"]
                    and digest(transport.canonical_host(actual["HostConfig"]))
                    == p["canonical_host_hash"]
                    and mounts(actual) == [tuple(x) for x in plan["mounts"]]
                )
                assert (
                    actual["HostConfig"]["PortBindings"] == plan["ports"]
                    and digest(environment(actual)) == plan["env_hash"]
                )
                assert networks(actual) == plan["networks"]
                return actual
            time.sleep(2)
        raise RuntimeError("replacement did not become healthy")

    try:
        drain(old)
        record["phase"] = "drained"
        save("journal.json", record)
        before = protected_snapshot(admin, plan["network"])
        record["pre_migration_snapshot_sha256"] = digest(before)
        save("journal.json", record)
        backup = capture_app_backup(admin, env[GKEY], plan["network"], purpose="final")
        record["backup"] = backup
        save("journal.json", record)
        proof = final_rehearsal(backup)
        assert proof["head"] == TARGET_SCHEMA
        record["fresh_restore"] = proof
        save("journal.json", record)
        require_preserved_rows(admin, plan["network"], record["pre_migration_snapshot_sha256"])
        current = owned_service()
        assert (
            current["Id"] == old["Id"]
            and not current["State"]["Running"]
            and current["Id"] in record.get("cleanly_drained_ids", [])
        )
        assert environment(current)[KEY] == env[KEY]
        assert (
            verify_production_postgres(current, plan["network"])
            == plan["postgres_version"]
        )
        require_runtime_connections_closed()
        assert heads() == [SOURCE_SCHEMA]
        record["phase"] = "migration_intent"
        save("journal.json", record)
        migration = json.loads(
            child(
                CFG["candidate_image"],
                {KEY: admin},
                code=MIGRATE,
                network=plan["network"],
            )
            .strip()
            .splitlines()[-1]
        )
        assert migration["targeted_rows_unchanged"]
        assert heads() == [TARGET_SCHEMA]
        require_preserved_rows(admin, plan["network"], record["pre_migration_snapshot_sha256"])
        child(
            CFG["candidate_image"],
            {KEY: env[KEY]},
            code="from application_state import cli;cli.assert_at_head()",
            network=plan["network"],
        )
        record["phase"] = "migrated"
        save("journal.json", record)
        actual = start("candidate")
        record.update(phase="candidate_healthy", new_id=actual["Id"])
        save("journal.json", record)
        print(
            "candidate_healthy=true; final_APP_backup_same_clone_restore_and_targeted_rows_preserved=true; signed_in_app_acceptance_required=true",
            flush=True,
        )
    except BaseException as error:
        import signal

        for signum in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
            signal.signal(signum, signal.SIG_IGN)
        record.update(phase="failed", error_type=type(error).__name__)
        save("journal.json", record)
        try:
            pending = docker(
                "ps", "-aq", "--filter", "label=buddy.test.owner=" + OWNER
            ).stdout.split()
            if pending:
                record["pending_helper_ids"] = pending
                raise RuntimeError(
                    "Owned helper closure unknown; no further production action"
                )
            current = owned_service(allow_missing=True)
            current_heads = heads()
            if current_heads == [SOURCE_SCHEMA]:
                original = inspect(old["Id"])
                assert current is not None and current["Id"] == original["Id"]
                assert not original["State"]["Running"] and original[
                    "Id"
                ] in record.get("cleanly_drained_ids", []), (
                    "Old service drain unverified; manual inspection required"
                )
                assert not original["State"].get("OOMKilled") and original["State"][
                    "ExitCode"
                ] in (0, 143)
                docker("start", original["Id"])
                policy = plan["restart_policy"]
                restart = policy["Name"] + (
                    ":" + str(policy["MaximumRetryCount"])
                    if policy["Name"] == "on-failure" and policy["MaximumRetryCount"]
                    else ""
                )
                docker("update", "--restart=" + restart, original["Id"])
                for _ in range(90):
                    original = inspect(old["Id"])
                    if original["State"].get("Health", {}).get("Status") == "healthy":
                        break
                    time.sleep(2)
                else:
                    raise RuntimeError("predecessor restart did not recover health")
                assert (
                    digest(original["Config"]) == plan["config_hash"]
                    and digest(transport.canonical_host(original["HostConfig"]))
                    == plan["canonical_host_hash"]
                    and networks(original) == plan["networks"]
                )
                record["recovery"] = "predecessor_restarted_healthy_schema_unchanged"
            elif tuple(current_heads) in {(TARGET_SCHEMA,)}:
                if current is not None:
                    drain(current)
                checked = owned_service(allow_missing=True)
                assert checked is None or not checked["State"]["Running"]
                if checked is not None and checked["Id"] != old["Id"]:
                    assert checked["Id"] in {
                        p["id"] for p in plan["prepared"].values()
                    }, "Unknown stopped replacement"
                require_runtime_connections_closed()
                # The target head may already have committed when migration parity fails.
                # Re-running a migration at head would compare changed rows to themselves.
                require_preserved_rows(
                    admin, plan["network"], record.get("pre_migration_snapshot_sha256")
                )
                actual = start("recovery")
                record.update(recovery="forward_recovery_healthy", new_id=actual["Id"])
            else:
                record["recovery"] = "manual_forward_recovery_required"
        except BaseException as recovery_error:
            record.update(
                recovery="manual_forward_recovery_required",
                recovery_error_type=type(recovery_error).__name__,
            )
        save("journal.json", record)
        raise


class ReleaseInterrupted(BaseException):
    pass


def interrupted(signum, frame):
    raise ReleaseInterrupted()


def main(mode):
    assert CFG.get("status") == "ACTIONS_PREFLIGHT_AND_FINAL_ARCHIVE_REQUIRED", (
        "Actions preflight and mandatory final-archive gate required"
    )
    import signal

    path = "/run/lock/buddy-production-deploy.lock"
    actual, expected = os.fstat(9), os.stat(path)
    assert os.environ.get("BUDDY_DEPLOY_LOCK_HELD") == "1" and stat.S_ISREG(
        actual.st_mode
    )
    assert (actual.st_dev, actual.st_ino) == (expected.st_dev, expected.st_ino)
    fcntl.flock(9, fcntl.LOCK_EX | fcntl.LOCK_NB)
    for signum in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, interrupted)
    if mode == "prepare":
        prepare()
    elif mode == "apply":
        apply()
    else:
        raise ValueError("unknown bounded release operation")


if __name__ == "__main__":
    import sys

    try:
        main(sys.argv[1])
    except BaseException as error:
        print(
            "STOP: " + type(error).__name__ + "; protected journal retained", flush=True
        )
        raise SystemExit(1)
