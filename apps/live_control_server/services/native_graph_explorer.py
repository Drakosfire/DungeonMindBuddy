"""Authenticated read/write projection of the selected managed native World.

Core remains the graph and receipt authority. APP-STATE stores only a bounded
principal/World-scoped operation journal, while WorldKeeper prepares and commits
the supported typed create/connect intents.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime
import hashlib
import re
import unicodedata
from typing import Any, Iterator

from pydantic_core import from_json, to_json
from graph_memory.vnext.world_vocabulary import ReviewRequired, authored_relationship

from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
from dungeonmind.application.vnext.materialization import NATIVE_VNEXT_GRAPH_SCHEMA
from dungeonmind.application.vnext import open_admitted_native_text
from dungeonmind.contracts.vnext.common import LabelsAnyVisibility
from dungeonmind.contracts.vnext.native_source import (
    NativeTextEvidenceSpanRequestV1,
    NativeTextSourceAdmissionV1,
    NativeTextSourceOriginV1,
)
from dungeonmind.domain.errors import PersistenceUnavailableError
from dungeonmind.infrastructure.postgres.record_head import read_record_head_if_active
from apps.live_control_server.integrations.worldkeeper.record_graph_review import CODEC as RECORD_REVIEW
from . import native_graph_display as display
from .native_graph_display import DisplayEdit
from .graph_writer import ConnectObjects, CreateAndConnect, CreateNamedObject, GraphWriteBinding, compile_graph_write

from application_state.errors import ApplicationStateError
from application_state.graph_support import GraphSupportGeneration
from application_state.native_graph_explorer import (
    NativeGraphExplorerStore,
    NativeGraphExplorerStoreUnavailable,
    canonical_json,
    sha256_text,
)
from apps.live_control_server.integrations.dungeonmind import (
    native_registry_source as native,
)
from apps.live_control_server.integrations.worldkeeper import (
    registry_standing_consumer as transport,
)
from apps.live_control_server.models.native_graph_explorer import (
    NativeGraphExplorerConnectRequest,
    NativeGraphExplorerCreateAndConnectRequest,
    NativeGraphExplorerCreateRequest,
    NativeGraphExplorerOperationRequest,
    NativeGraphExplorerPrepareRequest,
    NativeGraphExplorerFindRequest,
    NativeGraphExplorerGraphRequest,
    NativeGraphExplorerWorldRequest,
    canonical_operation_id,
    saved_create_model,
)
from apps.live_control_server.models.native_graph_inspection import (
    InspectionPin,
    InspectionScope,
)
from apps.live_control_server.services.agent_graph_auth import (
    NativeGraphPrincipal,
    require_native_graph_gm,
)
from apps.live_control_server.services import native_graph_inspection
from apps.live_control_server.services.world_graph_projection import (
    WorldGraphProjectionServiceError,
)
from graph_memory.vnext.domain_runtime import GM_LABEL


PRODUCER = "dungeonbuddy:native-graph-explorer-v1"
SOURCE_NAMESPACE = "dungeonbuddy.native_graph_explorer"
SOURCE_CLASSIFICATION = "dungeonbuddy.source:worldbuilding"
MAX_NAME_BYTES = 128
MAX_LABEL_BYTES = 128
MAX_GRAPH_RESPONSE_BYTES = 8 * 1024 * 1024
_CUSTOM_LABEL = re.compile(r"^[a-z0-9]+(?:[._-][a-z0-9]+)*$")


class NativeGraphExplorerError(Exception):
    """Safe user-facing failure without provider/database exception details."""

    def __init__(self, code: str, message: str, status: int = 409) -> None:
        super().__init__(message)
        self.code = code
        self.status = status


class NativeGraphOutcomeUnverified(NativeGraphExplorerError):
    """The caller cannot verify a reviewed operation. Preserve its HTTP status."""


def _now() -> datetime:
    return datetime.now(UTC)


def _iso_now() -> str:
    return _now().isoformat()


def _parse_operation_id(value: str) -> str:
    try:
        return canonical_operation_id(value)
    except (ValueError, TypeError, AttributeError):
        raise NativeGraphExplorerError(
            "invalid_operation_id", "operation_id must be a canonical UUID.", 422
        ) from None


def _require_access(principal: NativeGraphPrincipal, managed_world_id: str) -> None:
    from apps.live_control_server.services.hosted_native_graph_access import (
        require_explorer_access,
    )

    require_explorer_access(principal, managed_world_id)


def _require_gm(principal: NativeGraphPrincipal) -> NativeGraphPrincipal:
    try:
        return require_native_graph_gm(principal)
    except Exception:
        raise NativeGraphExplorerError(
            "graph_gm_required",
            "GM authority is required for native Graph access.",
            403,
        ) from None


def _resolve_binding(managed_world_id: str) -> dict[str, Any]:
    return _read_binding(managed_world_id)[0]


def _read_binding(
    managed_world_id: str, *, include_graph_support: bool = False, required_owner_subject: str | None = None,
) -> tuple[dict[str, Any], GraphSupportGeneration | None]:
    try:
        if required_owner_subject is not None:
            bound, support = native.binding_for_owner(
                managed_world_id, required_owner_subject, include_graph_support=include_graph_support,
            )
        else:
            bound, support = (
                native.binding_with_support(managed_world_id)
                if include_graph_support else (native.binding(managed_world_id), None)
            )
    except WorldGraphProjectionServiceError as exc:
        raise NativeGraphExplorerError(
            getattr(exc, "code", "managed_world_unavailable"),
            "The selected managed World has no usable native Graph binding.",
            getattr(exc, "status_code", 409),
        ) from None
    except Exception:
        raise NativeGraphExplorerError(
            "managed_world_unavailable",
            "The selected managed World could not be verified.",
            503,
        ) from None
    if (
        bound.get("managed_world_id") != managed_world_id
        or not isinstance(bound.get("native_world_id"), str)
        or not bound.get("native_world_id")
        or type(bound.get("binding_version")) is not int
        or bound["binding_version"] < 1
    ):
        raise NativeGraphExplorerError(
            "managed_world_binding_invalid",
            "The selected managed World binding could not be verified.",
            503,
        )
    return bound, support


def _authorized_binding(
    world_id: str,
    principal: NativeGraphPrincipal,
    *,
    authorize_after_read: bool = False,
    include_graph_support: bool = False,
) -> tuple[dict[str, Any], GraphSupportGeneration | None]:
    from .hosted_native_graph_access import _denied, static_graph_owner_subject

    owner = static_graph_owner_subject(principal, world_id)
    if owner is not None:
        try:
            return _read_binding(
                world_id, include_graph_support=include_graph_support, required_owner_subject=owner,
            )
        except NativeGraphExplorerError as exc:
            if exc.status == 403:
                raise _denied() from None
            if exc.status >= 500:
                # A failed binding read must not hide a concurrent access revocation.
                _require_access(principal, world_id)
            raise

    if not authorize_after_read:
        _require_access(principal, world_id)
    try:
        if include_graph_support:
            return _read_binding(world_id, include_graph_support=True)
        return _resolve_binding(world_id), None
    finally:
        if authorize_after_read:
            _require_access(principal, world_id)


def _assert_binding(
    expected: dict[str, Any],
    principal: NativeGraphPrincipal,
    *,
    authorize_after_read: bool = False,
    include_graph_support: bool = False,
) -> GraphSupportGeneration | None:
    current, support = _authorized_binding(
        expected["managed_world_id"], principal, authorize_after_read=authorize_after_read,
        include_graph_support=include_graph_support,
    )
    if current != expected:
        raise NativeGraphExplorerError(
            "binding_changed",
            "The selected World binding changed. Refresh the selection before continuing.",
            409,
        )
    return support


@contextmanager
def hosted_response_binding(principal: NativeGraphPrincipal, managed_world_id: str):
    """Check access at admission and before returning a result at the admitted binding."""
    expected = None
    if principal.auth_method in {"hosted_owner", "hosted_guest"}:
        expected, _ = _authorized_binding(managed_world_id, principal)
    else:
        _require_access(principal, managed_world_id)
    yield
    if expected is None:
        _require_access(principal, managed_world_id)
    else:
        _assert_binding(expected, principal, authorize_after_read=True)


@contextmanager
def _open_store(
    principal: NativeGraphPrincipal, managed_world_id: str
) -> Iterator[NativeGraphExplorerStore]:
    store: NativeGraphExplorerStore | None = None
    try:
        store = NativeGraphExplorerStore(principal.subject, managed_world_id)
        yield store
    except NativeGraphExplorerStoreUnavailable:
        raise NativeGraphExplorerError(
            "application_state_unavailable",
            "Buddy application state is unavailable. The operation outcome could not be verified; keep the same operation ID and check its status before retrying.",
            503,
        ) from None
    except ApplicationStateError:
        raise NativeGraphExplorerError(
            "application_state_unavailable",
            "Buddy application state is unavailable. The operation outcome could not be verified; keep the same operation ID and check its status before retrying.",
            503,
        ) from None
    finally:
        if store is not None:
            store.close()


def _profile_capabilities(profile: Any) -> dict[str, Any]:
    predicates = {
        item.term: set(item.allowed_value_kinds)
        for item in getattr(profile, "predicates", ())
    }
    classifications = set(getattr(profile, "classification_terms", ()))
    name_supported = "literal" in predicates.get("dnd5e:name", set())
    classification_supported = "term_ref" in predicates.get(
        "dnd5e:classification", set()
    )
    object_kinds = []
    if name_supported and classification_supported and "dnd5e:npc" in classifications:
        object_kinds.append("person")
    if (
        name_supported
        and classification_supported
        and "dnd5e:location" in classifications
    ):
        object_kinds.append("location")
    custom_relationships = any(
        item.namespace == "dungeonbuddy.custom"
        and "entity_ref" in item.allowed_value_kinds
        for item in getattr(profile, "open_predicate_namespaces", ())
    )
    predicate_labels = [
        predicate.split(":", 1)[1]
        for predicate, value_kinds in predicates.items()
        if "entity_ref" in value_kinds and ":" in predicate and predicate != "dungeonbuddy:allied_with"
    ]
    label_counts = Counter(predicate_labels)
    allowed_predicates = sorted(
        label for label, count in label_counts.items() if count == 1
    )
    return {
        "create": bool(object_kinds),
        "create_pc": name_supported and classification_supported
        and "dnd5e:player_character" in classifications,
        "connect": bool(allowed_predicates or custom_relationships),
        "rename": False,
        "delete": False,
        "object_kinds": object_kinds,
        "allowed_predicates": allowed_predicates,
        "allows_custom_predicates": bool(custom_relationships),
    }


def _native_predicate(label: str, profile: Any) -> str:
    matches = [
        predicate.term
        for predicate in getattr(profile, "predicates", ())
        if "entity_ref" in set(getattr(predicate, "allowed_value_kinds", ()))
        and predicate.term != "dungeonbuddy:allied_with"
        and predicate.term.split(":", 1)[-1] == label
    ]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise NativeGraphExplorerError(
            "ambiguous_predicate",
            "The selected World descriptor has multiple predicates with that label. Choose an unambiguous registered label.",
            409,
        )
    allows_custom = any(
        item.namespace == "dungeonbuddy.custom"
        and "entity_ref" in item.allowed_value_kinds
        for item in getattr(profile, "open_predicate_namespaces", ())
    )
    if allows_custom:
        try:
            rule = authored_relationship(label)
        except ReviewRequired:
            rule = None
        if rule and not rule.reverse and rule.term.startswith("dungeonbuddy.custom:"):
            return rule.term
        if rule and rule.term in {
            p.term for p in profile.predicates if "entity_ref" in p.allowed_value_kinds
        }:
            label = rule.term.split(":", 1)[1]
            prefix = "Swap the endpoints and use" if rule.reverse else "Use"
            raise NativeGraphExplorerError(
                "canonical_predicate_required", f"{prefix} {label} for this relationship.", 409,
            )
    raise NativeGraphExplorerError(
        "unsupported_predicate",
        "The selected World descriptor does not permit that relationship label.",
        409,
    )


def _edge_label(predicate: str) -> str:
    return predicate.removeprefix("dungeonbuddy.custom:").rsplit(":", 1)[-1]


def _display_name(entity_id: str, names: set[str]) -> str:
    if len(names) == 1:
        return next(iter(names))
    label = "Multiple recorded names" if names else "Unnamed object"
    return f"{label} · {entity_id[-8:]}"


def _node_kind(terms: set[str]) -> str:
    if terms == {"dnd5e:npc"}:
        return "person"
    if terms == {"dnd5e:location"}:
        return "location"
    return "object"


def _project_graph(
    bound: dict[str, Any], scope: InspectionPin, listing, assertions, profile: Any
) -> dict[str, Any]:
    try:
        revision_id = scope.revision_id
        native_world_id = scope.native_world_id
        digest = listing.identity.graph_payload_sha256
        complete = listing.completeness.status == "complete"
        if (
            scope.managed_world_id != bound["managed_world_id"]
            or native_world_id != bound["native_world_id"]
            or scope.binding_version != bound["binding_version"]
            or listing.identity.space_id != native_world_id
            or listing.identity.revision_id != revision_id
        ):
            raise ValueError("catalogue identity changed")
    except (KeyError, TypeError, ValueError, AttributeError):
        raise NativeGraphExplorerError(
            "native_graph_integrity_failure",
            "The native Graph catalogue could not be verified at its pinned revision.",
            503,
        ) from None

    try:
        names = defaultdict(list)
        classifications = defaultdict(list)
        edge_rows: list[dict[str, str]] = []
        all_assertion_ids: set[str] = set()
        represented_assertion_ids: set[str] = set()
        entity_ids = {row.entity_id for row in listing.entities}
        for row in assertions:
            assertion_id = row.assertion_id
            subject = row.subject_entity_id
            predicate = row.predicate
            value = row.value
            if not isinstance(assertion_id, str) or not isinstance(subject, str):
                raise ValueError("invalid admitted assertion")
            all_assertion_ids.add(assertion_id)
            if predicate == "dnd5e:name" and value.kind == "literal":
                if isinstance(value.value, str):
                    names[subject].append((assertion_id, value.value))
            elif predicate == "dnd5e:classification" and value.kind == "term_ref":
                if isinstance(value.term, str):
                    classifications[subject].append((assertion_id, value.term))
            elif value.kind == "entity_ref":
                target = value.entity_id
                if (
                    subject in entity_ids
                    and target in entity_ids
                    and isinstance(predicate, str)
                ):
                    label = _edge_label(predicate)
                    edge_rows.append(
                        {
                            "id": assertion_id,
                            "source_id": subject,
                            "target_id": target,
                            "predicate": label,
                        }
                    )
                    represented_assertion_ids.add(assertion_id)

        return _render_graph(
            native_world_id, revision_id, digest, complete, profile, entity_ids,
            names, classifications, edge_rows, len(all_assertion_ids), represented_assertion_ids,
        )
    except NativeGraphExplorerError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError):
        raise NativeGraphExplorerError(
            "native_graph_integrity_failure",
            "The native Graph catalogue could not be safely projected.",
            503,
        ) from None



def _render_graph(
    native_world_id, revision_id, digest, complete, profile, entity_ids,
    names, classifications, edge_rows, assertion_count, represented_assertion_ids,
) -> dict[str, Any]:
    nodes: list[dict[str, Any]] = []
    reason_codes: set[str] = set()
    limitations: set[str] = {
        "Native rename and deletion are unavailable in the current WorldKeeper operation contract."
    }
    capabilities = _profile_capabilities(profile)
    if "event" not in capabilities["object_kinds"]:
        limitations.add(
            "Event creation is unavailable because the selected native descriptor does not declare an event classification."
        )
    for entity_id in entity_ids:
        name_rows = names.get(entity_id, ())
        class_rows = classifications.get(entity_id, ())
        entity_names = {value for _, value in name_rows}
        entity_terms = {value for _, value in class_rows}
        name = _display_name(entity_id, entity_names)
        if len(entity_names) == 1:
            represented_assertion_ids.update(claim_id for claim_id, _ in name_rows)
        elif not entity_names:
            reason_codes.add("entity_name_missing")
        else:
            reason_codes.add("entity_name_conflict")
        if len(entity_terms) == 1:
            represented_assertion_ids.update(claim_id for claim_id, _ in class_rows)
        elif len(entity_terms) > 1:
            reason_codes.add("entity_classification_ambiguous")
        nodes.append(
            {
                "id": entity_id,
                "name": name,
                "kind": _node_kind(entity_terms),
                # Presentation only: retain the exact distinct admitted values
                # from this same pinned catalogue, without identity inference.
                "presentation": {
                    "recorded_names": sorted(entity_names),
                    "classification_terms": sorted(entity_terms),
                },
            }
        )
    omitted_assertions = assertion_count - len(represented_assertion_ids)
    if omitted_assertions:
        reason_codes.add("non_graph_assertions")
        limitations.add(
            "Some admitted native assertions are not displayed by the current node-and-edge canvas."
        )
    if "entity_name_missing" in reason_codes:
        limitations.add(
            "Some native objects have no admitted name assertion; stable identity remains visible."
        )
    if "entity_name_conflict" in reason_codes:
        limitations.add(
            "Some native objects have multiple admitted names; the canvas does not choose one as authoritative."
        )
    if "entity_classification_ambiguous" in reason_codes:
        limitations.add(
            "Some native objects have multiple admitted classifications; they are shown as generic objects."
        )
    projection_complete = complete and not omitted_assertions and not reason_codes
    graph = {
        "world_id": native_world_id,
        "revision_id": revision_id,
        "graph_sha256": digest,
        "nodes": sorted(
            nodes, key=lambda item: (item["name"].casefold(), item["id"])
        ),
        "edges": sorted(edge_rows, key=lambda item: item["id"]),
        "storage": "postgres",
        "capabilities": capabilities,
        "limitations": sorted(limitations),
        "completeness": {
            "status": "complete" if projection_complete else "partial",
            "listed_entities": len(nodes),
            "omitted_entities": 0,
            "unexamined_entities": 0,
            "listed_assertions": len(represented_assertion_ids),
            "omitted_assertions": omitted_assertions,
            "unexamined_assertions": 0 if complete else assertion_count,
            "reasons": sorted(
                reason_codes | (set() if complete else {"core_listing_incomplete"})
            ),
        },
    }
    if digest is None:
        graph["display_revision"] = revision_id
    # Measure the full projection before compaction. Key order affects
    # receipt digests, but not the length of this UTF-8 JSON payload.
    if len(to_json(graph)) > MAX_GRAPH_RESPONSE_BYTES:
        raise NativeGraphExplorerError(
            "native_graph_response_limit",
            "The selected World graph is too large for one safe explorer response.",
            413,
        )
    return graph

def incomplete_identity_lookup(graph: dict[str, Any]) -> bool:
    """A truncated listing can hide namesakes. Omitted non-graph facts cannot."""
    coverage = graph["completeness"]
    return "core_listing_incomplete" in coverage.get("reasons", ()) or any(
        coverage.get(k) for k in ("omitted_entities", "unexamined_entities", "unexamined_assertions")
    )


def _graph_envelope(
    bound: dict[str, Any],
    principal: NativeGraphPrincipal,
    *,
    revision_id: str | None = None,
    reuse_graph_proof: bool = False,
    compact: bool = False,
    authorize_after_binding: bool = False, conditional=None,
    mark: Callable[[str], None] | None = None,
    measure: Callable[[str, float], None] | None = None,
) -> dict[str, Any]:
    try:
        scope = (
            InspectionScope(managed_world_id=bound["managed_world_id"])
            if revision_id is None
            else InspectionPin(
                managed_world_id=bound["managed_world_id"],
                native_world_id=bound["native_world_id"],
                binding_version=bound["binding_version"],
                revision_id=revision_id,
            )
        )
        admitted_bound, pin, listing, assertions, profile = native_graph_inspection.presentation_records(
            scope, principal, reuse_graph_proof=reuse_graph_proof, mark=mark, measure=measure,
            conditional=conditional, admitted_binding=bound,
        )
        if admitted_bound != bound:
            raise native_graph_inspection.InspectionUnavailable("native_inspection_binding_changed")
        if mark:
            mark("projection_binding")
        if conditional is None or not conditional.matched:
            graph = _project_graph(bound, pin, listing, assertions, profile)
            if mark:
                mark("projection")
    except NativeGraphExplorerError:
        raise
    except Exception:
        raise NativeGraphExplorerError(
            "native_graph_unavailable",
            "The selected native World graph is unavailable or its readback could not be verified.",
            503,
        ) from None
    envelope = None
    if conditional is None or not conditional.matched:
        envelope = {
            "schema": "dmb_native_graph_explorer_v1",
            "managed_world_id": bound["managed_world_id"],
            "native_world_id": bound["native_world_id"],
            "binding_version": bound["binding_version"],
            "graph": graph,
        }
        if compact:
            envelope = _compact_graph_envelope(envelope)
    support = _assert_binding(
        bound, principal, authorize_after_read=authorize_after_binding,
        include_graph_support=conditional is not None and conditional.display_base is not None,
    )
    if conditional is not None:
        conditional.finish_display(support)
    return envelope


def _name_groups(pairs):
    grouped = defaultdict(set)
    for subject, value in pairs:
        grouped[subject].add(value)
    return grouped


def _namesakes(pairs):
    matching = defaultdict(set)
    for subject, alias in pairs:
        matching[alias.casefold().removeprefix("the ")].add(subject)
    return frozenset(
        subject for group in matching.values() if len(group) > 1 for subject in group
    )


def _action_nodes(aliases, kinds, summaries):
    names = _name_groups(aliases)
    terms = _name_groups(kinds)
    details = defaultdict(set)
    for subject, value in summaries:
        if (
            isinstance(value, str)
            and value.strip()
            and not value.lstrip().startswith(("{", "["))
        ):
            details[subject].add(" ".join(value.split())[:200])
    return [
        dict(
            id=key,
            kind=_node_kind(terms[key]),
            presentation=dict(
                recorded_names=sorted(values),
                **(
                    {"detail": next(iter(details[key]))}
                    if len(details[key]) == 1
                    else {}
                ),
            ),
        )
        for key, values in names.items()
    ]


def _snapshot_action_nodes(read, message):
    index = read.parsed

    # A raw match can nominate a fact for admission, never supply a name.
    def words(text):
        return set(re.findall(r"\w+|[^\w\s]", text.casefold()))

    requested = words(message)
    candidates = []
    for key in index.lookup_predicate_assertions("dnd5e:name"):
        value = index.get_assertion(key).value
        if (
            value.kind == "literal"
            and isinstance(value.value, str)
            and not requested.isdisjoint(words(value.value))
        ):
            candidates.append(key)

    def admitted_rows(keys):
        if keys:
            admission, _ = read.evaluate_candidates(tuple(sorted(keys)))
            for key in admission.admitted_assertion_ids:
                yield index.get_assertion(key)

    aliases = [
        (row.subject_entity_id, row.value.value) for row in admitted_rows(candidates)
    ]
    classes = [
        row.assertion_id
        for subject in _name_groups(aliases)
        for row in index.get_subject_assertions(subject)
        if row.predicate == "dnd5e:classification" and row.value.kind == "term_ref"
    ]
    terms = [(row.subject_entity_id, row.value.term) for row in admitted_rows(classes)]
    summaries = [
        row.assertion_id
        for subject in _namesakes(aliases)
        for row in index.get_subject_assertions(subject)
        if row.predicate == "dnd5e:summary" and row.value.kind == "literal"
    ]
    return _action_nodes(
        aliases,
        terms,
        ((row.subject_entity_id, row.value.value) for row in admitted_rows(summaries)),
    )


def action_candidates(
    world_id: str,
    principal: NativeGraphPrincipal,
    message: str,
    *,
    if_changed_from: tuple[str, int, str] | None = None,
) -> dict | None:
    """Use uncapped native witnesses. Ranked top-k hits cannot establish unique names."""
    _require_gm(principal)
    _require_access(principal, world_id)
    bound = _resolve_binding(world_id)
    from . import native_graph_record_admission as admission

    try:
        context = admission.record_name_scope(bound, principal)
        if context is not None:
            head, profile = context.head, context.profile
            revision = head.revision_id
            # A repeated hint carries only a revision. Source withdrawal can
            # hide its fixed endpoint without advancing that revision.
            matches = admission.action_matches(
                context, bound, principal, message, _namesakes
            )
            nodes = _action_nodes(matches.names, matches.terms, matches.details)
        else:
            admitted, read, _, pin, profile = native_graph_inspection._pinned(
                InspectionScope(managed_world_id=world_id),
                principal,
                parsed_cache=native_graph_inspection._shared_parsed_cache,
            )
            if admitted != bound:
                raise ValueError("World binding changed")
            revision = pin.revision_id
            if if_changed_from == (pin.native_world_id, pin.binding_version, revision):
                return None
            nodes = _snapshot_action_nodes(read, message)
    except NativeGraphExplorerError:
        raise
    except Exception as exc:
        raise NativeGraphExplorerError(
            "native_graph_unavailable", "Graph name lookup unavailable.", 503
        ) from exc
    finally:
        _assert_binding(bound, principal, authorize_after_read=True)
    return dict(
        native_world_id=bound["native_world_id"],
        binding_version=bound["binding_version"],
        graph=dict(
            nodes=nodes,
            revision_id=revision,
            capabilities=_profile_capabilities(profile),
            completeness=dict(status="complete"),
        ),
    )



def _revalidate_compact_graph(bound, principal, conditional) -> str | None:
    """Revalidate the retained compact response after ordinary Graph admission."""
    repo = native.read_repository()
    if not native.allows_direct_record_metadata(repo):
        return None
    space = bound["native_world_id"]

    def read_head():
        return read_record_head_if_active(
            repo.record_database,
            space_id=space,
            expected_revision_id=None,
            authorize=lambda _conn, selected, revision: selected == space and revision is None,
        )

    try:
        head = read_head()
        if head is None or head.graph_schema not in (
            NATIVE_VNEXT_GRAPH_SCHEMA, NATIVE_AUDIENCE_GRAPH_SCHEMA,
        ):
            return None
        base = display.current_base(principal, bound, head, conditional.admitted_support)
        phase = "verified_head_revalidation"
        if conditional.can_restore_projection and conditional.offer_persisted_projection(base):
            # App storage may have been read while Core advanced or withdrew a source.
            if read_head() != head:
                return None
        if not conditional.revalidation_matches(base):
            proof = conditional.retained_source_proof(base)
            if proof is None:
                return None
            # A global source change can leave every dependency of this
            # exact listing unchanged. Verify them in the new source view.
            with repo.open_native_source_read_scope(space) as view:
                if view.epoch != head.source_epoch or not proof.matches(view):
                    return None
            if read_head() != head:
                return None
            phase = "verified_source_revalidation"
    except PersistenceUnavailableError:
        return None
    native.resolve_dungeonbuddy_descriptors(
        domain_ref=head.domain_contract_ref, profile_ref=head.semantic_profile_ref,
    )
    support = _assert_binding(
        bound, principal, authorize_after_read=True, include_graph_support=True,
    )
    conditional.finish_display(support)
    conditional.matched = conditional.display_token is not None
    if not conditional.matched:
        conditional.admitted_support = support
        return None
    return phase


def recent_connections(request: NativeGraphExplorerWorldRequest, principal: NativeGraphPrincipal):
    """Build a short startup sample from current admitted relationships."""
    from dungeonmind.application.vnext.admission import AlwaysAdmitPolicy
    from dungeonmind.application.vnext.errors import KnowledgeStaleParentRevisionError
    from dungeonmind.infrastructure.postgres.record_facts import (
        RecentRecordRelationshipQuery,
        read_visible_recent_record_relationships,
    )

    from . import native_graph_record_admission as admission

    _require_gm(principal)
    if principal.auth_method == "hosted_guest":
        raise NativeGraphExplorerError("recent_connections_forbidden", "World owner access is required.", 403)
    bound, support = _authorized_binding(request.managed_world_id, principal, include_graph_support=True)
    if support is None:
        return None
    context = admission.record_name_scope(bound, principal)
    if context is None:
        return None
    query = RecentRecordRelationshipQuery(8, frozenset({"dnd5e:name"}))

    def authorize(_conn, selected, projection):
        _assert_binding(bound, principal, authorize_after_read=True)
        return selected == query and projection == context.projection

    try:
        result = read_visible_recent_record_relationships(
            context.database,
            query=query,
            request=context.projection,
            domain_contract=context.domain,
            semantic_profile=context.profile,
            domain_policy=AlwaysAdmitPolicy(policy_id=admission.DUNGEONBUDDY_POLICY_ID),
            source_projection=admission.project_current_document_sources,
            authorize=authorize,
        )
    except KnowledgeStaleParentRevisionError as exc:
        raise NativeGraphExplorerError(
            "stale_revision", "The Graph changed while opening. Try again.", 409,
        ) from exc
    if result is None or not result.relationships:
        return None
    head = context.head
    if (
        result.head != head
        or admission._active_head(context.database, bound, principal) != head
        or _assert_binding(bound, principal, authorize_after_read=True, include_graph_support=True) != support
    ):
        raise NativeGraphExplorerError("stale_revision", "The Graph changed while opening. Try again.", 409)

    names = defaultdict(set)
    for claim in result.details:
        if claim.value.kind == "literal" and isinstance(claim.value.value, str):
            names[claim.subject_entity_id].add(claim.value.value)

    def endpoint(key):
        return {"id": key, "label": _display_name(key, names[key])}

    return {
        "scope": InspectionPin(
            managed_world_id=request.managed_world_id, native_world_id=head.space_id,
            binding_version=bound["binding_version"], revision_id=head.revision_id,
        ).model_dump(mode="json"),
        "connections": [
            {
                "id": claim.assertion_id, "predicate": _edge_label(claim.predicate),
                "source": endpoint(claim.subject_entity_id), "target": endpoint(claim.value.entity_id),
            }
            for claim in result.relationships
        ],
    }


def find_objects(
    request: NativeGraphExplorerFindRequest, principal: NativeGraphPrincipal,
) -> dict[str, Any]:
    """Resolve an exact recorded name through the active identity index."""
    from dungeonmind.application.vnext.errors import KnowledgeStaleParentRevisionError
    from dungeonmind.infrastructure.postgres.record_identity import read_record_identities

    from . import native_graph_record_admission as admission
    from .native_graph_reads import _navigation_labels
    from .native_graph_record_assertion import _check_entity, _options

    _require_gm(principal)
    if principal.auth_method == "hosted_guest":
        raise NativeGraphExplorerError("find_forbidden", "Find requires World owner access.", 403)
    bound, _ = _authorized_binding(request.managed_world_id, principal)
    try:
        repo = native.read_repository()
        head = (
            admission._active_head(repo.record_database, bound, principal)
            if type(repo) is native.GraphReadRepository else None
        )
        if head is None:
            raise NativeGraphExplorerError("find_unavailable", "Find is available when the Graph opens.", 409)
        pin = InspectionPin(
            managed_world_id=request.managed_world_id,
            native_world_id=head.space_id,
            binding_version=bound["binding_version"],
            revision_id=head.revision_id,
        )
        predicate = "dnd5e:name"
        ids = frozenset()
        names = frozenset((request.query.strip(),))
        options = _options(bound, pin, principal, (predicate, ids, names))
        check = options.pop("authorize")

        def authorize(conn, space, revision, selected_predicate, selected_ids, selected_names):
            return check(conn, space, revision, (selected_predicate, selected_ids, selected_names))

        rows = read_record_identities(
            repo.record_database, name_predicate=predicate, entity_ids=ids,
            labels=names, authorize=authorize, **options,
        )
        matches = {}
        for row in rows[:20]:
            key = row.identity.entity_id
            _check_entity(pin, key, row)
            matches[key] = row
        if admission._active_head(repo.record_database, bound, principal) != head:
            raise NativeGraphExplorerError("stale_revision", "The Graph changed. Try your search again.", 409)
        labels = _navigation_labels(matches)
        return {
            "scope": pin.model_dump(mode="json"),
            "matches": [{"node_id": key, "label": labels[key]} for key in matches],
        }
    except KnowledgeStaleParentRevisionError as exc:
        raise NativeGraphExplorerError("stale_revision", "The Graph changed. Try your search again.", 409) from exc
    finally:
        _assert_binding(bound, principal, authorize_after_read=True)



def _advance_retained_record_display(bound, principal, conditional):
    """Repin an admitted hosted overview across verified evidence append events."""
    from dungeonmind.infrastructure.postgres.record_display_advance import (
        verify_evidence_only_record_advance,
    )

    from . import native_graph_record_admission as admission

    retained = conditional.previous_projection
    if retained is None or retained.display_base is None or retained.source_proof is None:
        return None
    previous = retained.display_base
    context = admission.record_name_scope(bound, principal)
    if context is None:
        return None
    head = context.head
    base = display.current_base(principal, bound, head, conditional.admitted_support)
    if (
        base is None
        or previous.revision == base.revision
        or previous.epoch > base.epoch
        or replace(previous, revision=base.revision, epoch=base.epoch, support=base.support) != base
    ):
        return None

    def authorize(_conn, space, retained_revision, revision):
        if (space, retained_revision, revision) != (head.space_id, previous.revision, head.revision_id):
            return False
        _assert_binding(bound, principal, authorize_after_read=True)
        return True

    try:
        if not verify_evidence_only_record_advance(
            context.database, retained_revision_id=previous.revision,
            expected_head=head, authorize=authorize,
        ):
            return None
        with native.read_repository().open_native_source_read_scope(head.space_id) as view:
            if view.epoch != head.source_epoch or not retained.source_proof.matches(view):
                return None
    except PersistenceUnavailableError:
        return None

    envelope = from_json(retained.body)
    if envelope["schema"] != "dmb_native_graph_current_display_v1":
        return None
    snapshot = envelope["graph"]
    if (
        snapshot["display_revision"] != previous.revision
        or snapshot["revision_id"] != previous.revision
        or snapshot["graph_sha256"] is not None
    ):
        return None
    snapshot["revision_id"] = snapshot["display_revision"] = head.revision_id
    if (
        admission._active_head(context.database, bound, principal) != head
        or _assert_binding(bound, principal, authorize_after_read=True, include_graph_support=True)
        != conditional.admitted_support
    ):
        return None
    conditional.display_base = base
    conditional.finish_display(conditional.admitted_support)
    conditional.capture(None, retained.source_proof)
    return envelope


def _current_record_display(bound, principal, conditional, mark):
    from dungeonmind.application.vnext.admission import AlwaysAdmitPolicy
    from dungeonmind.application.vnext.errors import KnowledgeStaleParentRevisionError
    from dungeonmind.infrastructure.postgres.record_display import read_visible_record_display

    from . import native_graph_record_admission as admission

    if conditional.admitted_support is None:
        return None
    context = admission.record_name_scope(bound, principal)
    if context is None:
        return None

    def authorize(_conn, request):
        _assert_binding(bound, principal, authorize_after_read=True)
        return request == context.projection

    try:
        result = read_visible_record_display(
            context.database,
            name_predicate="dnd5e:name",
            classification_predicate="dnd5e:classification",
            request=context.projection,
            domain_contract=context.domain,
            semantic_profile=context.profile,
            domain_policy=AlwaysAdmitPolicy(policy_id=admission.DUNGEONBUDDY_POLICY_ID),
            source_projection=admission.project_current_document_sources,
            authorize=authorize,
        )
    except KnowledgeStaleParentRevisionError as exc:
        raise NativeGraphExplorerError(
            "stale_revision", "The Graph changed while opening. Try again.", 409,
        ) from exc
    if mark:
        mark("current_record_display")
    head = context.head
    names = defaultdict(list)
    classifications = defaultdict(list)
    for label in result.names:
        names[label.entity_id].append((label.assertion_id, label.value))
    for label in result.classifications:
        classifications[label.entity_id].append((label.assertion_id, label.value))
    edges = [
        {"id": row.assertion_id, "source_id": row.source_id, "target_id": row.target_id,
         "predicate": _edge_label(row.predicate)}
        for row in result.relationships
    ]
    projected = _render_graph(
        head.space_id, head.revision_id, None, True, context.profile, result.entity_ids,
        names, classifications, edges, result.admitted_assertion_count,
        {edge["id"] for edge in edges},
    )
    envelope = _compact_graph_envelope({
        "schema": "dmb_native_graph_explorer_v1",
        "managed_world_id": bound["managed_world_id"],
        "native_world_id": bound["native_world_id"],
        "binding_version": bound["binding_version"],
        "graph": projected,
    })
    envelope["schema"] = "dmb_native_graph_current_display_v1"
    if (
        result.head != head
        or admission._active_head(context.database, bound, principal) != head
        or _assert_binding(bound, principal, authorize_after_read=True, include_graph_support=True)
        != conditional.admitted_support
    ):
        raise NativeGraphExplorerError("stale_revision", "The Graph changed while opening. Try again.", 409)
    conditional.display_base = display.current_base(principal, bound, head, conditional.admitted_support)
    conditional.finish_display(conditional.admitted_support)
    proof = result.provenance
    conditional.capture(None, native.GraphProvenanceProof(proof.artifact_ids, proof.revision_ids, proof.fingerprint))
    if mark:
        mark("projection")
    return envelope

def create_context(
    request: NativeGraphExplorerWorldRequest, principal: NativeGraphPrincipal,
) -> dict[str, Any]:
    """Return the verified head and profile needed for standalone Add."""
    from . import native_graph_record_admission as admission

    _require_gm(principal)
    if principal.auth_method == "hosted_guest":
        raise NativeGraphExplorerError(
            "create_context_forbidden", "Add requires World owner access.", 403,
        )
    bound, _ = _authorized_binding(request.managed_world_id, principal)
    try:
        repo = native.read_repository()
        head = (
            admission._active_head(repo.record_database, bound, principal)
            if native.allows_direct_record_metadata(repo) else None
        )
        if head is None or head.graph_schema not in (
            NATIVE_VNEXT_GRAPH_SCHEMA, NATIVE_AUDIENCE_GRAPH_SCHEMA,
        ):
            raise NativeGraphExplorerError(
                "create_context_unavailable", "Add is available when the Graph finishes opening.", 409,
            )
        domain, profile = native.resolve_dungeonbuddy_descriptors(
            domain_ref=head.domain_contract_ref, profile_ref=head.semantic_profile_ref,
        )
        if domain.admission_policy_id != admission.DUNGEONBUDDY_POLICY_ID:
            raise NativeGraphExplorerError("create_context_unavailable", "This World cannot open Add.", 409)
        return {
            "schema": "dmb_native_graph_create_context_v1",
            "managed_world_id": bound["managed_world_id"],
            "native_world_id": bound["native_world_id"],
            "binding_version": bound["binding_version"],
            "revision_id": head.revision_id,
            "capabilities": _profile_capabilities(profile),
        }
    finally:
        _assert_binding(bound, principal, authorize_after_read=True)


def graph(
    request: NativeGraphExplorerGraphRequest, principal: NativeGraphPrincipal,
    *, conditional=None, mark: Callable[[str], None] | None = None,
    measure: Callable[[str, float], None] | None = None,
) -> dict[str, Any]:
    _require_gm(principal)
    include_graph_support = bool(
        conditional is not None and conditional.display_requested and principal.auth_method != "hosted_guest"
    )
    bound, support = _authorized_binding(
        request.managed_world_id, principal, include_graph_support=include_graph_support,
    )
    if include_graph_support:
        conditional.admitted_support = support
    if mark:
        mark("route_admission")
    if (
        request.compact
        and conditional is not None
        and (conditional.revalidation is not None or conditional.can_restore_projection)
        and principal.auth_method != "hosted_guest"
        and (phase := _revalidate_compact_graph(bound, principal, conditional))
    ):
        if mark:
            mark(phase)
        return None
    if request.retained_only:
        # The ordinary read may still be forming this projection. A recovery
        # probe may only revalidate existing bytes, never start a second read.
        return None
    if request.compact and conditional is not None and conditional.current_display:
        advanced = _advance_retained_record_display(bound, principal, conditional)
        if advanced is not None:
            if mark:
                mark("verified_evidence_display_advance")
            return advanced
        current = _current_record_display(bound, principal, conditional, mark)
        if current is not None:
            return current
    return _graph_envelope(
        bound, principal, reuse_graph_proof=True, compact=request.compact,
        authorize_after_binding=True, conditional=conditional, mark=mark, measure=measure,
    )


def _compact_graph_envelope(envelope: dict[str, Any]) -> dict[str, Any]:
    snapshot = envelope["graph"]
    indexes = {node["id"]: index for index, node in enumerate(snapshot["nodes"])}
    nodes = []
    for node in snapshot["nodes"]:
        names = node["presentation"]["recorded_names"]
        nodes.append([
            node["id"], node["name"], node["kind"],
            None if names == [node["name"]] else names,
            node["presentation"]["classification_terms"],
        ])
    edges = [
        [edge["id"], indexes[edge["source_id"]], indexes[edge["target_id"]], edge["predicate"]]
        for edge in snapshot["edges"]
    ]
    return {
        **envelope, "schema": "dmb_native_graph_explorer_compact_v1",
        "graph": {**snapshot, "nodes": nodes, "edges": edges},
    }


def _normalize_request(
    request: NativeGraphExplorerPrepareRequest,
) -> dict[str, Any]:
    payload = request.model_dump(mode="json")
    payload["operation_id"] = _parse_operation_id(payload["operation_id"])
    if payload["kind"] != "connect":
        name = payload["name"].strip()
        try:
            encoded = name.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            raise NativeGraphExplorerError(
                "invalid_name", "Object name must be valid UTF-8.", 422
            ) from None
        if (
            not name
            or len(encoded) > MAX_NAME_BYTES
            or any(unicodedata.category(character) == "Cc" for character in name)
        ):
            raise NativeGraphExplorerError(
                "invalid_name",
                f"Object names must contain 1–{MAX_NAME_BYTES} UTF-8 bytes and no control characters.",
                422,
            )
        payload["name"] = name
    if payload["kind"] != "create_object":
        predicate = payload["predicate"].strip()
        if len(
            predicate.encode("utf-8")
        ) > MAX_LABEL_BYTES or not _CUSTOM_LABEL.fullmatch(predicate):
            raise NativeGraphExplorerError(
                "invalid_predicate",
                "Relationship labels may use lowercase letters, numbers, dots, underscores, and hyphens.",
                422,
            )
        payload["predicate"] = predicate
    return payload


def _validate_write_capability(
    payload: dict[str, Any], graph_value: dict[str, Any]
) -> None:
    capabilities = graph_value["graph"]["capabilities"]
    if payload["kind"] == "create_object" and payload["object_kind"] == "player_character":
        if not capabilities.get("create_pc"):
            raise NativeGraphExplorerError("unsupported_pc", "This World cannot create player characters.", 409)
        return
    if payload["kind"] != "connect":
        if (
            not capabilities["create"]
            or payload["object_kind"] not in capabilities["object_kinds"]
        ):
            raise NativeGraphExplorerError(
                "write_capability_unavailable",
                "The selected World descriptor does not support creating that typed object.",
                409,
            )
    if payload["kind"] == "create_object":
        return
    if not capabilities["connect"]:
        raise NativeGraphExplorerError(
            "write_capability_unavailable",
            "The selected World descriptor does not support graph relationships.",
            409,
        )
    elif (
        not capabilities["allows_custom_predicates"]
        and payload["predicate"] not in capabilities["allowed_predicates"]
    ):
        raise NativeGraphExplorerError(
            "unsupported_predicate",
            "Choose a relationship label registered by the selected World descriptor.",
            409,
        )
    endpoint_ids = (
        (payload["existing_id"],) if payload["kind"] == "create_and_connect"
        else (payload["source_id"], payload["target_id"])
    )
    if not set(endpoint_ids).issubset(node["id"] for node in graph_value["graph"]["nodes"]):
        raise NativeGraphExplorerError(
            "unknown_endpoint",
            "Choose both relationship endpoints from the selected World graph.",
            409,
        )


def _summary(payload: dict[str, Any]) -> str:
    if payload["kind"] == "create_object":
        return f"Create {payload['object_kind']} “{payload['name']}” in the selected World."
    if payload["kind"] == "create_and_connect":
        return (
            f"Create {payload['object_kind']} “{payload['name']}” and connect it as the "
            f"{payload['new_object_end']} of “{payload['predicate']}” with "
            f"native object {payload['existing_id']} in the selected World."
        )
    return (
        f"Connect native object {payload['source_id']} to {payload['target_id']} "
        f"with “{payload['predicate']}” in the selected World."
    )


def _existing_edge(
    payload: dict[str, Any], graph_value: dict[str, Any], *, assertion_id: str | None = None
) -> bool:
    return any(
        (assertion_id is None or edge["id"] == assertion_id)
        and edge["source_id"] == payload["source_id"]
        and edge["target_id"] == payload["target_id"]
        and edge["predicate"] == payload["predicate"]
        for edge in graph_value["graph"]["edges"]
    )


def _scoped_native_operation_id(
    operation_id: str, principal_subject: str, bound: dict[str, Any]
) -> str:
    scope = canonical_json(
        {
            "principal_subject": principal_subject,
            "managed_world_id": bound["managed_world_id"],
            "native_world_id": bound["native_world_id"],
            "binding_version": bound["binding_version"],
            "operation_id": operation_id,
        }
    )
    return hashlib.sha256(scope.encode("utf-8")).hexdigest()


def _source_admission_id(
    operation_id: str, principal_subject: str, bound: dict[str, Any]
) -> str:
    return f"dmb-native-graph-explorer-source:v1:{_scoped_native_operation_id(operation_id, principal_subject, bound)}"


def _publication_id(
    operation_id: str, principal_subject: str, bound: dict[str, Any]
) -> str:
    return f"dmb-native-graph-explorer:v1:{_scoped_native_operation_id(operation_id, principal_subject, bound)}"


def _source_body(payload: dict[str, Any]) -> str:
    if payload["kind"] == "create_and_connect":
        return (
            f"Authored World graph object: {payload['name']} "
            f"(classification: {payload['object_kind']}), as the {payload['new_object_end']} "
            f"of a relationship with predicate {payload['predicate']} and the selected object.\n"
        )
    if payload["kind"] == "create_object":
        return (
            f"Authored World graph object: {payload['name']} "
            f"(classification: {payload['object_kind']}).\n"
        )
    return (
        f"Authored World graph relationship with predicate {payload['predicate']} "
        "between the selected source object and selected target object.\n"
    )


def _source_request(
    payload: dict[str, Any], source_id: str, *, created_at: datetime
) -> NativeTextSourceAdmissionV1:
    operation_id = payload["operation_id"]
    body = _source_body(payload)
    encoded = body.encode("utf-8")
    body_digest = hashlib.sha256(encoded).hexdigest()
    origin = NativeTextSourceOriginV1(
        namespace=SOURCE_NAMESPACE,
        object_id=operation_id,
        revision_id=payload["expected_revision_id"],
    )
    return NativeTextSourceAdmissionV1(
        space_id=payload["native_world_id"],
        admission_id=source_id,
        expected_parent_revision_id=payload["expected_revision_id"],
        created_at=created_at,
        body_text=body,
        expected_body_sha256=body_digest,
        source_classification=SOURCE_CLASSIFICATION,
        authority="primary",
        visibility=LabelsAnyVisibility(labels=[GM_LABEL]),
        origin=origin,
        spans=(
            NativeTextEvidenceSpanRequestV1(
                client_ref=operation_id,
                evidence_role="support",
                start_byte=0,
                end_byte=len(encoded),
                expected_slice_sha256=body_digest,
            ),
        ),
    )


def _receipt_payload(receipt: Any, body_digest: str) -> dict[str, Any]:
    return {
        "space_id": receipt.space_id,
        "admission_id": receipt.admission_id,
        "expected_parent_revision_id": receipt.publication_receipt.expected_parent_revision_id,
        "published_revision_id": receipt.published_revision_id,
        "source_artifact_id": receipt.source_artifact_id,
        "source_revision_id": receipt.source_revision_id,
        "evidence_ref_id": receipt.bindings[0].evidence_ref_id
        if len(receipt.bindings) == 1
        else None,
        "body_sha256": body_digest,
    }


def _source_matches(
    repo: Any,
    bound: dict[str, Any],
    payload: dict[str, Any],
    principal_subject: str,
    access: Any,
    receipt: Any,
) -> dict[str, Any]:
    body = _source_body(payload)
    encoded = body.encode("utf-8")
    body_digest = hashlib.sha256(encoded).hexdigest()
    expected_origin = NativeTextSourceOriginV1(
        namespace=SOURCE_NAMESPACE,
        object_id=payload["operation_id"],
        revision_id=payload["expected_revision_id"],
    )
    if (
        receipt is None
        or receipt.space_id != bound["native_world_id"]
        or receipt.admission_id
        != _source_admission_id(payload["operation_id"], principal_subject, bound)
        or receipt.status != "published"
        or receipt.origin != expected_origin
        or receipt.publication_receipt.expected_parent_revision_id
        != payload["expected_revision_id"]
        or repo.get_publication_receipt(bound["native_world_id"], receipt.admission_id)
        != receipt.publication_receipt
        or len(receipt.bindings) != 1
        or receipt.bindings[0].client_ref != payload["operation_id"]
    ):
        raise NativeGraphExplorerError(
            "native_source_receipt_invalid",
            "The exact authored source receipt for this review could not be verified.",
            503,
        )
    opened = open_admitted_native_text(access, receipt.bindings[0].evidence_ref_id)
    if (
        opened.status != "available"
        or opened.body_sha256 != body_digest
        or opened.body_text != body
        or opened.source_artifact_id != receipt.source_artifact_id
        or opened.source_revision_id != receipt.source_revision_id
        or opened.span_start_byte != 0
        or opened.span_end_byte != len(encoded)
        or opened.span_sha256 != body_digest
    ):
        raise NativeGraphExplorerError(
            "native_source_readback_invalid",
            "The authored source for this review could not be read back exactly.",
            503,
        )
    return _receipt_payload(receipt, body_digest)


def _intent(
    payload: dict[str, Any], evidence_ref_id: str, native_world_id: str, profile: Any,
    *, audience_schema: bool, principal_subject: str,
):
    operation: CreateNamedObject | ConnectObjects | CreateAndConnect
    if payload["kind"] == "create_object":
        operation = CreateNamedObject(payload["object_kind"], payload["name"])
    elif payload["kind"] == "create_and_connect":
        operation = CreateAndConnect(
            CreateNamedObject(payload["object_kind"], payload["name"]),
            payload["existing_id"],
            _native_predicate(payload["predicate"], profile),
            payload["new_object_end"],
        )
    else:
        operation = ConnectObjects(
            payload["source_id"],
            _native_predicate(payload["predicate"], profile),
            payload["target_id"],
        )
    return compile_graph_write(
        operation,
        GraphWriteBinding(
            principal_subject, native_world_id, payload["expected_revision_id"],
            evidence_ref_id, audience_schema,
        ),
        producer=PRODUCER,
    )


def _decode_prepared(record: dict[str, Any], bound: dict[str, Any]) -> Any:
    try:
        prepared = transport.decode_prepared(record["prepared"])
        payload = record["request"]
        expected_id = _publication_id(
            record["operation_id"], record["principal_subject"], bound
        )
        if (
            prepared.space_id != bound["native_world_id"]
            or prepared.producer != PRODUCER
            or prepared.prepared_change_id != expected_id
            or prepared.dungeonmind_publication_id != expected_id
            or prepared.expected_parent_revision_id != record["parent_revision_id"]
            or record["native_world_id"] != bound["native_world_id"]
            or record["binding_version"] != bound["binding_version"]
            or payload["managed_world_id"] != bound["managed_world_id"]
        ):
            raise ValueError("stored preparation identity changed")
        receipt = record["source_receipt"]
        if not isinstance(receipt, dict) or not receipt.get("evidence_ref_id"):
            raise ValueError("stored source receipt is incomplete")
        read_repo = native.read_repository()
        domain, profile = native.descriptors(
            read_repo, bound["native_world_id"], prepared.expected_parent_revision_id
        )
        expected_intent = _intent(
            payload, receipt["evidence_ref_id"], bound["native_world_id"], profile,
            audience_schema=record["prepared"]["schema"] == transport.AUDIENCE_CODEC,
            principal_subject=record["principal_subject"],
        )
        if prepared.prepared_operations != expected_intent.operations:
            raise ValueError("prepared operations differ from exact submitted intent")
        return prepared
    except NativeGraphExplorerError:
        raise
    except Exception:
        raise NativeGraphExplorerError(
            "prepared_operation_integrity_failure",
            "The saved native review failed verification. No new publication was attempted.",
            503,
        ) from None


def _publication_state(
    repo: Any, bound: dict[str, Any], prepared: Any
) -> tuple[str, Any | None]:
    try:
        publication_id = prepared.dungeonmind_publication_id
        aggregate = repo.get_prospective_publication(
            bound["native_world_id"], publication_id
        )
        receipt = repo.get_publication_receipt(bound["native_world_id"], publication_id)
    except Exception:
        return "uncertain", None
    if aggregate is None and receipt is None:
        return "absent", None
    result = None if aggregate is None else aggregate.prospective_result
    if (
        aggregate is None
        or receipt is None
        or aggregate.publication_receipt != receipt
        or receipt.space_id != bound["native_world_id"]
        or receipt.publication_id != publication_id
        or result.publication_id != publication_id
        or receipt.expected_parent_revision_id != prepared.expected_parent_revision_id
        or receipt.published_revision_id != result.published_revision_id
    ):
        return "uncertain", None
    return "committed", aggregate


def _prepared_parent_context(access: Any, native_world_id: str) -> dict[str, Any]:
    parsed = access.parsed
    return {
        "space_id": native_world_id,
        "revision_id": parsed.revision_id,
        "graph_sha256": parsed.graph_payload_sha256,
        "source_epoch": access.source_view.epoch,
        "domain_ref": {
            "authority_id": parsed.domain_contract_ref.domain_id,
            "revision": parsed.domain_contract_ref.domain_revision,
            "descriptor_sha256": parsed.domain_contract_ref.descriptor_sha256,
        },
        "profile_ref": {
            "authority_id": parsed.semantic_profile_ref.profile_id,
            "revision": parsed.semantic_profile_ref.profile_revision,
            "descriptor_sha256": parsed.semantic_profile_ref.descriptor_sha256,
        },
    }


def _verify_wk_result_matches(verified: Any, prepared: Any, aggregate: Any) -> None:
    receipt = aggregate.publication_receipt
    result = aggregate.prospective_result
    expected_bindings = [
        (item.client_op_id, item.result_kind, item.durable_id)
        for item in result.results
    ]
    actual_bindings = [
        (item.client_op_id, "entity", item.durable_object_id)
        for item in verified.object_results
    ] + [
        (item.client_op_id, "assertion", item.durable_assertion_id)
        for item in verified.assertion_results
    ]
    if (
        not verified.verification.exact_child_read_back
        or verified.prepared_change_id != prepared.prepared_change_id
        or verified.dungeonmind_publication_id != prepared.dungeonmind_publication_id
        or verified.expected_parent_revision_id != receipt.expected_parent_revision_id
        or verified.child_revision_id != receipt.published_revision_id
        or verified.child_revision_id != result.published_revision_id
        or verified.child_graph_payload_sha256 != receipt.graph_payload_sha256
        or len(actual_bindings) != len(expected_bindings)
        or sorted(actual_bindings) != sorted(expected_bindings)
    ):
        raise ValueError("WorldKeeper result differs from exact native publication")


def _verify_existing_publication(
    record: dict[str, Any],
    bound: dict[str, Any],
    principal: NativeGraphPrincipal,
    prepared: Any,
    aggregate: Any,
) -> Any:
    """Run WK's exact idempotent verifier only for an already durable receipt."""
    repo = native.read_repository()
    receipt = repo.get_publication_receipt(
        bound["native_world_id"], prepared.dungeonmind_publication_id
    )
    result = aggregate.prospective_result
    if (
        receipt is None
        or receipt != aggregate.publication_receipt
        or receipt.space_id != bound["native_world_id"]
        or result.space_id != bound["native_world_id"]
        or receipt.publication_id != prepared.dungeonmind_publication_id
        or result.publication_id != prepared.dungeonmind_publication_id
        or receipt.expected_parent_revision_id != prepared.expected_parent_revision_id
        or result.published_revision_id != receipt.published_revision_id
    ):
        raise ValueError("native publication receipt identity differs")
    expected_source_id = _source_admission_id(
        record["operation_id"], principal.subject, bound
    )
    if record.get("source_admission_id") != expected_source_id:
        raise ValueError("stored source admission identity differs")
    _read, access, domain, profile = native.read_context(
        repo,
        bound["native_world_id"],
        prepared.expected_parent_revision_id,
        None,
        principal.role,
        scope_mode="world",
    )
    transport.verify_prepared_parent(
        prepared, _prepared_parent_context(access, bound["native_world_id"])
    )
    source = repo.get_native_source_admission_receipt(
        bound["native_world_id"], expected_source_id
    )
    source_projection = _source_matches(
        repo, bound, record["request"], principal.subject, access, source
    )
    if source_projection != record.get("source_receipt"):
        raise ValueError("stored source receipt differs from native admission")
    if (
        repo.get_prospective_publication(
            bound["native_world_id"], prepared.dungeonmind_publication_id
        )
        != aggregate
        or repo.get_publication_receipt(
            bound["native_world_id"], prepared.dungeonmind_publication_id
        )
        != receipt
    ):
        raise ValueError("native publication changed during exact recovery")
    _assert_binding(bound, principal)

    verified = transport.verify_saved_publication(
        repo, aggregate, prepared, domain, profile,
        check=lambda: _assert_binding(bound, principal), confirmed_by=principal.subject,
    )
    _verify_wk_result_matches(verified, prepared, aggregate)
    _assert_binding(bound, principal)
    return verified


