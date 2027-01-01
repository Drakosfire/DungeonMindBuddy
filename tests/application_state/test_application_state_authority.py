"""Owning-boundary tests for the durable APP-STATE authority fingerprint.

These tests prove the fingerprint is deterministic, content-sensitive,
secret-free, and isolation-guarded. They use real disposable PostgreSQL
databases (the established application_state test pattern), never the
operator database.
"""

from __future__ import annotations

import pytest

from application_state import authority
from application_state.authority import (
    ApplicationStateFingerprint,
    DomainFingerprint,
    assert_authority_target_isolated,
    compare_fingerprints,
    compute_fingerprint,
    database_has_app_state_schema,
    parse_sha256_sidecar,
    redact_dsn,
    redact_secrets,
    restore_authority,
    verify_backup_digest,
)
from application_state.content.service import create_plan
from application_state.errors import (
    ApplicationStateIntegrityError,
    ApplicationStateIsolationError,
    ApplicationStateMigrationError,
)
from application_state.source.service import persist_source_markdown

from tests.application_state.conftest import empty_app_state


def _fingerprint(domains: dict[str, tuple[int, str]], digest: str = "combined") -> ApplicationStateFingerprint:
    return ApplicationStateFingerprint(
        schema="dmb_application_state_fingerprint_v1",
        alembic_current="head1",
        alembic_head="head1",
        domains=tuple(
            DomainFingerprint(name=name, row_count=rows, digest=dig)
            for name, (rows, dig) in domains.items()
        ),
        digest=digest,
    )


def test_redact_dsn_removes_password() -> None:
    dsn = "postgresql://buddy:supersecret@127.0.0.1:54331/dungeonbuddy_application_state"
    redacted = redact_dsn(dsn)
    assert "supersecret" not in redacted
    assert "127.0.0.1:54331" in redacted
    assert "dungeonbuddy_application_state" in redacted


def test_redact_secrets_scrubs_dsn_and_password() -> None:
    dsn = "postgresql://buddy:hunter2@127.0.0.1:54331/dungeonbuddy_application_state"
    text = f"failed connecting to {dsn}: auth error for hunter2"
    redacted = redact_secrets(text, dsn)
    assert "hunter2" not in redacted
    assert dsn not in redacted


def test_isolation_rejects_world_authority_dsn(monkeypatch: pytest.MonkeyPatch) -> None:
    world = "postgresql://dungeonmind:x@127.0.0.1:54330/dungeonmind_cutover_live"
    monkeypatch.setenv("DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL", world)
    with pytest.raises(ApplicationStateIsolationError):
        assert_authority_target_isolated(world)


def test_isolation_rejects_cutover_live_name_without_env() -> None:
    with pytest.raises(ApplicationStateIsolationError):
        assert_authority_target_isolated(
            "postgresql://buddy:x@127.0.0.1:54331/dungeonmind_cutover_live"
        )


def test_isolation_rejects_source_equals_target() -> None:
    dsn = "postgresql://buddy:x@127.0.0.1:54331/dungeonbuddy_application_state"
    with pytest.raises(ApplicationStateIsolationError, match="differ from the source"):
        assert_authority_target_isolated(dsn, source_dsn=dsn)


def test_isolation_allows_distinct_buddy_targets() -> None:
    source = "postgresql://buddy:x@127.0.0.1:54331/dungeonbuddy_application_state"
    target = "postgresql://buddy:x@127.0.0.1:54331/dungeonbuddy_application_state_witness"
    assert_authority_target_isolated(target, source_dsn=source)


def test_compare_fingerprints_reports_domain_mismatch() -> None:
    source = _fingerprint({"ingest.run": (53, "aaa"), "play.run": (2, "bbb")})
    target = _fingerprint({"ingest.run": (0, "ccc"), "play.run": (2, "bbb")})
    mismatches = compare_fingerprints(source, target)
    assert len(mismatches) == 1
    assert "ingest.run" in mismatches[0]
    assert "play.run" not in mismatches[0]


def test_compare_fingerprints_identical_is_empty() -> None:
    fp = _fingerprint({"ingest.run": (53, "aaa")})
    assert compare_fingerprints(fp, fp) == []


def test_fingerprint_json_round_trip() -> None:
    fp = _fingerprint({"ingest.run": (53, "aaa"), "play.run": (2, "bbb")})
    restored = ApplicationStateFingerprint.from_json_dict(fp.to_json_dict())
    assert restored == fp


