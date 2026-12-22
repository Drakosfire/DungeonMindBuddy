"""Owned loopback PostgreSQL templates for the ordinary conversation benchmark."""

from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
from xml.etree import ElementTree
from time import monotonic, sleep
from unittest.mock import patch

import psycopg
from psycopg import sql

from evals.buddy_benchmark.cohort_capture import (
    APP_DSN,
    CORE_DSN,
    require_read_only_core,
)
from evals.buddy_benchmark.disposable_database import (
    _identity,
    disposable_benchmark_database,
)

IMAGE = "sha256:9b05db12a35460fff0587e009f9326e414a53e9484555547f96d214a2ba98ef7"
SEED = "3fb0b807a003a47c7f010e33de488be3001c318495303d0f1e6d0e4561894049"
CORE = "a27f6e7bec4b48e9445cfa44354b909d0c5e5e90"


def verified_seed(folder):
    raw = (folder / "seed.json").read_bytes()
    if sha256(raw).hexdigest() != SEED:
        raise ValueError("Unreviewed fixture")
    seed = json.loads(raw)
    dumps = {name: (folder / (name + ".dump")).read_bytes() for name in ("app", "core")}
    if {k: sha256(v).hexdigest() for k, v in dumps.items()} != seed["dumps"]:
        raise ValueError("Changed fixture dump")
    return seed, dumps


def docker(*args, **kwargs):
    return (
        subprocess.check_output(
            ["docker", "--host", "unix:///var/run/docker.sock", *args], **kwargs
        )
        .decode()
        .strip()
    )


@contextmanager
def cluster():
    password = secrets.token_hex(24)
    cid = docker(
        "run",
        "--rm",
        "--pull=never",
        "-d",
        "--tmpfs",
        "/var/lib/postgresql/data:rw,size=3g",
        "-p",
        "127.0.0.1::5432",
        "-e",
        "POSTGRES_PASSWORD",
        "-e",
        "POSTGRES_DB=think_seed",
        IMAGE,
        env=dict(os.environ, POSTGRES_PASSWORD=password),
    )
    if not re.fullmatch("[a-f0-9]{64}", cid):
        raise ValueError("Missing disposable container identity")
    try:
        address = docker("port", cid, "5432/tcp")
        if not re.fullmatch(r"127\.0\.0\.1:[0-9]+", address):
            raise ValueError("Unexpected database binding")
        port = int(address.split(":")[1])
        base = f"postgresql://postgres:{password}@{address}/"
        deadline = monotonic() + 30
        while True:
            try:
                with psycopg.connect(base + "postgres", connect_timeout=2) as conn:
                    identity = _identity(conn, "think_seed")
                if identity:
                    break
            except psycopg.OperationalError:
                pass
            if monotonic() >= deadline:
                raise RuntimeError("Local PostgreSQL did not start")
            sleep(0.1)
        pin = dict(
            host="127.0.0.1",
            port=port,
            database="think_seed",
            oid=identity[0],
            system_identifier=identity[1],
        )
        yield cid, base, pin
    finally:
        docker("stop", cid)


def reader(url):
    password = secrets.token_hex(24)
    with psycopg.connect(url) as conn:
        conn.execute(
            sql.SQL("CREATE ROLE reader LOGIN PASSWORD {}").format(
                sql.Literal(password)
            )
        )
        conn.execute("ALTER ROLE reader SET default_transaction_read_only=on")
        conn.execute("GRANT EXECUTE ON FUNCTION pg_control_system() TO reader")
        for (schema,) in conn.execute(
            "SELECT nspname FROM pg_namespace WHERE nspname !~ '^pg_' AND nspname <> 'information_schema'"
        ):
            for stmt in (
                "GRANT USAGE ON SCHEMA {} TO reader",
                "GRANT SELECT ON ALL TABLES IN SCHEMA {} TO reader",
            ):
                conn.execute(sql.SQL(stmt).format(sql.Identifier(schema)))
    dsn = f"postgresql://reader:{password}@" + url.split("@", 1)[1]
    require_read_only_core(dsn)
    return dsn