def _expected_results(record: dict[str, Any], aggregate: Any) -> dict[str, Any]:
    request = record["request"]
    rows = aggregate.prospective_result.results
    expected = {
        "create_object": (("new-object", "entity", "created_node_id"),),
        "connect": (("new-relationship", "assertion", "assertion_id"),),
        "create_and_connect": (
            ("new-object", "entity", "created_node_id"),
            ("new-relationship", "assertion", "assertion_id"),
        ),
    }
    results = {}
    for client_op_id, result_kind, key in expected[request["kind"]]:
        matches = [row for row in rows if row.client_op_id == client_op_id]
        if len(matches) != 1 or matches[0].result_kind != result_kind:
            raise NativeGraphExplorerError(
                "native_publication_integrity_failure",
                f"The native publication receipt does not contain the reviewed {result_kind} result.",
                503,
            )
        results[key] = matches[0].durable_id
    return results


def _record_commit(
    store: NativeGraphExplorerStore,
    record: dict[str, Any],
    bound: dict[str, Any],
    aggregate: Any,
) -> dict[str, Any]:
    results = _expected_results(record, aggregate)
    result = aggregate.prospective_result
    committed = {
        "publication_id": result.publication_id,
        "parent_revision_id": aggregate.publication_receipt.expected_parent_revision_id,
        "child_revision_id": result.published_revision_id,
        "graph_sha256": aggregate.publication_receipt.graph_payload_sha256,
        **results,
    }
    store.mark_committed(
        record["operation_id"],
        committed_json=canonical_json(committed),
        updated_at=_now(),
    )
    return committed


