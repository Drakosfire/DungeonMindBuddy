"""Apply or roll back a pinned Graph audience cutover.

Run with Buddy's Python environment and Graph DSN. Targets are a JSON list of
objects containing "space" (native Graph space) and "revision" (expected head).
Check uses the read repository. Before apply, verify the backup and rehearse the
same targets on an isolated restore. Keep the deploy lock and Graph writer fence
through publication, recovery on failure, and verification of the serving app.

Retain the targets file and unique publication ID for recovery. If interrupted,
run rollback with the same inputs before reopening writes. Rollback publishes
the original payload as a new revision using the stored migration receipt.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from dungeonmind.application.vnext import get_publication_receipt
from dungeonmind.application.vnext.audience_migration import (
    publish_audience_graph_migration,
    rollback_audience_graph_migration,
)
from dungeonmind.application.vnext.authority import revision_from_command

from check_audience_graph_migration import GM_LABEL, PLAYER_LABEL, native, prepare


def load_targets(path: Path) -> list[tuple[str, str]]:
    rows = json.loads(path.read_text())
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a nonempty list of pinned Graph revisions")
    targets = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"space", "revision"}:
            raise ValueError("Each target must contain space and revision")
        space, revision = row["space"], row["revision"]
        if not isinstance(space, str) or not space.strip() or space in targets:
            raise ValueError("Expected a unique, nonempty native Graph space")
        if not isinstance(revision, str) or not re.fullmatch(r"rev:[0-9a-f]{32}", revision):
            raise ValueError("Expected a pinned native Graph revision")
        targets[space] = revision
    return list(targets.items())


def prepare_batch(reader, targets, publication_id):
    prepared = []
    for space, expected in targets:
        if get_publication_receipt(space, publication_id, repository=reader) is not None:
            raise ValueError(f"Publication already exists for {space}; inspect receipts before retrying")
        _, command, epoch = prepare(reader, space, expected)
        domain, _ = native.descriptors(reader, space, expected)
        prepared.append((space, expected, domain, revision_from_command(command), epoch))

    return prepared


def apply(reader, writer, prepared, publication_id):
    for space, expected, domain, planned, epoch in prepared:
        if reader.open_native_source_view(space).epoch != epoch:
            raise RuntimeError(f"Source authority changed before publishing {space}")
        receipt = publish_audience_graph_migration(
            writer, space_id=space, expected_parent_revision_id=expected,
            domain_contract=domain, publication_id=publication_id, created_at=datetime.now(UTC),
            gm_label=GM_LABEL, player_label=PLAYER_LABEL,
        )
        current = reader.get_head(space)
        published = reader.get_revision(space, receipt.published_revision_id)
        if (
            current is None or current.head_revision_id != receipt.published_revision_id
            or published is None or published.revision.graph_schema != planned.graph_schema
            or published.graph_payload_sha256 != planned.graph_payload_sha256
            or reader.open_native_source_view(space).epoch != epoch
        ):
            raise RuntimeError(f"Published Graph did not match the verified plan for {space}")
        print("GRAPH_AUDIENCE_PUBLISHED", space, receipt.published_revision_id, flush=True)


def rollback(reader, writer, targets, publication_id):
    rollback_id = publication_id + "-rollback"
    for space, expected in reversed(targets):
        receipt = get_publication_receipt(space, publication_id, repository=reader)
        if receipt is None:
            continue
        if receipt.expected_parent_revision_id != expected:
            raise ValueError(f"Publication receipt does not match the pinned parent for {space}")
        restored = get_publication_receipt(space, rollback_id, repository=reader)
        if restored is None:
            restored = rollback_audience_graph_migration(
                writer, space_id=space, migration_publication_id=publication_id,
                publication_id=rollback_id, created_at=datetime.now(UTC),
            )
        before = reader.get_revision(space, expected)
        after = reader.get_revision(space, restored.published_revision_id)
        current = reader.get_head(space)
        if (
            current is None or current.head_revision_id != restored.published_revision_id
            or before is None or after is None
            or before.graph_payload_sha256 != after.graph_payload_sha256
        ):
            raise RuntimeError(f"Rollback did not restore the pinned payload for {space}")
        print("GRAPH_AUDIENCE_ROLLED_BACK", space, restored.published_revision_id, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "apply", "rollback"))
    parser.add_argument("targets", type=Path)
    parser.add_argument("--publication-id")
    args = parser.parse_args()
    targets = load_targets(args.targets)
    reader = native.read_repository()
    if args.action == "check":
        for space, expected in targets:
            prepare(reader, space, expected)
        print("GRAPH_AUDIENCE_PREFLIGHT_OK", len(targets))
        return
    if not args.publication_id or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", args.publication_id):
        parser.error("apply and rollback require a unique --publication-id")
    writer = native.repository()
    if args.action == "rollback":
        rollback(reader, writer, targets, args.publication_id)
        return
    prepared = prepare_batch(reader, targets, args.publication_id)
    try:
        apply(reader, writer, prepared, args.publication_id)
    except Exception:
        rollback(reader, writer, targets, args.publication_id)
        raise


if __name__ == "__main__":
    main()
