"""App portion of the Think with me fixture. No model or Core access."""

import os
from hashlib import sha256
from uuid import UUID

import psycopg
from psycopg.conninfo import conninfo_to_dict

from application_state.agent_conversation.corpus_source_search import terms
from application_state.content import pages, service
from application_state.world_catalog.service import create_world, list_worlds
from evals.buddy_benchmark.cohort_capture import APP_DSN, _endpoint
from evals.buddy_benchmark.plan_cards import _has_scene_card

TITLE = "The crossing"
BODY = (
    "Six level-six adventurers must cross a communal bath to reach the stairs below. "
    "The street outside is coming apart. A brass wheel stands beside the pool."
)
MARKDOWN = (
    "<!-- dmb-playable-element:v2 kind=beat id=beat:baths -->\n## The baths\n\n"
    "<!-- dmb-playable-element:v2 kind=scene id=scene:crossing -->\n"
    f"### {TITLE}\n\n{BODY}\n"
)
SOURCES = {
    "Pump keeper’s ledger": "The brass wheel sends hot water into the alley. The stair gate is worked by a rope below.",
    "Abandoned plans": "Rejected proposal. Connect the brass wheel directly to the stair gate.",
}


def _database(clone, variable=APP_DSN):
    dsn = os.environ[variable]
    if not clone["database"].startswith("benchmark_run_"):
        raise ValueError("Requires a disposable benchmark clone")
    parts = conninfo_to_dict(dsn)
    if (
        parts.get("host") not in {"127.0.0.1", "::1"}
        or parts.get("dbname") != clone["database"]
        or any(k in parts for k in ("hostaddr", "service"))
        or os.getenv("PGHOSTADDR")
        or os.getenv("PGSERVICE")
    ):
        raise ValueError("Requires an unambiguous loopback endpoint")
    _endpoint(dsn, clone)
    return dsn


def seed(clone):
    """Caller supplies a migrated disposable clone and owns its cleanup."""
    dsn = _database(clone)
    if list_worlds():
        raise ValueError("Requires an empty App fixture")
    world = create_world(name="[TEST] The baths").record.world_id
    sources = {}
    with psycopg.connect(dsn) as conn:
        for title, text in SOURCES.items():
            page, rev = pages.create_committed_lore_page(
                conn, world_id=world, title=title, markdown=text
            )
            sources[title] = dict(
                document_id=str(page.page.work_object_id),
                revision=page.page.object_revision,
                revision_id=str(rev.work_revision_id),
                sha256=rev.content_sha256,
            )
    plan = service.create_world_plan(title="The baths", world_id=world)
    plan, rev = service.commit_plan(
        str(plan.work_object_id),
        MARKDOWN,
        expected_revision=plan.object_revision,
        expected_world_id=world,
    )
    work = dict(
        kind="plan",
        object_id=str(plan.work_object_id),
        expected_revision=plan.object_revision,
        expected_revision_n=rev.revision_n,
        expected_content_sha256=rev.content_sha256,
    )
    record = dict(world=world, work=work, sources=sources)
    verify(clone, record)
    return record


def verify(clone, record):
    """Reopen a seed or its clone before use. Native publication is a separate gate."""
    dsn = _database(clone)
    world, work, sources = record["world"], record["work"], record["sources"]
    if work["kind"] != "plan" or sources.keys() != SOURCES.keys():
        raise ValueError("Unexpected fixture inventory")
    current = service.read_current_world_plan_revision(
        work["object_id"],
        expected_world_id=world,
        expected_revision=work["expected_revision"],
        expected_revision_n=work["expected_revision_n"],
        expected_content_sha256=work["expected_content_sha256"],
    )
    if (
        current.has_divergent_working_copy
        or current.markdown != MARKDOWN
        or not _has_scene_card(current.markdown, TITLE)
    ):
        raise ValueError("Expected one clean crossing card")
    with psycopg.connect(dsn) as conn:
        hits = pages.search_saved_prose(
            conn, world, set(terms("brass wheel")), tokenize=terms, limit=2
        )
        if not hits or {str(key) for key, _ in hits} != {
            item["document_id"] for item in sources.values()
        }:
            raise ValueError("Saved source discovery differs")
        for title, pin in sources.items():
            saved = pages.saved_prose_snapshot(
                conn, UUID(pin["document_id"]), world_id=world
            )
            if (
                not saved
                or saved.dirty
                or saved.title != title
                or saved.markdown != SOURCES[title]
                or saved.object_revision != pin["revision"]
                or str(saved.work_revision_id) != pin["revision_id"]
                or saved.content_sha256 != pin["sha256"]
                or saved.content_sha256 != sha256(saved.markdown.encode()).hexdigest()
            ):
                raise ValueError("Saved source revision differs")