def _verify_committed_record(
    record: dict[str, Any], bound: dict[str, Any], aggregate: Any, *, converted_child=None
) -> dict[str, Any]:
    expected = _expected_results(record, aggregate)
    result = aggregate.prospective_result
    actual = {
        "publication_id": result.publication_id,
        "parent_revision_id": aggregate.publication_receipt.expected_parent_revision_id,
        "child_revision_id": result.published_revision_id,
        "graph_sha256": aggregate.publication_receipt.graph_payload_sha256,
        **expected,
    }
    if record["committed"] != actual:
        raise NativeGraphExplorerError(
            "native_publication_integrity_failure",
            "The saved operation outcome differs from its exact native receipt.",
            503,
        )
    if converted_child is not None:
        # Core has checked the allocation against its conversion proof. Compare
        # the retained child header without materializing the old snapshot.
        if (converted_child.space_id != bound["native_world_id"]
                or converted_child.revision_id != actual["child_revision_id"]
                or converted_child.parent_revision_id != actual["parent_revision_id"]
                or converted_child.graph_payload_sha256 != actual["graph_sha256"]):
            raise NativeGraphExplorerError(
                "native_publication_integrity_failure", "Converted child differs from its receipt.", 503,
            )
        return actual
    child = native.read_repository().get_revision(
        bound["native_world_id"], actual["child_revision_id"]
    )
    if (
        child is None
        or child.revision.revision_id != actual["child_revision_id"]
        or child.graph_payload_sha256 != actual["graph_sha256"]
    ):
        raise NativeGraphExplorerError(
            "native_publication_integrity_failure",
            "The committed native child revision failed exact readback verification.",
            503,
        )
    return actual