def restore(cid, pin, data):
    docker(
        "exec",
        "-i",
        cid,
        "pg_restore",
        "--no-owner",
        "--no-acl",
        "--exit-on-error",
        "-U",
        "postgres",
        "-d",
        pin["database"],
        input=data,
    )


def verify_migrations(root):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

    if git("rev-parse", "HEAD") != CORE or git(
        "status",
        "--porcelain",
        "--untracked-files=all",
        "--",
        "migrations",
        "alembic.ini",
    ):
        raise ValueError("Unexpected Core migrations")


def _settings():
    for key in tuple(os.environ):
        if key.startswith(("PG", "GIT_", "PYTEST_")) or key in (
            APP_DSN,
            CORE_DSN,
            "DUNGEONMIND_DATABASE_URL",
            "ALEMBIC_CONFIG",
        ):
            del os.environ[key]


def _confirm(report):
    rows = ElementTree.parse(report).findall(".//testcase")
    if (
        len(rows) != 1
        or rows[0].get("name") != "test_effect_counters_across_rollback"
        or any(node.tag in {"skipped", "failure", "error"} for node in rows[0])
    ):
        raise ValueError("Expected one successful rollback check")


@contextmanager
def templates(seed_folder: Path, migrations: Path, workspace: Path, *, paired: bool):
    """Run only inside an isolated child process. Never accept a database URL."""
    from application_state.cli import upgrade_to_head
    from evals.twm_integrated import check_schemas

    if type(paired) is not bool:
        raise ValueError("Choose paired or supplemental")
    with patch.dict(os.environ):
        _settings()
        migrations = migrations.resolve(strict=True)
        verify_migrations(migrations)
        seed, dumps = verified_seed(seed_folder)
        workspace.mkdir(mode=0o700)
        os.environ.update(
            DMB_MANAGED_WORLD_DATA_ROOT=str(workspace.resolve()),
            DMB_DEPLOYMENT_ENVIRONMENT="local",
            DMB_AUTH_MODE="local_operator",
            DMB_AGENT_GRAPH_AUTH_MODE="local_operator",
            DMB_AGENT_GRAPH_AUTH_ENVIRONMENT="local",
        )
        with (
            cluster() as (cid, base, pin),
            disposable_benchmark_database(base + "postgres", pin) as core,
            disposable_benchmark_database(base + "postgres", pin) as app,
        ):
            restore(cid, core, dumps["core"])
            url = base + core["database"]
            with psycopg.connect(url) as conn:
                conn.execute("CREATE ROLE dungeonmind_deletion_guard NOLOGIN NOINHERIT")
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "alembic",
                    "-c",
                    str(migrations / "alembic.ini"),
                    "upgrade",
                    "head",
                ],
                cwd=migrations,
                env=dict(os.environ, DUNGEONMIND_DATABASE_URL=url),
                check=True,
            )
            if paired:
                restore(cid, app, dumps["app"])
            os.environ[APP_DSN] = base + app["database"]
            upgrade_to_head(dsn=os.environ[APP_DSN])
            os.environ[CORE_DSN] = reader(url)
            result = dict(app=app, core=core)
            check_schemas(result)
            if paired:
                from apps.live_control_server.services.agent_graph_auth import (
                    NativeGraphPrincipal,
                )
                from evals.think_with_me import native

                native.verify(
                    app,
                    core,
                    seed["record"],
                    seed["receipts"],
                    NativeGraphPrincipal("operator", "gm", "local_operator"),
                )
                result.update(record=seed["record"], receipts=seed["receipts"])
                subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "pytest",
                        "-q",
                        "--tb=short",
                        "--junitxml",
                        str(workspace / "rollback.xml"),
                        "tests/test_think_with_me_worker.py::test_effect_counters_across_rollback",
                    ],
                    env=dict(
                        os.environ,
                        TWM_TEST_ADMIN=base + "postgres",
                        TWM_TEST_TEMPLATE=json.dumps(app),
                    ),
                    check=True,
                )
                _confirm(workspace / "rollback.xml")
            yield result
