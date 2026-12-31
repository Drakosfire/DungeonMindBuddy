from dataclasses import replace
import psycopg
import pytest

from application_state.ingest.role_decisions import replay
from graph_memory.extraction.corpus_reader.identity import Decision, Occurrence, RoleKey


def seed(dsn):
    with psycopg.connect(dsn) as conn:
        conn.execute("""
            INSERT INTO workspace.managed_world
            (world_id,name,source_root_relpath,created_at,revision)
            VALUES ('fixture','Fixture','corpus/fixture','fixture',1)
        """)
        conn.execute("""
            INSERT INTO workspace.world_native_binding
            (world_id,native_world_id,binding_version,status,validated_at,validated_head_revision_id)
            VALUES ('fixture','native',1,'active','fixture','head')
        """)


def test_durable_roles(application_state_dsn):
    seed(application_state_dsn)
    role = Occurrence(
        RoleKey("book", "1", "actor", 0), "fixture", "c1", "proof", "Goat"
    )
    first = Decision("a", role, "animal", "review")
    edit = Decision("b", role, "booth", "correction", ("a",))
    fork = Decision("c", role, "animal", "other editor", ("a",))
    undo = Decision("d", role, None, "withdraw", ("b", "c"))

    def run(*changes, current=role, version=1):
        with psycopg.connect(application_state_dsn) as conn:
            return replay(
                conn,
                world="fixture",
                native_world="native",
                version=version,
                current=(current,),
                additions=changes,
            )[0]

    assert run(first, first).anchor == "animal"
    assert run(edit).anchor == "booth"
    assert run().anchor == "booth"
    assert run(current=replace(role, fingerprint="new")).anchor is None
    assert run(current=replace(role, campaign="c2")).anchor is None
    with pytest.raises(ValueError, match="Stale occurrence"):
        run(
            fork,
            replace(first, identifier="x", occurrence=replace(role, fingerprint="old")),
        )
    assert run().anchor == "booth"
    with pytest.raises(ValueError, match="Conflicting decision"):
        run(replace(first, anchor="different"))
    assert run(fork).disposition == "conflict"
    assert run(undo).disposition == "withdrawn"
    assert run(first).disposition == "withdrawn"
    with pytest.raises(ValueError, match="Stale world"):
        run(version=2)

    with pytest.raises(ValueError, match="current field evidence"):
        run(current=replace(role, key=replace(role.key, role="mention:text", end=4)))