def _operation_identity(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "operation_id": record["operation_id"],
        "managed_world_id": record["managed_world_id"],
        "native_world_id": record["native_world_id"],
        "binding_version": record["binding_version"],
    }


def _status_response(
    record: dict[str, Any],
    status: str,
    *,
    review: dict[str, str] | None = None,
    graph_value: dict[str, Any] | None = None,
    message: str | None = None,
    rejection: dict[str, str] | None = None,
) -> dict[str, Any]:
    response: dict[str, Any] = {
        "schema": "dmb_native_graph_explorer_v1",
        "status": status,
        **_operation_identity(record),
    }
    if record.get("parent_revision_id"):
        response["parent_revision_id"] = record["parent_revision_id"]
    if review is not None:
        response["review"] = review
    if graph_value is not None:
        response["graph"] = graph_value
    if message is not None:
        response["message"] = message
    if rejection is not None:
        response.update(rejection)
    return response


def _rejected(record: dict[str, Any]) -> dict[str, Any]:
    return _status_response(
        record,
        "rejected",
        rejection=record.get("rejected")
        or {
            "code": "operation_rejected",
            "error": "This operation was rejected. Review the current graph before preparing a new change.",
        },
    )


def _record_review(record):
    packet = record.get("prepared")
    return isinstance(packet, dict) and packet.get("schema") == RECORD_REVIEW