def test_fingerprint_deterministic_on_empty_head(application_state_dsn: str) -> None:
    first = compute_fingerprint(application_state_dsn)
    second = compute_fingerprint(application_state_dsn)
    assert first.digest == second.digest
    assert first.alembic_current == first.alembic_head
    assert {d.name for d in first.domains} == {
        "workspace.purge_operation",
        "workspace.world_cancellation",
        "agent.turn_graph_write",
        "agent.capability_claim",
        "agent.objective_transition",
        "agent.passage_receipt",
        "ingest.document_revision_work",
        "content.work_object",
        "content.work_revision",
        "content.working_copy",
        "play.run",
        "play.run_manifest",
        "play.run_edition",
        "play.run_edition_revision",
        "play.active_run",
        "ingest.run",
        "source.artifact",
        "source.revision",
        "media.asset",
        "media.storage",
        "agent.conversation",
        "agent.turn",
        "agent.creative_origin",
        "agent.creative_revision",
        "agent.turn_client_identity",
        "agent.turn_reference",
        "agent.turn_rules_execution",
        "agent.recovery_episode",
        "agent.recovery_attempt",
    }
    assert all(d.row_count == 0 for d in first.domains)


def test_fingerprint_changes_with_content_and_source_rows(
    application_state_dsn: str,
) -> None:
    before = compute_fingerprint(application_state_dsn)
    create_plan(
        title="Fingerprint witness plan",
        campaign_id="eldyrwild",
        target_session=27,
        target_relpath="Plans/Session 27 - Plan.md",
    )
    persist_source_markdown(
        source_artifact_id="src:fingerprint-witness",
        source_domain="session_recap",
        campaign_id="eldyrwild",
        session_id="session-26",
        world_id=None,
        markdown="# Witness\n",
    )
    after = compute_fingerprint(application_state_dsn)
    assert after.digest != before.digest
    counts = {d.name: d.row_count for d in after.domains}
    assert counts["content.work_object"] == 1
    assert counts["source.artifact"] == 1
    assert counts["source.revision"] == 1


