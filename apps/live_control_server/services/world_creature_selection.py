"""Creature selection over Core-admitted native records, never a classic projection.

Callers are the existing GM-authorized mechanics/encounter boundaries. This view
owns consumer eligibility and selection equality; Core owns evidence admission.
"""

from dataclasses import dataclass

from dungeonmind.application.vnext import EntityReadService
from dungeonmind.application.vnext.errors import KnowledgeStaleParentRevisionError
from dungeonmind.infrastructure.postgres.record_facts import RecordFactQuery, read_visible_record_facts
from dungeonmind.infrastructure.postgres.record_head import read_record_head_if_active
from graph_memory.vnext.domain_runtime import CAMPAIGN_SCOPE_AXIS
from dungeonmind.domain.errors import DungeonMindError
from psycopg import Error as DatabaseError
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateUnavailableError,
)
from application_state.world_mechanics.types import WorldMechanicsTarget
from apps.live_control_server.services import managed_world_graph_projection as managed
from apps.live_control_server.services.automatic_record_document import projection as record_projection
from apps.live_control_server.integrations.dungeonmind import (
    native_registry_source as native,
)


# Current published recap actors and authored NPC declarations. These are
# consumer eligibility terms, not a second source-admission vocabulary.
_ACTOR_KINDS = {
    "dnd5e:creature": "creature",
    "dungeonbuddy:character": "character",
    "dnd5e:npc": "npc",
}


_CREATURE_FACTS = RecordFactQuery(
    predicates=frozenset(),
    term_predicate="dnd5e:classification",
    terms=frozenset(_ACTOR_KINDS),
    details=frozenset({"dnd5e:name"}),
    subjects=frozenset(),
    scope_axis=CAMPAIGN_SCOPE_AXIS,
    scope_output="multiple_scope_details",
)


@dataclass(frozen=True)
class CreatureCatalog:
    managed_world_id: str
    native_world_id: str
    binding_version: int
    revision_id: str
    head_revision_id: str
    targets: tuple[WorldMechanicsTarget, ...]
    completeness: str

    def response(self):
        return dict(
            schema="dmb_native_world_creatures_v1",
            managed_world_id=self.managed_world_id,
            native_world_id=self.native_world_id,
            binding_version=self.binding_version,
            revision_id=self.revision_id,
            completeness=self.completeness,
            targets=[target.model_dump(mode="json") for target in self.targets],
        )


def catalog(world_id, *, revision_id=None):
    try:
        bound = native.binding(world_id)
        native_world_id = bound["native_world_id"]
        verification_cache = native.source_verification_caches.for_scope(native_world_id, revision_id)
        repo = native.read_repository(verification_cache=verification_cache)
        if native.allows_direct_record_metadata(repo):
            view = _record_catalog(repo, world_id, bound, revision_id)
            if view is not None:
                return view

        head = repo.get_head(native_world_id)
        if head is None:
            raise ApplicationStateUnavailableError("Native World has no published head")
        revision = revision_id or head.head_revision_id
        read, access, _, _ = native.read_context(
            repo, native_world_id, revision, None, "gm", scope_mode="world",
            parsed_cache=managed.managed_projection_parsed_cache, prefer_verified_source_rows=True,
        )
        listing = EntityReadService().list_entities(read)
        return _creature_catalog(
            world_id, bound, revision, head.head_revision_id,
            (access.parsed.get_assertion(key) for key in listing.admitted_assertion_ids),
            listing.completeness.status,
        )
    except (DungeonMindError, DatabaseError, ValueError) as exc:
        raise ApplicationStateUnavailableError("Native creature contents are unavailable") from exc


def _coherent_document_sources(expected_space):
    # Core admits classifications and names in separate batches. A single
    # catalog attempt must use the same current App policy for the same source.
    decisions = {}

    def source_key(item):
        artifact, revision, _ = item
        return artifact.source_artifact_id, revision.source_revision_id

    def project(space, items):
        if space != expected_space:
            raise ValueError("Creature source World changed")
        missing = {}
        for item in items:
            key = source_key(item)
            if key not in decisions:
                missing[key] = item
        if missing:
            projected = native.project_current_document_sources(space, tuple(missing.values()))
            for (key, item), artifact in zip(missing.items(), projected, strict=True):
                decisions[key] = (item, artifact)

        result = []
        for item in items:
            prior, artifact = decisions[source_key(item)]
            if prior != item:
                raise ValueError("Creature source changed during admission")
            result.append(artifact)
        return tuple(result)

    return project