@dataclass(frozen=True)
class AdmittedGraphRevisions:
    expected_revision_id: str
    committed_revision_id: str
    verified_revision_id: str
    display: DisplayEdit | None = None


@dataclass(frozen=True)
class AdmittedGraphCreation:
    """Internal conversation result. Only the verified, visible creation."""

    node_id: str
    name: str


@dataclass(frozen=True)
class AdmittedGraphConnection:
    """Conversation receipt for a visible edge at its original revision."""

    source_id: str
    assertion_id: str
    source_name: str
    predicate: str
    target_name: str


@dataclass(frozen=True)
class AdmittedGraphConnectedCreation:
    """Conversation result for both visible records with their current display names."""

    node_id: str
    assertion_id: str
    source_name: str
    predicate: str
    target_name: str


def _operation_lookup(
    record: dict[str, Any],
    bound: dict[str, Any],
    principal: NativeGraphPrincipal,
    store: NativeGraphExplorerStore,
    *, receipt_only: bool = False, resume: bool = False,
) -> dict[str, Any]:
    if record["status"] == "rejected":
        return _rejected(record)
    if record["prepared"] is None:
        response = _status_response(
            record,
            "unknown",
            message="This operation has no complete saved review. Keep the exact request and operation ID while recovery is checked.",
        )
        # Confirmation requires a durably saved preparation. Only an intact
        # pre-review journal may authorize retrying the exact prepare request.
        # Source admission may already exist; prepare reuses its scoped ID and
        # verifies its receipt rather than publishing a replacement operation.
        if (
            record["status"] in {"reserved", "unknown"}
            and record.get("parent_revision_id") is None
            and record.get("source_admission_id") is None
            and record.get("source_receipt") is None
            and record.get("committed") is None
        ):
            response["recovery_action"] = "retry_prepare"
            response["message"] = (
                "Review preparation was interrupted before a complete review was saved. Retry the exact same request with this operation ID; confirmation is still required before publishing the graph change."
            )
        return response
    if _record_review(record):
        from .native_graph_record_commit import resolve_change

        return resolve_change(
            record, bound, principal, store, confirm=False, resume=resume, receipt_only=receipt_only
        )
    prepared = _decode_prepared(record, bound)
    state, aggregate = _publication_state(native.read_repository(), bound, prepared)
    if state == "committed" and aggregate is not None:
        try:
            _verify_existing_publication(record, bound, principal, prepared, aggregate)
            if record["status"] == "committed":
                _verify_committed_record(record, bound, aggregate)
            else:
                store.mark_committed(
                    record["operation_id"],
                    committed_json=canonical_json(_commit_payload(record, aggregate)),
                    updated_at=_now(),
                )
                record = store.get_operation(record["operation_id"]) or record
        except Exception as exc:
            if receipt_only:
                raise NativeGraphExplorerError("receipt_unavailable", "Graph verification unavailable", 503) from exc
            store.mark_unknown(record["operation_id"], updated_at=_now())
            return _status_response(
                record,
                "unknown",
                message="The exact native publication could not be verified against its saved review. Its outcome remains uncertain; keep this operation ID.",
            )
        return _committed_response(record, bound, principal, aggregate)
    if (
        state == "uncertain"
        or record["status"] == "committed"
        or record.get("committed") is not None
    ):
        if receipt_only:
            raise NativeGraphExplorerError("receipt_unavailable", "Graph receipt unavailable", 503)
        return _status_response(
            record,
            "unknown",
            message="The native publication receipt could not be verified against this saved review. Its outcome remains uncertain; keep this operation ID.",
        )
    store.mark_rejected(
        record["operation_id"],
        code="stale_revision",
        error="This review predates the Graph storage migration. Refresh the graph and prepare a new review.",
        updated_at=_now(),
    )
    saved = store.get_operation(record["operation_id"])
    if saved is None:
        raise NativeGraphExplorerError("operation_journal_unavailable", "Graph review unavailable", 503)
    return _rejected(saved)


