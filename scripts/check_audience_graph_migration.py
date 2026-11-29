"""Compare a pinned legacy Graph with the planned audience Graph without writing."""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime

from dungeonmind.application.vnext.audience_migration import plan_audience_graph_migration
from dungeonmind.application.vnext.authority import revision_from_command
from dungeonmind.application.vnext.builder import build_parsed_knowledge_revision
from dungeonmind.application.vnext.entity_reads import EntityReadService
from dungeonmind.application.vnext.materialization import decode_native_graph_payload
from dungeonmind.application.vnext.native_source_access import open_native_text_source_access_context

from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from graph_memory.vnext.domain_runtime import (
    GM_LABEL,
    PLAYER_LABEL,
    DungeonBuddyVNextProjectionInput,
    build_dungeonbuddy_read_context,
)


def _claim_content(payload):
    return {
        **payload,
        "aliases": [
            {key: value for key, value in row.items()
             if key not in {"schema_version", "standing", "lifecycle", "visibility"}}
            for row in payload["aliases"]
        ],
        "assertions": [
            {
                **{key: value for key, value in row.items() if key != "schema_version"},
                "metadata": {
                    key: value for key, value in row["metadata"].items()
                    if key not in {"standing", "lifecycle", "visibility", "explicit_release_allowed"}
                },
            }
            for row in payload["assertions"]
        ],
    }


def _admitted(parsed, source_reader, role):
    context = build_dungeonbuddy_read_context(
        parsed_revision=parsed,
        projection_input=DungeonBuddyVNextProjectionInput(
            world_id=parsed.space_id, revision_id=parsed.revision_id, scope_mode="world", role=role,
        ),
        source_reader=source_reader,
    )
    result = EntityReadService().list_entities_with_support(context)
    return (
        set(result.listing.admitted_assertion_ids),
        {alias.alias_id for alias in result.aliases},
        {entry.evidence_ref_id for entry in result.evidence},
    )


def prepare(repository, space, expected_revision):
    head = repository.get_head(space)
    if head is None or head.head_revision_id != expected_revision:
        raise ValueError("Expected Graph revision is no longer the head")
    parent = repository.get_revision(space, expected_revision)
    domain, _ = native.descriptors(repository, space, expected_revision)
    before = open_native_text_source_access_context(
        repository=repository, space_id=space, revision_id=expected_revision,
        domain_contract=domain, audience_labels=(GM_LABEL, PLAYER_LABEL),
    )
    command = plan_audience_graph_migration(
        parent, domain_contract=domain, operation_id="audience-rehearsal-read-only",
        created_at=datetime.now(UTC), gm_label=GM_LABEL, player_label=PLAYER_LABEL,
    )
    original = parent.graph_payload
    proposed = command.graph_payload
    if _claim_content(original) != _claim_content(proposed):
        raise ValueError("Planned migration changes claims, aliases, evidence, or relationships")
    eligible_before = {
        row["assertion_id"] for row in original["assertions"]
        if row["metadata"]["standing"] == "established"
    }
    eligible_after = {
        row["assertion_id"] for row in proposed["assertions"]
        if row["metadata"]["lifecycle"] == "active" and row["metadata"]["explicit_release_allowed"]
    }
    if eligible_before != eligible_after:
        raise ValueError("Planned migration changes explicit release eligibility")
    after = build_parsed_knowledge_revision(
        revision=revision_from_command(command),
        decoded_content=decode_native_graph_payload(proposed, graph_schema=command.graph_schema),
    )
    counts = {}
    for role in ("gm", "player"):
        prior = _admitted(before.parsed, before.source_view, role)
        current = _admitted(after, before.source_view, role)
        if prior != current:
            raise ValueError(f"Planned migration changes {role} Graph admission")
        counts[role] = dict(zip(("assertions", "aliases", "evidence"), map(len, prior), strict=True))
    if repository.get_head(space) != head:
        raise ValueError("Graph head changed during comparison")
    if repository.open_native_source_view(space).epoch != before.source_view.epoch:
        raise ValueError("Source authority changed during comparison")
    report = {
        "revision": expected_revision,
        "graph_counts": {name: len(rows) for name, rows in original.items()},
        "explicit_release_eligible": len(eligible_before),
        "admitted": counts,
    }

    return report, command, before.source_view.epoch


def compare(repository, space, expected_revision):
    report, _, _ = prepare(repository, space, expected_revision)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-space", required=True)
    parser.add_argument("--expected-revision", required=True)
    args = parser.parse_args()
    print(json.dumps(compare(native.read_repository(), args.native_space, args.expected_revision), sort_keys=True))


if __name__ == "__main__":
    main()