def _record_catalog(repo, world_id, bound, revision_id):
    """Read current creature facts at one verified head and source epoch."""
    database = repo.record_database
    space = bound["native_world_id"]
    version = bound["binding_version"]

    def current_state():
        current, support = native.binding_with_support(world_id)
        _check_binding(current, space, version)
        head = read_record_head_if_active(
            database, space_id=space, expected_revision_id=None,
            authorize=lambda _conn, selected, revision: selected == space and revision is None,
        )
        return head, support

    for _ in range(2):
        head, support = current_state()
        if (
            head is None or support is None
            or (revision_id is not None and revision_id != head.revision_id)
        ):
            return None
        projection = record_projection(head)
        # The bounded exception scan covers multiple bindings on the one
        # declared axis. Other domains require the ordinary listing.
        if set(projection.domain_contract.scope_axes) != {CAMPAIGN_SCOPE_AXIS}:
            return None

        def authorize(_conn, query, request):
            _require_binding(world_id, space, version)
            return query == _CREATURE_FACTS and request == projection.request

        try:
            selected = read_visible_record_facts(
                database, query=_CREATURE_FACTS, request=projection.request,
                domain_contract=projection.domain_contract, semantic_profile=projection.semantic_profile,
                domain_policy=projection.domain_policy,
                source_projection=_coherent_document_sources(space), authorize=authorize,
            )
        except KnowledgeStaleParentRevisionError:
            continue
        latest, latest_support = current_state()
        if (
            selected.head.revision_id != head.revision_id
            or latest is None
            or latest.source_epoch != selected.head.source_epoch
            or latest_support != support
        ):
            continue
        return _creature_catalog(
            world_id, bound, head.revision_id, latest.revision_id, selected.assertions, "complete",
        )
    raise ApplicationStateConflictError("World contents changed; load creatures and confirm again")


def _creature_catalog(world_id, bound, revision, head_revision, assertions, completeness):
    names, actors = {}, {}
    # Core owns admission. Each choice retains its actual classification
    # scope; a union of campaigns is never a World-universal declaration.
    for assertion in assertions:
        value = assertion.value
        if assertion.predicate not in {"dnd5e:classification", "dnd5e:name"}:
            continue
        relevant = (
            assertion.predicate == "dnd5e:classification"
            and value.kind == "term_ref"
            and value.term in _ACTOR_KINDS
            or assertion.predicate == "dnd5e:name"
            and value.kind == "literal"
            and isinstance(value.value, str)
            and value.value.strip()
        )
        if not relevant:
            continue
        bindings = assertion.metadata.scope
        scopes = {
            binding.value
            for binding in bindings
            if binding.axis == CAMPAIGN_SCOPE_AXIS
        }
        if (
            any(binding.axis != CAMPAIGN_SCOPE_AXIS for binding in bindings)
            or len(scopes) > 1
        ):
            raise ApplicationStateUnavailableError(
                "Creature selection cannot represent this declared scope"
            )
        scope = next(iter(scopes), None)
        key = (assertion.subject_entity_id, scope)
        if assertion.predicate == "dnd5e:classification":
            actors.setdefault(assertion.subject_entity_id, {}).setdefault(
                scope, set()
            ).add(value.term)
        else:
            names.setdefault(key, set()).add(value.value)
    targets = tuple(
        WorldMechanicsTarget(
            managed_world_id=world_id,
            native_world_id=bound["native_world_id"],
            binding_version=bound["binding_version"],
            graph_revision_id=revision,
            node_id=entity_id,
            label=" / ".join(
                sorted(
                    names.get((entity_id, scope), set())
                    | names.get((entity_id, None), set())
                )
            )
            or entity_id,
            kind=next(
                _ACTOR_KINDS[term]
                for term in _ACTOR_KINDS
                if term in actors[entity_id][scope]
            ),
            role="",
            campaign_scope=scope,
        )
        for entity_id in sorted(actors)
        for scope in sorted(
            actors[entity_id],
            key=lambda scope: (scope is not None, scope or ""),
        )
    )
    view = CreatureCatalog(
        world_id, bound["native_world_id"], bound["binding_version"],
        revision, head_revision, targets, completeness,
    )
    require_binding(view)
    return view


def _require_binding(world_id, native_world_id, binding_version):
    _check_binding(native.binding(world_id), native_world_id, binding_version)


def _check_binding(current, native_world_id, binding_version):
    if (current["native_world_id"], current["binding_version"]) != (native_world_id, binding_version):
        raise ApplicationStateConflictError("World mapping changed; load creatures and confirm again")


def require_binding(view):
    _require_binding(view.managed_world_id, view.native_world_id, view.binding_version)


def require_target(target, view, *, head=False):
    actual = match_target(target, view, head=head)
    require_binding(view)
    return actual


def match_target(target, view, *, head=False):
    """Check identity within a catalog. Batch callers must recheck its binding before save."""
    if (
        (
            target.managed_world_id,
            target.native_world_id,
            target.binding_version,
            target.graph_revision_id,
        )
        != (
            view.managed_world_id,
            view.native_world_id,
            view.binding_version,
            view.revision_id,
        )
        or head
        and view.revision_id != view.head_revision_id
    ):
        raise ApplicationStateConflictError(
            "World contents changed; load creatures and confirm again"
        )
    actual = next(
        (
            item
            for item in view.targets
            if item.node_id == target.node_id
            and item.campaign_scope == target.campaign_scope
        ),
        None,
    )
    if (
        actual is None
        or actual.kind not in _ACTOR_KINDS.values()
        or actual.model_dump() != target.model_dump()
    ):
        raise ApplicationStateConflictError(
            "Selected creature identity is not valid in this World"
        )
    return actual