def _commit_payload(record: dict[str, Any], aggregate: Any) -> dict[str, Any]:
    result = aggregate.prospective_result
    return {
        "publication_id": result.publication_id,
        "parent_revision_id": aggregate.publication_receipt.expected_parent_revision_id,
        "child_revision_id": result.published_revision_id,
        "graph_sha256": aggregate.publication_receipt.graph_payload_sha256,
        **_expected_results(record, aggregate),
    }


def _committed_response(
    record: dict[str, Any],
    bound: dict[str, Any],
    principal: NativeGraphPrincipal,
    aggregate: Any,
) -> dict[str, Any]:
    receipt = _verify_committed_record(record, bound, aggregate)
    current = _graph_envelope(bound, principal)
    response = _status_response(record, "committed", graph_value=current)
    if record["request"]["kind"] == "connect":
        # The receipt proves the original commit. Only link its exact edge
        # when the caller can still see it in the current projection.
        assertion_id = receipt["assertion_id"]
        if assertion_id and _existing_edge(record["request"], current, assertion_id=assertion_id):
            child = receipt["child_revision_id"]
            exact = current if current["graph"]["revision_id"] == child else _graph_envelope(
                bound, principal, revision_id=child,
            )
            if exact is not current and not _existing_edge(record["request"], exact, assertion_id=assertion_id):
                return response
            labels = {node["id"]: node["name"] for node in exact["graph"]["nodes"]}
            source, target = record["request"]["source_id"], record["request"]["target_id"]
            if source in labels and target in labels:
                response["assertion_id"] = assertion_id
                response["connection_at_commit"] = [labels[source], record["request"]["predicate"], labels[target]]
        return response
    created_node_id = (record.get("committed") or {}).get("created_node_id")
    if not isinstance(created_node_id, str):
        raise NativeGraphExplorerError(
            "native_publication_integrity_failure",
            "The committed create receipt has no verified entity identity.",
            503,
        )
    exact = _graph_envelope(
        bound,
        principal,
        revision_id=(record.get("committed") or {}).get("child_revision_id"),
    )["graph"]
    exact_complete = (
        exact["completeness"]["omitted_entities"] == 0
        and exact["completeness"]["unexamined_entities"] == 0
    )
    current_ids = {node["id"] for node in current["graph"]["nodes"]}
    exact_ids = {node["id"] for node in exact["nodes"]}
    assertion_id = receipt.get("assertion_id")
    edge_visible = record["request"]["kind"] != "create_and_connect" or (
        any(edge["id"] == assertion_id for edge in exact["edges"])
        and any(edge["id"] == assertion_id for edge in current["graph"]["edges"])
    )
    if (
        exact_complete
        and edge_visible
        and created_node_id in exact_ids
        and created_node_id in current_ids
    ):
        response["created_node_id"] = created_node_id
        if assertion_id is not None:
            response["assertion_id"] = assertion_id
    else:
        response["message"] = (
            "The change is committed, but the graph readback cannot safely identify its results for canvas placement."
        )
    return response


