"""Lossless, closed WorldKeeper transport for current reviewed publication."""

from __future__ import annotations

from dataclasses import fields, is_dataclass
from datetime import datetime
import hashlib
import json
import math
import types
from typing import get_args, get_origin, get_type_hints, Literal, Union

from dungeonmind.domain.errors import PersistenceIntegrityError
from worldkeeper.application import contracts as wk
from worldkeeper.integrations.dungeonmind import DungeonMindWorldKeeperRuntime

# Immutable wire tag is retained by signed source-statement packets; it grants no authority.
CODEC = "dmb_wk_prepared_standing_v1"
AUDIENCE_CODEC = "dmb_wk_prepared_audience_v2"
# Explicit types, never request-directed imports. Intent builders define allowed semantics.
_TYPES = {
    c.__name__: c
    for c in (
        wk.PreparedWorldChange,
        wk.AuthorityRef,
        wk.PreparedEvidenceWitness,
        wk.ProspectiveHandle,
        wk.CreateObject,
        wk.CreateRelationship,
        wk.DurableObjectRef,
        wk.ResultOf,
        wk.UseExisting,
        wk.CreateFact,
        wk.LiteralFactValue,
        wk.TermRefFactValue,
        wk.AssertionMetadata,
        wk.AudienceAssertionMetadata,
        wk.ScopeBinding,
        wk.Visibility,
        wk.TemporalScope,
        wk.DomainMetadata,
        wk.FrozenJsonArray,
        wk.FrozenJsonObject,
    )
}


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def _snapshot_fields(cls):
    # Signed standing and audience packets predate the optional record proof.
    # Only that field can be omitted, and only for a snapshot plan.
    return tuple(
        field.name for field in fields(cls)
        if cls is not wk.PreparedWorldChange or field.name != "record_parent"
    )


def _encode(value):
    if is_dataclass(value) and type(value).__name__ in _TYPES:
        if type(value) is not _TYPES[type(value).__name__]:
            raise ValueError("unknown prepared type")
        if type(value) is wk.PreparedWorldChange and (
            getattr(value, "record_parent", None) is not None
            or type(value.parent_graph_payload_sha256) is not str
        ):
            raise ValueError("snapshot preparation required")
        return {
            "type": type(value).__name__,
            "fields": {
                name: _encode(getattr(value, name)) for name in _snapshot_fields(type(value))
            },
        }
    if isinstance(value, datetime):
        if value.utcoffset() is None:
            raise ValueError("naive prepared datetime")
        return {"type": "datetime", "value": value.isoformat()}
    if isinstance(value, tuple):
        return {"type": "tuple", "items": [_encode(v) for v in value]}
    if value is None or type(value) in (str, int, bool):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    raise ValueError("unsupported prepared value")


def _matches(value, annotation):
    origin, args = get_origin(annotation), get_args(annotation)
    if origin in (types.UnionType, Union):
        return any(_matches(value, arg) for arg in args)
    if origin is Literal:
        return any(type(value) is type(arg) and value == arg for arg in args)
    if origin is tuple:
        if type(value) is not tuple:
            return False
        if len(args) == 2 and args[1] is Ellipsis:
            return all(_matches(v, args[0]) for v in value)
        return len(value) == len(args) and all(
            _matches(v, t) for v, t in zip(value, args)
        )
    if annotation in (str, int, float, bool, type(None)):
        return type(value) is annotation
    return type(value) is annotation