def test_fingerprint_uses_one_snapshot_across_domains(
    application_state_dsn: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = compute_fingerprint(application_state_dsn)
    read_table = authority._fingerprint_table

    def write_between_tables(conn, domain, table, order_by):
        result = read_table(conn, domain, table, order_by)
        if domain == "content.work_object":
            create_plan(title="Concurrent plan", campaign_id="eldyrwild")
        return result

    with monkeypatch.context() as patch:
        patch.setattr(authority, "_fingerprint_table", write_between_tables)
        during = compute_fingerprint(application_state_dsn)

    assert during == before
    after = compute_fingerprint(application_state_dsn)
    assert after != before
    assert {d.name: d.row_count for d in after.domains}["content.work_object"] == 1


def test_fingerprint_stable_across_repeated_computation_with_rows(
    application_state_dsn: str,
) -> None:
    create_plan(title="Stable", campaign_id="eldyrwild")
    first = compute_fingerprint(application_state_dsn)
    second = compute_fingerprint(application_state_dsn)
    assert first == second


def test_fingerprint_requires_schema_at_head(application_state_dsn, application_state_database) -> None:
    with empty_app_state(application_state_database) as dsn:
        assert not database_has_app_state_schema(dsn)
        with pytest.raises(ApplicationStateMigrationError):
            compute_fingerprint(dsn)


def test_database_has_app_state_schema(application_state_dsn: str) -> None:
    assert database_has_app_state_schema(application_state_dsn)


def test_parse_sha256_sidecar_reads_sha256sum_format() -> None:
    digest = "a" * 64
    assert parse_sha256_sidecar(f"{digest}  authority.dump\n") == digest


def test_parse_sha256_sidecar_rejects_garbage() -> None:
    with pytest.raises(ApplicationStateIntegrityError, match="64-character"):
        parse_sha256_sidecar("not-a-digest")


def test_verify_backup_digest_rejects_missing_sidecar(tmp_path) -> None:
    dump = tmp_path / "authority.dump"
    dump.write_bytes(b"payload")
    with pytest.raises(ApplicationStateIntegrityError, match="sidecar missing"):
        verify_backup_digest(dump)


def test_verify_backup_digest_rejects_mutated_dump(tmp_path) -> None:
    dump = tmp_path / "authority.dump"
    dump.write_bytes(b"payload")
    sidecar = tmp_path / "authority.dump.sha256"
    sidecar.write_text(f"{'b' * 64}  authority.dump\n", encoding="utf-8")
    with pytest.raises(ApplicationStateIntegrityError, match="mismatch"):
        verify_backup_digest(dump)


def test_verify_backup_digest_accepts_matching_sidecar(tmp_path) -> None:
    import hashlib

    dump = tmp_path / "authority.dump"
    dump.write_bytes(b"payload")
    digest = hashlib.sha256(b"payload").hexdigest()
    (tmp_path / "authority.dump.sha256").write_text(f"{digest}  authority.dump\n")
    assert verify_backup_digest(dump) == digest


def test_verify_backup_digest_explicit_digest_must_match_bytes(tmp_path) -> None:
    dump = tmp_path / "authority.dump"
    dump.write_bytes(b"payload")
    import hashlib

    real = hashlib.sha256(b"payload").hexdigest()
    assert verify_backup_digest(dump, expected_sha256=real) == real
    with pytest.raises(ApplicationStateIntegrityError, match="mismatch"):
        verify_backup_digest(dump, expected_sha256="c" * 64)


def test_restore_refuses_unverified_dump_before_touching_target(
    application_state_dsn: str, tmp_path
) -> None:
    dump = tmp_path / "authority.dump"
    dump.write_bytes(b"not-a-real-dump")
    with pytest.raises(ApplicationStateIntegrityError, match="sidecar missing"):
        restore_authority(target_dsn=application_state_dsn, backup_path=dump)


def test_restore_refuses_missing_fingerprint_sidecar(
    application_state_dsn: str, tmp_path
) -> None:
    dump = tmp_path / "authority.dump"
    dump.write_bytes(b"payload")
    import hashlib

    digest = hashlib.sha256(b"payload").hexdigest()
    (tmp_path / "authority.dump.sha256").write_text(f"{digest}  authority.dump\n")
    with pytest.raises(ApplicationStateIntegrityError, match="fingerprint sidecar missing"):
        restore_authority(target_dsn=application_state_dsn, backup_path=dump)


def _load_authority_cli():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "scripts" / "application_state_authority.py"
    spec = importlib.util.spec_from_file_location("application_state_authority_cli", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_check_without_expected_fingerprint_is_observed_never_ready(
    application_state_dsn: str, capsys: pytest.CaptureFixture[str]
) -> None:
    cli = _load_authority_cli()
    code = cli.main(["check", "--dsn", application_state_dsn])
    captured = capsys.readouterr()
    assert code == 0
    assert "READY:" not in captured.out
    assert "OBSERVED:" in captured.out


def test_check_with_matching_fingerprint_is_ready(
    application_state_dsn: str, capsys: pytest.CaptureFixture[str], tmp_path
) -> None:
    fp = compute_fingerprint(application_state_dsn)
    expected = tmp_path / "expected.json"
    expected.write_text(fp.to_json(), encoding="utf-8")
    cli = _load_authority_cli()
    code = cli.main(
        ["check", "--dsn", application_state_dsn, "--expect-fingerprint", str(expected)]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert "READY: live fingerprint matches expected" in captured.out


def test_check_with_stale_fingerprint_is_not_ready(
    application_state_dsn: str, capsys: pytest.CaptureFixture[str], tmp_path
) -> None:
    before = compute_fingerprint(application_state_dsn)
    expected = tmp_path / "expected.json"
    expected.write_text(before.to_json(), encoding="utf-8")
    create_plan(title="Post-fingerprint mutation", campaign_id="eldyrwild")
    cli = _load_authority_cli()
    code = cli.main(
        ["check", "--dsn", application_state_dsn, "--expect-fingerprint", str(expected)]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "NOT_READY:" in captured.err
    assert "READY:" not in captured.out


def test_editions_and_receipts_participate_in_recovery_parity(application_state_dsn):
    """The existing v1 envelope remains readable, but missing domains fail parity."""
    import psycopg
    from dataclasses import replace
    from tests.application_state.test_play_run_editions_postgres import (
        create_source_run,
        read,
        request_for,
        save,
    )

    _, _, run = create_source_run()
    before = compute_fingerprint(application_state_dsn)
    initial = read(run.run.run_id)
    save(run.run.run_id, request_for(initial))
    accepted = compute_fingerprint(application_state_dsn)
    assert before.digest != accepted.digest
    domains = {d.name: d for d in accepted.domains}
    assert domains["play.run_edition"].row_count == 1
    assert domains["play.run_edition_revision"].row_count == 1
    old_envelope = replace(
        accepted,
        domains=tuple(
            d
            for d in accepted.domains
            if d.name not in {"play.run_edition", "play.run_edition_revision"}
        ),
    )
    assert len(compare_fingerprints(old_envelope, accepted)) == 2
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        conn.execute(
            "UPDATE play.run_edition_revision SET request_sha256 = %s", ("f" * 64,)
        )
    corrupt = compute_fingerprint(application_state_dsn)
    assert corrupt.digest != accepted.digest
    assert any(
        "play.run_edition_revision" in item
        for item in compare_fingerprints(accepted, corrupt)
    )
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        conn.execute(
            "UPDATE play.run_edition_revision SET markdown = markdown || %s",
            ("Additional content",),
        )
    changed_content = compute_fingerprint(application_state_dsn)
    assert changed_content.digest != corrupt.digest
    assert any(
        "play.run_edition_revision" in item
        for item in compare_fingerprints(corrupt, changed_content)
    )


def test_real_dump_restore_retains_edition_fingerprint(application_state_dsn, application_state_database, tmp_path):
    """Restore an offline backup into the same owned App database."""
    from tests.application_state.test_play_run_editions_postgres import (
        create_source_run,
        read,
        request_for,
        save,
    )

    import psycopg
    from tests.application_state.test_purge_journal import _insert as insert_pending_purge

    with psycopg.connect(application_state_dsn) as conn:
        insert_pending_purge(conn)
    _, _, run = create_source_run()
    save(run.run.run_id, request_for(read(run.run.run_id)))
    save(run.run.run_id, request_for(read(run.run.run_id), "second"))
    expected = compute_fingerprint(application_state_dsn)
    backup_path = tmp_path / "edition.dump"
    backup = authority.backup_authority(source_dsn=application_state_dsn, out_path=backup_path)
    assert backup.fingerprint.digest == expected.digest
    assert verify_backup_digest(backup_path) == backup.backup_sha256
    with empty_app_state(application_state_database) as target:
        report = restore_authority(
            source_dsn=None,
            target_dsn=target,
            backup_path=backup_path,
        )
        assert report.ready and not report.mismatches
        restored = compute_fingerprint(target)
        assert compare_fingerprints(expected, restored) == []
        assert expected.digest == restored.digest


def test_release_fingerprint_preserves_statblock_receipt_across_world_upgrade(
    application_state_dsn, application_state_database, monkeypatch,
):
    import hashlib

    import psycopg
    from alembic import command
    from psycopg.rows import dict_row

    from application_state.cli import alembic_config
    from application_state.config import APPLICATION_STATE_DSN_ENV
    from tests.application_state.conftest import empty_app_state

    table = "mechanics_revision.purge"
    with empty_app_state(application_state_database) as dsn:
        monkeypatch.setenv(APPLICATION_STATE_DSN_ENV, dsn)
        command.upgrade(alembic_config(), "20261218_0257")
        with psycopg.connect(dsn) as conn:
            conn.execute("""
                INSERT INTO mechanics_revision.purge
                VALUES ('sb_test', 'world-test', gen_random_uuid(), 1, 'rev_test', true)
            """)
            before = authority._fingerprint_table(conn, table, table, "statblock_id")

        command.upgrade(alembic_config(), "20261219_0289")
        with psycopg.connect(dsn) as conn:
            after = authority._fingerprint_table(conn, table, table, "statblock_id")
            with conn.cursor(row_factory=dict_row) as cursor:
                row = cursor.execute("SELECT * FROM mechanics_revision.purge").fetchone()
        assert before == after
        assert after.row_count == 1

        def digest(record):
            return hashlib.sha256((authority._canonical_row(record) + "\n").encode()).hexdigest()

        assert digest(row) == after.digest
        for key in row:
            assert digest({**row, key: "changed"}) != after.digest


def test_existing_document_fingerprint_across_direction_upgrade(
    application_state_dsn, application_state_database, monkeypatch,
):
    import hashlib

    import psycopg
    from alembic import command
    from psycopg.rows import dict_row

    from application_state.cli import alembic_config
    from application_state.config import APPLICATION_STATE_DSN_ENV
    from tests.application_state.conftest import empty_app_state

    def fingerprint(conn):
        return authority._fingerprint_table(
            conn, "content.work_object", "content.work_object", "work_object_id"
        )

    with empty_app_state(application_state_database) as dsn:
        monkeypatch.setenv(APPLICATION_STATE_DSN_ENV, dsn)
        command.upgrade(alembic_config(), "20261230_0307")
        with psycopg.connect(dsn) as conn:
            conn.execute("""
                INSERT INTO content.work_object
                    (work_object_id, kind, world_id, title, status, object_revision,
                     created_at, updated_at)
                VALUES (gen_random_uuid(), 'plan', 'test-world', 'Existing plan',
                        'active', 1, now(), now())
            """)
            before = fingerprint(conn)

        command.upgrade(alembic_config(), "20270101_0308")
        with psycopg.connect(dsn) as conn:
            after = fingerprint(conn)
            with conn.cursor(row_factory=dict_row) as cursor:
                row = cursor.execute("SELECT * FROM content.work_object").fetchone()
            assert row["direction_enabled"] is False
            assert before.row_count == 1 and before == after
            raw = (authority._canonical_row(row) + "\n").encode()
            assert after.digest == hashlib.sha256(raw).hexdigest()
            conn.execute("UPDATE content.work_object SET title = 'Changed'")
            assert fingerprint(conn) != before
            conn.execute("""
                UPDATE content.work_object
                SET kind = 'creative_direction', title = 'Creative Direction'
            """)
            off = fingerprint(conn)
            conn.execute("UPDATE content.work_object SET direction_enabled = true")
            assert fingerprint(conn) != off