def _reserve_operation(store, payload, request_json, bound, dispatch):
    """Reserve the exact input and worker recovery pointer under one journal lock."""
    operation_id = payload["operation_id"]
    try:
        record = store.reserve_operation(
            operation_id=operation_id,
            native_world_id=bound["native_world_id"],
            binding_version=bound["binding_version"],
            expected_revision_id=payload["expected_revision_id"],
            request_json=request_json,
            updated_at=_now(),
        )
    except OverflowError as exc:
        raise NativeGraphExplorerError(
            "operation_limit_reached",
            "This World has reached its retained native graph operation limit.",
            409,
        ) from exc
    if dispatch is not None:
        store.bind_turn(dispatch)
    return record


def prepare(
    request: NativeGraphExplorerPrepareRequest,
    principal: NativeGraphPrincipal,
    *, dispatch=None, receipt_only: bool = False,
) -> dict[str, Any]:
    _require_gm(principal)
    _require_access(principal, request.managed_world_id)
    payload = _normalize_request(request)
    bound = _resolve_binding(payload["managed_world_id"])
    if (
        payload["native_world_id"] != bound["native_world_id"]
        or payload["binding_version"] != bound["binding_version"]
    ):
        raise NativeGraphExplorerError(
            "binding_changed",
            "The selected World binding changed. Reload the graph before reviewing this operation.",
            409,
        )
    request_json = canonical_json(payload)
    request_sha = sha256_text(request_json)
    operation_id = payload["operation_id"]
    with _open_store(principal, payload["managed_world_id"]) as store:
        with store.atomic():
            record = store.get_operation(operation_id)
            if record is not None:
                if (
                    record["request_sha256"] != request_sha
                    or record["request_json"] != request_json
                ):
                    raise NativeGraphExplorerError(
                        "operation_id_conflict",
                        "This operation ID is already bound to different input in the selected World.",
                        409,
                    )
                if (
                    record["native_world_id"] != bound["native_world_id"]
                    or record["binding_version"] != bound["binding_version"]
                ):
                    return _status_response(
                        record,
                        "unknown",
                        message="The World binding changed after this operation was saved. The operation remains retained and will not be sent to another World.",
                    )
                _assert_binding(bound, principal, authorize_after_read=True)
                if record["status"] == "rejected":
                    return _rejected(record)
                if record["prepared"] is not None or record["status"] == "committed":
                    return _operation_lookup(record, bound, principal, store, receipt_only=receipt_only)

            from .native_graph_record_commit import prepare_change

            return prepare_change(
                request, bound, principal, store, dispatch,
                record=record, receipt_only=receipt_only,
            )


def confirm(
    request: NativeGraphExplorerOperationRequest,
    principal: NativeGraphPrincipal,
    *, receipt_only: bool = False, record_receipt_only: bool = False,
) -> dict[str, Any]:
    _require_gm(principal)
    bound, _ = _authorized_binding(request.managed_world_id, principal)
    operation_id = _parse_operation_id(request.operation_id)
    with _open_store(principal, request.managed_world_id) as store:
        with store.atomic():
            record = store.get_operation(operation_id)
            if record is None:
                raise NativeGraphExplorerError(
                    "operation_not_found",
                    "No prepared operation with this ID exists in the selected World.",
                    404,
                )
            if (record["native_world_id"], record["binding_version"]) != (
                bound["native_world_id"],
                bound["binding_version"],
            ):
                return _status_response(
                    record,
                    "unknown",
                    message="The selected World binding changed after review. The operation is retained and will not be sent to a different World.",
                )
            if record["status"] == "rejected":
                return _rejected(record)
            if record["prepared"] is None:
                return _status_response(
                    record,
                    "unknown",
                    message="This operation has no complete WorldKeeper review yet. Retry its exact prepare request with the same operation ID.",
                )
            if _record_review(record):
                from .native_graph_record_commit import resolve_change

                return resolve_change(
                    record, bound, principal, store, confirm=True,
                    receipt_only=receipt_only or record_receipt_only,
                )
            return _operation_lookup(record, bound, principal, store, receipt_only=receipt_only)


