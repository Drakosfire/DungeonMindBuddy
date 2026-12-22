"""Fresh synthetic conversation templates. No retained lab, live requests or model access."""

from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import psycopg

from evals.buddy_benchmark.cohort_capture import APP_DSN, CORE_DSN
from evals.buddy_benchmark.disposable_database import disposable_benchmark_database
from evals.think_with_me import fixture, native
from evals.twm_integrated import SCHEMAS, check_schemas
from . import lab


def fingerprint(*, paired: bool):
    """Bind logical content, independently of fresh database identities."""
    if type(paired) is not bool:
        raise ValueError("Choose a fixture family")
    shape = dict(
        version="world_seed_v1",
        schemas=SCHEMAS,
        core=lab.CORE,
        image=lab.IMAGE,
        principal="local_operator",
        paired=paired,
    )
    if paired:
        shape.update(plan=fixture.MARKDOWN, sources=fixture.SOURCES)
    return sha256(
        json.dumps(
            shape, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


@contextmanager
def templates(migrations: Path, workspace: Path, *, paired: bool):
    """Use only in an isolated launcher process. Exit releases the owned databases."""
    from application_state.cli import upgrade_to_head
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal

    logical = fingerprint(paired=paired)
    with patch.dict(os.environ):
        lab._settings()
        migrations = migrations.resolve(strict=True)
        lab.verify_migrations(migrations)
        workspace.mkdir(mode=0o700)
        root = workspace.resolve() / "managed"
        root.mkdir(mode=0o700)
        os.environ.update(
            DMB_DEPLOYMENT_ENVIRONMENT="local",
            DMB_AUTH_MODE="local_operator",
            DMB_AGENT_GRAPH_AUTH_MODE="local_operator",
            DMB_AGENT_GRAPH_AUTH_ENVIRONMENT="local",
            DMB_MANAGED_WORLD_DATA_ROOT=str(root),
        )
        with (
            lab.cluster() as (_, base, pin),
            disposable_benchmark_database(base + "postgres", pin) as core,
            disposable_benchmark_database(base + "postgres", pin) as app,
        ):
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
                check=True,
                env=dict(os.environ, DUNGEONMIND_DATABASE_URL=url),
            )
            os.environ[APP_DSN] = base + app["database"]
            os.environ[CORE_DSN] = url
            upgrade_to_head(dsn=os.environ[APP_DSN])
            result = dict(
                app=app, core=core, logical_sha256=logical, schemas=dict(SCHEMAS)
            )
            check_schemas(result)
            if paired:
                record = fixture.seed(app)
                receipts = native.publish(app, core, record, root)
                result.update(record=record, receipts=receipts)
            os.environ[CORE_DSN] = lab.reader(url)
            if paired:
                native.verify(
                    app,
                    core,
                    record,
                    receipts,
                    NativeGraphPrincipal("operator", "gm", "local_operator"),
                )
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
                lab._confirm(workspace / "rollback.xml")
            yield result