def _decode(value):
    if type(value) is dict:
        tag = value.get("type")
        if tag == "datetime" and set(value) == {"type", "value"}:
            result = datetime.fromisoformat(value["value"])
            if result.utcoffset() is None:
                raise ValueError("naive prepared datetime")
            return result
        if (
            tag == "tuple"
            and set(value) == {"type", "items"}
            and type(value["items"]) is list
        ):
            return tuple(_decode(v) for v in value["items"])
        if tag in _TYPES and set(value) == {"type", "fields"}:
            cls = _TYPES[tag]
            if type(value["fields"]) is not dict or set(value["fields"]) != set(
                _snapshot_fields(cls)
            ):
                raise ValueError("incomplete prepared fields")
            decoded = {k: _decode(v) for k, v in value["fields"].items()}
            hints = get_type_hints(cls)
            if not all(_matches(v, hints[k]) for k, v in decoded.items()):
                raise ValueError("wrong typed prepared field")
            return cls(**decoded)
        raise ValueError("unknown prepared tag or fields")
    if value is None or type(value) in (str, int, bool):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    raise ValueError("unsupported encoded value")


def encode_prepared(value):
    if type(value) is not wk.PreparedWorldChange:
        raise ValueError("prepared type required")
    audience = any(
        isinstance(getattr(operation, "metadata", None), wk.AudienceAssertionMetadata)
        or any(
            isinstance(fact.metadata, wk.AudienceAssertionMetadata)
            for fact in getattr(operation, "facts", ())
        )
        for operation in value.prepared_operations
    )
    return {"schema": AUDIENCE_CODEC if audience else CODEC, "value": _encode(value)}


def decode_prepared(packet):
    if set(packet) != {"schema", "value"} or packet["schema"] not in (CODEC, AUDIENCE_CODEC):
        raise ValueError("unknown prepared codec")
    result = _decode(packet["value"])
    if type(result) is not wk.PreparedWorldChange or canonical(
        encode_prepared(result)
    ) != canonical(packet):
        raise ValueError("lossy prepared encoding")
    return result


def runtime(repository, domain, profile, *, now, operation_id):
    return DungeonMindWorldKeeperRuntime(
        repository=repository,
        domain_contract=domain,
        semantic_profile=profile,
        clock=lambda: now,
        prepared_id_factory=lambda: operation_id,
    )


class _SavedPublication:
    """Supply the immutable result to Core's exact verifier without a writer."""

    def __init__(self, reader, publication, check):
        self.reader = reader
        self.publication = publication
        self.check = check

    def get_revision(self, space_id, revision_id):
        self.check()
        receipt = self.publication.publication_receipt
        if space_id != receipt.space_id or revision_id not in (
            receipt.expected_parent_revision_id, receipt.published_revision_id,
        ):
            raise PersistenceIntegrityError("Publication replay selected an unrelated revision.")
        return self.reader.get_revision(space_id, revision_id)

    def publish_prospective_publication(self, command, publication_id, _request_sha, _results):
        # Core compares the returned receipt and bindings with the compiled command.
        self.check()
        receipt = self.publication.publication_receipt
        if (command.space_id, publication_id) != (receipt.space_id, receipt.publication_id):
            raise PersistenceIntegrityError("Publication replay selected an unrelated publication.")
        return self.publication


def verify_saved_publication(reader, publication, prepared, domain, profile, *, check, confirmed_by):
    """Verify the original command and child using an already saved result and a reader."""
    checked = runtime(
        _SavedPublication(reader, publication, check), domain, profile,
        now=prepared.prepared_at, operation_id=prepared.dungeonmind_publication_id,
    )
    return checked.commit_prepared_change(prepared, confirmed_by=confirmed_by)


def verify_prepared_parent(prepared, context):
    def ref(value):
        return {
            "authority_id": value.authority_id,
            "revision": value.revision,
            "descriptor_sha256": value.descriptor_sha256,
        }

    if (
        prepared.space_id != context["space_id"]
        or prepared.expected_parent_revision_id != context["revision_id"]
        or prepared.parent_graph_payload_sha256 != context["graph_sha256"]
        or ref(prepared.domain_contract_ref) != context["domain_ref"]
        or ref(prepared.semantic_profile_ref) != context["profile_ref"]
    ):
        raise ValueError("reviewed native parent changed during WK preparation")