class ChainedCreation(NativeGraphExplorerCreateAndConnectRequest):
    """Internal binding. Public Graph input remains the closed single command."""
    next_operation_id: str
    next_target_id: str
    next_predicate: str


def connection_from_receipt(identity, principal, *, created, assertion):
    """Read only the dependent operation bound before creation. Never re-resolve a name."""
    _require_gm(principal)
    _require_access(principal, identity.managed_world_id)
    bound = _resolve_binding(identity.managed_world_id)
    with _open_store(principal, identity.managed_world_id) as store:
        with store.atomic():
            record = store.get_operation(identity.operation_id)
            if (not record or record["status"] != "committed"
                    or (record["native_world_id"], record["binding_version"]) !=
                       (bound["native_world_id"], bound["binding_version"])):
                raise NativeGraphExplorerError("binding_changed", "Original Graph save unavailable.", 409)
            request = ChainedCreation.model_validate(record["request"])
            result = record["committed"]
            if request.operation_id != identity.operation_id or request.managed_world_id != identity.managed_world_id:
                raise NativeGraphExplorerError("receipt_changed", "Original Graph receipt unavailable.", 409)
            if _record_review(record):
                # Reopen the sealed source and verify both committed results.
                # The next target stays bound to the journal, never a new lookup.
                original = _operation_lookup(record, bound, principal, store, receipt_only=True)
                pair = original.get("connected_creation")
                if pair is None or (pair.node_id, pair.assertion_id) != (created, assertion):
                    raise NativeGraphExplorerError("receipt_changed", "Original Graph receipt unavailable.", 409)
            elif result["created_node_id"] != created or result["assertion_id"] != assertion:
                raise NativeGraphExplorerError("receipt_changed", "Original Graph receipt unavailable.", 409)
            return NativeGraphExplorerConnectRequest(
                managed_world_id=identity.managed_world_id, native_world_id=bound["native_world_id"],
                binding_version=bound["binding_version"], operation_id=request.next_operation_id,
                expected_revision_id=result["child_revision_id"], kind="connect", source_id=created,
                target_id=request.next_target_id, predicate=request.next_predicate)


def retry_prepare(
    identity: NativeGraphExplorerOperationRequest,
    principal: NativeGraphPrincipal,
    *,
    kind: str,
    receipt_only: bool = False,
) -> dict[str, Any]:
    """Resume an interrupted prepare using its admitted request and parent."""
    _require_gm(principal)
    _require_access(principal, identity.managed_world_id)
    bound = _resolve_binding(identity.managed_world_id)
    with _open_store(principal, identity.managed_world_id) as store:
        with store.atomic():
            record = store.get_operation(identity.operation_id)
            model = {"connect": NativeGraphExplorerConnectRequest,
                     "create_object": NativeGraphExplorerCreateRequest,
                     "create_and_connect": NativeGraphExplorerCreateAndConnectRequest}.get(kind)
            if model is None or record is None or record["request"]["kind"] != kind:
                raise NativeGraphExplorerError("operation_not_found", "No matching Graph operation is available.", 404)
            if kind == "create_object":
                model = saved_create_model(record["request"])
            if (record["native_world_id"], record["binding_version"]) != (bound["native_world_id"], bound["binding_version"]):
                return _status_response(record, "unknown", message="The original World binding changed.")
            status = _operation_lookup(record, bound, principal, store, receipt_only=receipt_only)
            if status.get("recovery_action") != "retry_prepare":
                return status
            if kind == "create_and_connect" and "next_operation_id" in record["request"]:
                model = ChainedCreation
            request = model.model_validate(record["request"])
    return prepare(request, principal, receipt_only=True) if receipt_only else prepare(request, principal)


def operation(
    request: NativeGraphExplorerOperationRequest,
    principal: NativeGraphPrincipal,
    *, receipt_only: bool = False, resume: bool = False, expected_kind: str | None = None,
    expected_request: NativeGraphExplorerPrepareRequest | None = None,
    record_receipt_only: bool = False,
) -> dict[str, Any]:
    _require_gm(principal)
    _require_access(principal, request.managed_world_id)
    operation_id = _parse_operation_id(request.operation_id)
    bound = _resolve_binding(request.managed_world_id)
    with _open_store(principal, request.managed_world_id) as store:
        with store.atomic():
            record = store.get_operation(operation_id)
            if record is None:
                return {
                    "schema": "dmb_native_graph_explorer_v1",
                    "operation_id": operation_id,
                    "managed_world_id": request.managed_world_id,
                    "native_world_id": bound["native_world_id"],
                    "binding_version": bound["binding_version"],
                    "status": "not_found",
                }
            if expected_kind is not None and record["request"]["kind"] != expected_kind:
                raise NativeGraphExplorerError("operation_id_conflict", "The saved operation has different work.", 409)
            if expected_request is not None and record["request"] != _normalize_request(expected_request):
                raise NativeGraphExplorerError("operation_id_conflict", "The saved operation has different input.", 409)
            if (record["native_world_id"], record["binding_version"]) != (
                bound["native_world_id"],
                bound["binding_version"],
            ):
                return _status_response(
                    record,
                    "unknown",
                    message="The selected World binding changed after this operation was saved. Its record is retained and no action was sent to the new binding.",
                )
            result = _operation_lookup(
                record, bound, principal, store, resume=resume,
                receipt_only=receipt_only or (record_receipt_only and _record_review(record)),
            )
            if expected_kind == "create_and_connect" and "next_operation_id" in record["request"]:
                # Internal recovery only. Arguments stay in the journal.
                return {**result, "has_dependent_connection": True}
            return result


def _connection_support_status(repo, space, source):
    view = repo.open_native_source_view(space)
    snapshot = view.get_provenance_snapshot(
        artifact_ids=[source.source_artifact_id], revision_ids=[source.source_revision_id])
    artifact = snapshot.get_artifact(source.source_artifact_id)
    if artifact and artifact.current_revision_id == source.source_revision_id:
        return artifact.status
    return None


def _exclusive_connection_support(graph, assertion_id, source):
    # The inverse withdraws a revision, including any subsequently added spans.
    # Connect publishes a single reference. Refuse expanded or shared sources.
    references = [
        row["evidence_ref_id"] for row in graph["evidence"]
        if row["source_artifact_id"] == source.source_artifact_id
        and row["source_revision_id"] == source.source_revision_id
    ]
    evidence_id = source.bindings[0].evidence_ref_id
    if references != [evidence_id]:
        return None
    supported = [
        row for collection in ("entities", "aliases", "assertions")
        for row in graph[collection]
        if evidence_id in row.get("evidence_ref_ids", ())
        or evidence_id in row.get("metadata", {}).get("evidence_ref_ids", ())
    ]
    if len(supported) == 1 and supported[0].get("assertion_id") == assertion_id:
        return supported[0]
    return None


def withdraw_connection(identity, principal, *, source_id: str, assertion_id: str) -> int:
    """Reverse the exact Connect contribution. Its native source tuple is the
    durable inverse key and its withdrawal epoch is the idempotent receipt.
    """
    world = identity.managed_world_id
    _require_gm(principal)
    _require_access(principal, world)
    bound = _resolve_binding(world)
    space = bound["native_world_id"]
    conflict = NativeGraphExplorerError(
        "connection_changed", "Undo unavailable. Open Graph to check the current connection.", 409)
    with _open_store(principal, world) as store, store.atomic():
        record = store.get_operation(identity.operation_id)
        if (not record or record["status"] != "committed"
                or record["native_world_id"] != space or record["binding_version"] != bound["binding_version"]
                or record["request"]["kind"] != "connect"
                or record["request"]["operation_id"] != identity.operation_id
                or record["request"]["source_id"] != source_id):
            raise conflict
        if _record_review(record):
            from .native_graph_record_undo import withdraw_link

            return withdraw_link(record, identity, bound, principal, assertion_id)
        if record["committed"]["assertion_id"] != assertion_id:
            raise conflict
        repo = native.repository()
        prepared = _decode_prepared(record, bound)
        state, aggregate = _publication_state(repo, bound, prepared)
        if state != "committed":
            raise NativeGraphExplorerError("receipt_unavailable", "Graph verification unavailable.", 503)
        child = aggregate.publication_receipt.published_revision_id
        links = native.retained_lineage(repo, space, child, child)
        converted = None
        if links is not None:
            (converted,) = links
        receipt = _verify_committed_record(record, bound, aggregate, converted_child=converted)
        admission = _source_admission_id(identity.operation_id, principal.subject, bound)
        source = repo.get_native_source_admission_receipt(space, admission)
        digest = hashlib.sha256(_source_body(record["request"]).encode()).hexdigest()
        if (not source or source.admission_id != admission or record["source_admission_id"] != admission
                or _receipt_payload(source, digest) != record["source_receipt"]):
            raise conflict
        status = _connection_support_status(repo, space, source)
        head = None
        if status == "active" and converted is not None:
            from .native_graph_record_undo import converted_head

            head = converted_head(repo, bound, principal, record["request"], receipt, source)
        elif status == "active":
            _, access = native.access_context(repo, space)
            _source_matches(repo, bound, record["request"], principal.subject, access, source)
            current = _graph_envelope(bound, principal)
            if not _existing_edge(record["request"], current, assertion_id=assertion_id):
                raise conflict
            head = current["graph"]["revision_id"]

            def support(revision):
                graph = repo.get_revision(space, revision).graph_payload
                return _exclusive_connection_support(graph, assertion_id, source)

            original = support(receipt["child_revision_id"])
            if not original or (head != receipt["child_revision_id"] and original != support(head)):
                raise conflict
        elif status != "retracted":
            raise conflict
        # A lost acknowledgement can leave the exact source retracted.
        # The native owner returns the original epoch even in that case.
        _assert_binding(bound, principal)
        try:
            epoch = native.withdraw_support(
                source, expected_head=head, authorize=lambda: _assert_binding(bound, principal))
        except native.ConnectionHeadChanged:
            raise conflict from None
        if _connection_support_status(repo, space, source) != "retracted":
            raise NativeGraphExplorerError("withdrawal_unverified", "Check Undo again.", 503)
        _assert_binding(bound, principal)
        return epoch
