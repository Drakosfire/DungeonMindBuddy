"""Produce a small display update from an exact, current guest record append."""

from bisect import bisect_left
from collections.abc import Sequence
from typing import Any

from dungeonmind.application.vnext.materialization import _decode_native_graph_rows
from dungeonmind.application.vnext.record_publication import RecordPublicationIntent
from dungeonmind.domain.canonical import canonical_json
from dungeonmind.infrastructure.postgres.database import PostgresDatabase
from dungeonmind.infrastructure.postgres.record_copy_link import (
    CopiedRecordAppendSelection,
    read_current_copied_record_appends,
)
from pydantic import BaseModel

from .service import GUEST_NAME_ORDER_VERSION, NativeGraphDemoService, _GraphCapacity, _GraphSize


def _added_bytes(rows: Sequence[BaseModel], count: int) -> int:
    if not rows:
        return 0
    # The canonical payload uses compact array separators. Insertion order
    # does not affect the size of the collection.
    body_size = sum(len(canonical_json(row.model_dump(mode="json")).encode("utf-8")) for row in rows)
    return body_size + len(rows) - (count == 0)


def committed_display_patch(
    service: NativeGraphDemoService,
    db: PostgresDatabase,
    request: dict[str, str],
    source_intent: RecordPublicationIntent,
    saved: dict[str, Any],
    change: dict[str, str],
    *,
    remember_size: bool,
    include_order_keys: bool,
) -> dict[str, dict[str, str] | str | int] | None:
    cache = service._capacity_cache
    if service._source_snapshot is None or service._space_id is None:
        return None
    base_revision = change["expected_revision_id"]
    base_display = service._cached_graph_capacity(base_revision)
    if base_display is None and not (remember_size or include_order_keys):
        return None
    base = base_display.size if base_display is not None else service._saved_graph_size(base_revision)
    if base is None:
        return None

    pin = CopiedRecordAppendSelection(
        service._allocation_id, service._space_id, base_revision, source_intent,
        RecordPublicationIntent(
            service._space_id, saved["publication_id"], saved["record_command_sha256"], saved["record_header_sha256"],
        ),
    )
    pair = read_current_copied_record_appends(
        db, selection=pin, authorize=lambda _, selected: selected == pin,
    )
    if pair is None:
        return None
    source, edit = pair
    if source.current is None or edit.current is None or len(source.current) != 1:
        return None
    (source_key,) = source.current
    if source_key[0] != "evidence":
        return None

    patch: dict[str, dict[str, str] | str | int] | None = None
    node_order = base_display.node_order if base_display is not None else None
    edges = base.edges
    if change["kind"] == "create_object":
        node_id = change["created_node_id"]
        expected = {("assertions", result["id"]) for result in saved["assertions"]}
        expected.add(("entities", node_id))
        if len(expected) != 3 or edit.current.keys() != expected:
            return None
        name_sort_key = request["name"].casefold()
        if node_order is not None:
            sort_key = name_sort_key, node_id
            position = bisect_left(node_order, sort_key)
            node_order = node_order[:position] + (sort_key,) + node_order[position:]
            patch = {
                "node": {"id": node_id, "name": request["name"], "kind": request["object_kind"]},
                "node_position": position,
            }
        if include_order_keys:
            patch = {
                "node": {"id": node_id, "name": request["name"], "kind": request["object_kind"],
                         "name_sort_key": name_sort_key},
                "name_order_version": GUEST_NAME_ORDER_VERSION,
            }
    else:
        edge_id = change["assertion_id"]
        if edit.current.keys() != {("assertions", edge_id)}:
            return None
        patch = {"edge": {"id": edge_id, "source_id": request["source_id"], "target_id": request["target_id"],
                          "predicate": request["predicate"]}}
        edges += 1

    entities, assertions, _, evidence = _decode_native_graph_rows(
        {"entities": [body for (kind, _), body in edit.current.items() if kind == "entities"],
         "assertions": [body for (kind, _), body in edit.current.items() if kind == "assertions"],
         "aliases": [], "evidence": [source.current[source_key]]},
        edit.revision.graph_schema,
    )
    size = _GraphSize(
        base.nodes + len(entities), edges, base.assertions + len(assertions), base.evidence + len(evidence),
        base.payload_bytes + _added_bytes(entities, base.nodes)
        + _added_bytes(assertions, base.assertions) + _added_bytes(evidence, base.evidence),
    )
    if not service._fits_graph_size(size):
        return None
    child_revision = change["committed_revision_id"]
    if remember_size:
        service._remember_graph_size(child_revision, size)
    if cache is not None and node_order is not None:
        cache.remember(service._capacity_key(child_revision), _GraphCapacity(node_order, size))
    return patch
