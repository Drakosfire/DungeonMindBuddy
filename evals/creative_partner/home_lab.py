"""Disposable Home group. No admission, credential loading or Send entry point."""

from contextlib import ExitStack, contextmanager
import os
from unittest.mock import patch
from urllib.parse import urlsplit

from application_state.world_catalog.service import create_world, list_worlds
from evals.buddy_benchmark.artifacts import immutable_save
from evals.buddy_benchmark.cohort_capture import (
    APP_DSN,
    CORE_DSN,
    require_read_only_core,
)
from evals.buddy_benchmark.disposable_database import disposable_benchmark_database
from evals.buddy_benchmark.workflow import verify_capture_environment
from evals.think_with_me import fixture, journal, journey, mount
from evals.think_with_me.reload_evidence import load
from evals.think_with_me.supplemental_run import LOCAL, distinct, schema
from .home import steps


def templates(pins):
    verify_capture_environment(LOCAL)
    fields = {"host", "port", "database", "oid", "system_identifier"}
    if set(pins) != {"app", "core"} or any(set(pin) != fields for pin in pins.values()):
        raise ValueError("Expected only template identity fields")
    app, core = pins["app"], pins["core"]
    distinct(app, core)
    owner = fixture._database(app)
    reader = fixture._database(core, CORE_DSN)
    require_read_only_core(reader)
    schema(
        owner,
        "SELECT version_num FROM application_state.schema_migrations",
        "20261220_0293",
    )
    schema(
        reader,
        "SELECT version_num FROM dungeonmind.alembic_version",
        "0029_deletion_decision",
    )
    return urlsplit(owner), urlsplit(reader)


def seed(app, core, reader):
    from apps.live_control_server.services.world_graph_binding import (
        initialize_empty_world_graph,
    )

    fixture._database(app)
    fixture._database(core, CORE_DSN)
    if list_worlds():
        raise ValueError("App template includes existing Worlds")
    world = create_world(name="[TEST] Creative Partner").record.world_id

    def allow(scope):
        if scope != world:
            raise ValueError("Foreign World")

    initialize_empty_world_graph(world, authorize_world=allow)
    os.environ[CORE_DSN] = reader
    require_read_only_core(fixture._database(core, CORE_DSN))
    return dict(world=world, sources={}, source_text={})


@contextmanager
def open_group(pins, bundle, directory, group, seen, *, campaign=False):
    schedule = steps(group, campaign=campaign)
    owner, reader = templates(pins)
    admin = owner._replace(path="/postgres").geturl()
    root = directory.with_name(directory.name + "-data")
    root.mkdir(mode=0o700)
    for folder in ("worlds", "sessions", "graphs"):
        (root / folder).mkdir(mode=0o700)
    with ExitStack() as stack:

        def clone(label):
            return stack.enter_context(
                disposable_benchmark_database(
                    admin,
                    pins[label],
                    on_removed=lambda pin: immutable_save(
                        root, label + "-removed", pin
                    ),
                )
            )

        app, core = clone("app"), clone("core")
        stack.enter_context(
            patch.dict(
                os.environ,
                {
                    APP_DSN: owner._replace(path="/" + app["database"]).geturl(),
                    CORE_DSN: owner._replace(path="/" + core["database"]).geturl(),
                    "DMB_MANAGED_WORLD_DATA_ROOT": str(root / "worlds"),
                    "DUNGEONMIND_LIVE_SESSION_DIR": str(root / "sessions"),
                    "DUNGEONMIND_WORLD_GRAPH_ROOT": str(root / "graphs"),
                },
            )
        )
        record = seed(app, core, reader._replace(path="/" + core["database"]).geturl())
        if campaign:
            from evals.families import campaign_pages

            record.update(
                sources=campaign_pages.populate(app, record["world"]),
                source_text=campaign_pages.sources(),
            )
        session = stack.enter_context(
            mount.browser(
                bundle,
                record,
                directory,
                arm="candidate",
                journey=journey.Journey(record, schedule),
            )
        )
        thread = load(directory, "thread")
        key = thread["active_conversation_id"]
        if (
            not key
            or key in seen
            or thread["world_id"] != record["world"]
            or thread["turns"]
        ):
            raise ValueError("Expected fresh isolated Home thread")
        seen.add(key)
        session[0].journal = journal.install(app)
        immutable_save(directory, "fixture", dict(record=record, app=app, core=core))
        if campaign:
            campaign_pages.verify(record["world"], record["sources"])
        yield session
        if campaign:
            campaign_pages.verify(record["world"], record["sources"])
