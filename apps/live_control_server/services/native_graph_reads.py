"""Surface-neutral native Graph discovery and selected support reads.

Core owns Graph/source admission. APP owns durable selection grants. This host
composition uses those owners without a page, Plan, writer or UI dependency.
Query discovery never opens supporting text; selected reads and citation reopening
share the same pinned authority and binding checks.
"""
from collections import Counter
from collections.abc import Callable
from functools import lru_cache, partial, wraps
from contextlib import nullcontext
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from threading import Lock
from dungeonmind.application.vnext.errors import KnowledgeReadContextIntegrityError
from dungeonmind.application.vnext import (
    SearchReadService, EntityReadService, EvidenceReadService, list_admitted_native_text_sources,
    open_admitted_native_evidence_spans, open_admitted_native_text,
)
from apps.live_control_server.integrations.dungeonmind.native_registry_source import assertion_contract
from dungeonmind.contracts.vnext.native_source import (
    MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS,
    MAX_NATIVE_TEXT_PASSAGE_WAVES,
)
from dungeonmind.contracts.vnext.source import EvidenceRefV3
from dungeonmind.infrastructure.postgres.record_head import RecordHead
from dungeonmind.infrastructure.postgres.selective_query import RetainedSelectiveQuery
from application_state.agent_conversation.native_statement_input import canonical, digest
from application_state.agent_conversation.native_plan_assertions import (
    NativeEpisodeCampaignFocusV1, NativeNamedRecapBoundV1, NativePlanAssertionMatchV1, NativePlanQueryV2, NativePlanAssertionReadAuthorizedV1,
    NativePlanAssertionReadV1, NativeAssertionSpanV1, NativeAssertionPdfRegionV1, NativeGraphQueryV3, NativeGraphQueryV4, NativeObjectMatchV1, NativeAuthoredTargetV1,
)
from application_state.agent_conversation.native_plan_statements import (
    NativePlanQueryAuthorityV1, NativePlanQueryUnavailableV1, NativePlanQueryV1,
    NativePlanStatementMatchV1, NativePlanStatementReadV1, NativePlanStatementReadAuthorizedV1, validate_support_authority,
)
from . import source_statements as statements
from .native_statement_answer_context import build_support, authority as descriptor_reference
from .native_pdf_evidence import open_admitted_pdf_evidence
from .managed_world_graph_projection import resolve_managed_world_binding
from .world_graph_projection import WorldGraphProjectionServiceError


_MAX_OFFER_DIGESTS = 8192
_MAX_SELECTIVE_OFFER_WIRE_BYTES = 8 * 1024 * 1024
_MAX_RELATIONSHIP_NAME_ENDPOINTS = 32


@dataclass(frozen=True)
class QueryContext:
    query: NativePlanQueryV1
    binding: object
    pinned: tuple | RecordHead
    repository: object
    principal: object
    resolve_binding: object
    replay_neighborhood: Callable[[], dict | None] | None = None
    discovery_access: object | None = None


def _require_gm(principal):
    if principal is None or principal.role != 'gm':
        raise ValueError('Native Graph query requires authenticated GM authority')


def _payload(entity, statement_id):
    summaries = [a for a in entity.assertions
        if a.subject_entity_id == statement_id and a.predicate == 'dnd5e:summary']
    if not summaries:
        return None
    payloads = []
    for a in summaries:
        raw = getattr(a.value, 'value', None)
        if not isinstance(raw, str):
            continue
        try:
            payload = json.loads(raw, object_pairs_hook=statements._unique)
        except ValueError:
            continue
        if isinstance(payload, dict) and payload.get('schema') == 'dmb_source_statement_v1':
            statements._validate_payload(payload)
            payloads.append(payload)
    if not payloads:
        return None
    if len(payloads) != 1 or len(summaries) != 1:
        raise ValueError('Native statement has conflicting qualified summaries')
    return payloads[0]


def _navigation_labels(entities, *, scope=None, complete_only=False):
    """Human names or query-local aliases; never host identity as prompt text.

    Existing scoped Core reads own admissibility. These names are navigation,
    not asserted facts or read grants; exact identities remain in the catalog.
    """
    identities = sorted(set(entities) | {a.subject_entity_id
        for entity in entities.values() for a in entity.assertions})
    names, multiple = {}, {}
    for identity in identities:
        entity = entities.get(identity)
        values = {a.value.value.strip() for a in entity.assertions
            if a.subject_entity_id == identity and a.predicate == 'dnd5e:name'
            and getattr(a.value,'kind',None) == 'literal'
            and isinstance(a.value.value,str) and a.value.value.strip()
            and (scope is None or tuple((b.axis,b.value) for b in a.metadata.scope) == scope)
        } if entity is not None and (not complete_only or
            entity.found and entity.completeness.status == 'complete') else set()
        names[identity] = next(iter(values)) if len(values) == 1 else None
        if len(values) > 1:
            multiple[identity] = sorted(values)
    counts = Counter(name for name in names.values() if name is not None)
    return {identity: (name if name is not None and counts[name] == 1 else
            f'{name} (object {index+1})' if name is not None else
            f'Multiple recorded names (object {index+1}): {json.dumps(multiple[identity],ensure_ascii=False)}'
            if identity in multiple else f'Unnamed object {index+1}')
        for index,(identity,name) in enumerate(names.items())}


def _subject_labels(statement_id, paths, entities, campaign, *, labels=None):
    """Navigation from admitted ABOUT/name records, never statement meaning."""
    subjects = []
    if labels is None:
        labels = _navigation_labels(entities,scope=((statements.CAMPAIGN_SCOPE_AXIS,campaign),),complete_only=True)
    for identity, witnesses in paths:
        if identity == statement_id:
            continue
        entity = entities[identity]
        about = {a.assertion_id for a in entity.assertions
            if a.subject_entity_id == statement_id and a.predicate == statements.mapping.ABOUT
            and getattr(a.value, 'entity_id', None) == identity}
        if not set(witnesses) <= about:
            raise ValueError('Navigation subject differs from admitted ABOUT witness')
        subjects.append(labels[identity])
    return ', '.join(sorted(set(subjects)))


def _wire_assertion_bytes(assertion):
    return canonical(assertion_contract(assertion)).encode()


def _wire_assertion_digest(assertion):
    return sha256(_wire_assertion_bytes(assertion)).hexdigest()


@lru_cache(maxsize=1)
def _revision_offer_digests(pin):
    return {}, Lock()


def _offer_digest_for_revision(revision):
    identity = revision.identity
    cached, lock = _revision_offer_digests((identity.space_id, identity.revision_id,
        identity.graph_schema, identity.graph_payload_sha256))

    def offer_digest(assertion):
        key = assertion.assertion_id
        if revision.get_assertion(key) is not assertion:
            return _wire_assertion_digest(assertion)
        with lock:
            existing = cached.get(key)
        if existing is not None:
            return existing
        value = _wire_assertion_digest(assertion)
        with lock:
            if len(cached) < _MAX_OFFER_DIGESTS:
                cached.setdefault(key, value)
        return value

    return offer_digest


@lru_cache(maxsize=1)
def _selective_offer_digest(revision_identity):
    """Reuse the wire digest of the exact immutable record Core admitted again."""
    cached = {}
    lock = Lock()
    retained_wire_bytes = 0

    def offer_digest(assertion):
        nonlocal retained_wire_bytes
        key = assertion.assertion_id
        with lock:
            entry = cached.get(key)
            if entry is not None and entry[0] is assertion:
                return entry[1]
        wire = _wire_assertion_bytes(assertion)
        value = sha256(wire).hexdigest()
        with lock:
            entry = cached.get(key)
            previous_size = entry[2] if entry is not None else 0
            total = retained_wire_bytes - previous_size + len(wire)
            if total <= _MAX_SELECTIVE_OFFER_WIRE_BYTES and (entry is not None or len(cached) < _MAX_OFFER_DIGESTS):
                cached[key] = (assertion, value, len(wire))
                retained_wire_bytes = total
        return value

    return offer_digest


def _assertion_matches(entities, *, excluded_subjects, name_scope=None, discovery_hops=None,
                       assertion_digest=_wire_assertion_digest):
    """Only assertions returned by Core's scoped complete-entity reads; no body IO."""
    found = {}
    scoped_labels = {}
    reached = {hop.to_node_id for hop in discovery_hops or ()}
    for entity_id, entity in entities.items():
        if not entity.found or entity.completeness.status != 'complete':
            continue
        for parsed in entity.assertions:
            if parsed.subject_entity_id in excluded_subjects:
                continue  # Qualified source-statement semantics have their own contract.
            row = found.get(parsed.assertion_id)
            if row is None:
                # Names are scoped to the assertion's campaign.
                scope = name_scope if name_scope is not None else tuple(
                    (binding.axis, binding.value) for binding in parsed.metadata.scope
                )
                if scope not in scoped_labels:
                    scoped_labels[scope] = _navigation_labels(entities, scope=scope, complete_only=True)
                row = (parsed, set(), scoped_labels[scope][parsed.subject_entity_id])
                found[parsed.assertion_id] = row
            row[1].add(entity_id)
            if (discovery_hops is not None and len(discovery_hops) < 32
                    and parsed.subject_entity_id not in entities and parsed.subject_entity_id not in reached
                    and getattr(parsed.value, 'entity_id', None) == entity_id):
                from application_state.agent_conversation.neighborhood_replay import NeighborhoodReplayHop

                discovery_hops.append(NeighborhoodReplayHop(
                    relationship_id=parsed.assertion_id, from_node_id=entity_id,
                    to_node_id=parsed.subject_entity_id, predicate=parsed.predicate, predicate_direction='incoming',
                ))
                reached.add(parsed.subject_entity_id)
    return tuple(NativePlanAssertionMatchV1(assertion_id=a.assertion_id,
        subject_entity_id=a.subject_entity_id, discovered_entity_ids=tuple(sorted(witnesses)),
        assertion_sha256=assertion_digest(a), label=f'{label} · {a.predicate}')
        for a, witnesses, label in sorted(found.values(), key=lambda row: row[0].assertion_id))


def _relationship_name_matches(entities, matches, *, read_names, assertion_digest):
    """Offer supported endpoint names with the object that discovered the edge."""
    edges = {a.assertion_id: a for entity in entities.values() for a in entity.assertions
             if getattr(a.value, 'kind', None) == 'entity_ref'}
    endpoints = {}
    for match in matches:
        edge = edges.get(match.assertion_id)
        if edge is None:
            continue
        scope = tuple((binding.axis, binding.value) for binding in edge.metadata.scope)
        for identity in (edge.subject_entity_id, edge.value.entity_id):
            if identity not in endpoints and len(endpoints) >= _MAX_RELATIONSHIP_NAME_ENDPOINTS:
                continue
            endpoints.setdefault(identity, {}).setdefault(scope, set()).update(match.discovered_entity_ids)
    if not endpoints:
        return matches

    by_id = {match.assertion_id: match for match in matches}
    for identity, entity in read_names(endpoints).items():
        if not entity.found or entity.completeness.status != 'complete':
            continue
        scopes = endpoints[identity]
        for name in entity.assertions:
            if (name.subject_entity_id != identity or name.predicate != 'dnd5e:name'
                    or getattr(name.value, 'kind', None) != 'literal'
                    or not isinstance(name.value.value, str) or not name.value.value.strip()):
                continue
            name_scope = tuple((binding.axis, binding.value) for binding in name.metadata.scope)
            witnesses = (scopes.get(name_scope, set()) if name_scope
                         else set().union(*scopes.values()))
            if not witnesses:
                continue
            previous = by_id.get(name.assertion_id)
            if previous is not None:
                by_id[name.assertion_id] = previous.model_copy(update={
                    'discovered_entity_ids': tuple(sorted(witnesses.union(previous.discovered_entity_ids))),
                })
            else:
                by_id[name.assertion_id] = NativePlanAssertionMatchV1(
                    assertion_id=name.assertion_id, subject_entity_id=identity,
                    discovered_entity_ids=tuple(sorted(witnesses)), assertion_sha256=assertion_digest(name),
                    label='Relationship endpoint name · dnd5e:name',
                )
    return tuple(by_id[key] for key in sorted(by_id))


def _entity_catalog(identities, pinned, *, space, revision_id, scope_mode, campaign_id, read_entity,
                    prefetch_entities, assertion_digest, discovery_hops=None):
    """Compose one catalog from actual scoped Core entities, without body IO."""
    gaps = []
    routes, entities = {}, {}
    prefetch_entities(revision_id, identities, pinned)
    for entity_id in identities:
        obj = read_entity(revision_id, entity_id, pinned)
        entities[entity_id] = obj
        if obj.completeness.status != 'complete':
            gaps.append('native_entity_partial')
        direct = [a.assertion_id for a in obj.assertions
            if a.subject_entity_id == entity_id and a.predicate == 'dnd5e:summary']
        if direct:
            routes.setdefault(entity_id, []).append((entity_id, direct))
        for a in obj.assertions:
            if (a.predicate == statements.mapping.ABOUT
                    and getattr(a.value, 'entity_id', None) == entity_id
                and a.subject_entity_id != entity_id):
                routes.setdefault(a.subject_entity_id, []).append((entity_id, [a.assertion_id]))
    matches = []
    scoped_labels = {}
    qualified_subjects = set()
    prefetch_entities(revision_id, (node for node in routes if node not in entities), pinned)
    for statement_id, paths in routes.items():
        obj = entities.get(statement_id)
        followed_link = obj is None
        if followed_link:
            obj = read_entity(revision_id, statement_id, pinned)
        if not obj.found or obj.completeness.status != 'complete':
            gaps.append('native_statement_entity_unavailable')
            continue
        try:
            payload = _payload(obj, statement_id)
        except (ValueError, TypeError, KeyError, AttributeError):
            qualified_subjects.add(statement_id)
            gaps.append('native_statement_payload_invalid')
            continue
        if payload is None:
            continue
        qualified_subjects.add(statement_id)
        clause = payload['clause']
        if (clause['world'] != space or scope_mode == 'campaign' and clause['campaign'] != campaign_id):
            raise ValueError('Admitted qualified statement changed query scope')
        # Only Core-returned links seed this complete entity, never a global scan.
        own_ids = {a.assertion_id for a in obj.assertions if a.subject_entity_id == statement_id}
        witness_ids = {a for _, ids in paths for a in ids}
        if not witness_ids <= own_ids:
            raise ValueError('Statement discovery links differ from admitted complete entity')
        if followed_link and discovery_hops is not None and len(discovery_hops) < 32:
            from application_state.agent_conversation.neighborhood_replay import NeighborhoodReplayHop

            source_id, assertions = paths[0]
            discovery_hops.append(NeighborhoodReplayHop(
                relationship_id=assertions[0], from_node_id=source_id, to_node_id=statement_id,
                predicate=statements.mapping.ABOUT, predicate_direction='incoming',
            ))
        logical = clause['logical_source']
        campaign = clause['campaign']
        if campaign not in scoped_labels:
            scoped_labels[campaign] = _navigation_labels(entities,
                scope=((statements.CAMPAIGN_SCOPE_AXIS,campaign),),complete_only=True)
        subjects = _subject_labels(statement_id, paths, entities,campaign,labels=scoped_labels[campaign])
        matches.append(NativePlanStatementMatchV1(statement_id=statement_id,
            discovered_entity_ids=tuple(sorted({node for node, _ in paths})),
            discovery_assertion_ids=tuple(sorted(witness_ids)), campaign_id=clause['campaign'],
            logical_source=logical, episode=payload['episode'],
            label=(f"About {subjects} · " if subjects else "")
                + f"{logical['object_id']} — {payload['episode']} ({clause['campaign']})"))
    assertion_matches = _assertion_matches(entities, excluded_subjects=qualified_subjects,
            name_scope=((statements.CAMPAIGN_SCOPE_AXIS,campaign_id),) if scope_mode=='campaign' else None,
            discovery_hops=discovery_hops, assertion_digest=assertion_digest)
    def read_names(endpoints):
        prefetch_entities(revision_id, endpoints, pinned)
        return {node: read_entity(revision_id, node, pinned) for node in endpoints}

    assertion_matches = _relationship_name_matches(entities, assertion_matches,
        read_names=read_names, assertion_digest=assertion_digest)
    return tuple(matches), assertion_matches, tuple(sorted(set(gaps))), entities


def pending_build_query(managed_world_id, question, source_context):
    """Pin the current active Graph identity without materializing query matches."""
    from application_state.agent_conversation.native_context import NativeBuildQueryPendingV1

    try:
        binding = resolve_managed_world_binding(managed_world_id)
    except WorldGraphProjectionServiceError as exc:
        if exc.code in {"native_graph_binding_missing", "native_graph_binding_inactive",
                        "native_graph_provisioning_pending"}:
            return None
        raise
    source = source_context.authority
    if (binding.managed_world_id, binding.native_world_id, binding.binding_version) != (
        source.managed_world_id, source.native_world_id, source.binding_version,
    ):
        raise ValueError("Active Graph and exact source authority differ")
    return NativeBuildQueryPendingV1(
        authority=NativePlanQueryAuthorityV1(
            managed_world_id=managed_world_id, native_world_id=source.native_world_id,
            binding_version=source.binding_version, revision_id=source.revision_id,
            domain_ref=source.domain_ref, profile_ref=source.profile_ref,
            acquisition_epoch=source.acquisition_epoch, scope_mode="world", campaign_id=None,
        ),
        question=question,
    )


def pending_plan_query(managed_world_id, question, source_context):
    """Pin Plan Graph authority without running discovery or materialization."""
    from application_state.agent_conversation.native_context import NativePlanGraphQueryPendingV1

    if source_context.authority.managed_world_id != managed_world_id:
        raise ValueError('Plan Graph and exact source authority differ')
    pinned = pending_build_query(managed_world_id, question, source_context)
    if pinned is None:
        return None
    return NativePlanGraphQueryPendingV1(authority=pinned.authority, question=pinned.question)


_NAMED_RECAP_ENDPOINT = re.compile(
    r"\b(?:by|at) the end of the ([\w-]+(?:[ \t]+[\w-]+){0,5}) recap\s*[?.!]?\s*$", re.I,
)


def _named_recap_words(question):
    match = _NAMED_RECAP_ENDPOINT.search(question)
    return tuple(re.findall(r"\w+", match[1].casefold())) if match else ()


def _named_recap_matches(words, name):
    tokens = tuple(re.findall(r"\w+", name.casefold()))
    # Permit a descriptive word inside an otherwise ordered name, such as
    # "warehouse wall collapse" for the requested "warehouse collapse".
    return any(
        tokens[start:start + len(words)] == words
        or (len(words) > 1 and any(
            window[:gap] + window[gap + 1:] == words for gap in range(1, len(words))
        ))
        for start in range(len(tokens))
        if len(window := tokens[start:start + len(words) + 1]) >= len(words)
    )


def _resolve_named_recap_bound(question, read, *, selective):
    words = _named_recap_words(question)
    if not words:
        return None
    limit = 512
    phrase = " ".join(words)
    search = (selective.search_entities(phrase, limit=limit) if selective is not None
              else SearchReadService().search_entities(read, phrase, limit=limit))
    if search.completeness.status != "complete" or len(search.hits) >= limit:
        return None
    candidates = {}
    for hit in search.hits:
        for assertion in hit.admitted_match_assertions:
            name = getattr(assertion.value, "value", None)
            if (assertion.predicate == "dnd5e:name"
                    and assertion.metadata.claim_mode == "dungeonbuddy.claim:observed_event"
                    and getattr(assertion.metadata.temporal_scope, "schema_term", None)
                    == "dungeonbuddy.time:fictional_anchor_v1"
                    and isinstance(name, str)
                    and _named_recap_matches(words, name)):
                candidates.setdefault(hit.entity.entity_id, set()).add(assertion.assertion_id)
    if len(candidates) != 1:
        return None
    (event_id, assertions), = candidates.items()
    ids = tuple(sorted(assertions))
    results = (selective.get_assertions_evidence(ids) if selective is not None
               else EvidenceReadService().get_assertions_evidence(read, ids))
    pairs = set()
    for result in results:
        if not result.available or result.completeness.status != "complete":
            return None
        support = {(ref.source_artifact_id, ref.source_revision_id)
                   for ref in result.evidence if ref.evidence_role == "support"}
        if not support:
            return None
        pairs.update(support)
    if len(results) != len(ids) or len(pairs) != 1:
        return None
    (artifact_id, revision_id), = pairs
    return NativeNamedRecapBoundV1(event_id=event_id, source_artifact_id=artifact_id,
                                  source_revision_id=revision_id)


_PRECEDES_PREDICATE = "dungeonbuddy.custom:precedes"
_EPISODE_ARRIVAL = re.compile(
    r"\bbefore\b\s*(.+?),\s*and\b.+?\bwhen\b\s*(?:they|the party|the group)"
    r"\s+(?:reached|arrived at|got to)\s+([^?!.]+)[?!.]?\s*$", re.I,
)


def _episode_request(question):
    match = _EPISODE_ARRIVAL.search(question)
    if not match or re.search(r"\bcampaign\b|\bc\d+s\d+\b", question, re.I):
        return None
    target = match[2].strip().split()
    if len(target) < 2 or not all(word[0].isupper() for word in target):
        return None
    from application_state.agent_conversation.corpus_source_search import terms

    return set(terms(question[:match.start()] + " " + match[1])), tuple(word.casefold() for word in target)


def _resolve_episode_campaign_focus(shape, objects, assertions, read, *, selective):
    from application_state.agent_conversation.corpus_source_search import terms

    initial, target = shape
    eligible = {row.subject_entity_id for row in assertions if row.label.endswith(" · " + _PRECEDES_PREDICATE)}
    picks = [obj.entity_id for obj in objects if obj.entity_id in eligible
        and len(initial.intersection(terms(obj.label))) >= 2]
    if len(picks) != 1:
        return None
    entity_service = EntityReadService()
    evidence_service = EvidenceReadService()

    def claims(entity):
        return selective.get_entity_claims((entity,))[0] if selective is not None else entity_service.get_entity_claims(read, (entity,))[0]

    def observed(assertion):
        return (assertion.metadata.claim_mode == "dungeonbuddy.claim:observed_event"
                and getattr(assertion.metadata.temporal_scope, "schema_term", None)
                == "dungeonbuddy.time:fictional_anchor_v1")

    def observed_names(assertions, entity):
        return [a for a in assertions if a.subject_entity_id == entity and a.predicate == "dnd5e:name"
                and observed(a) and isinstance(getattr(a.value, "value", None), str)]

    start, = picks
    parent = claims(start)
    if not parent.found or parent.completeness.status != "complete":
        return None
    names = observed_names(parent.assertions, start)
    links = [a for a in parent.assertions if a.subject_entity_id == start and a.predicate == _PRECEDES_PREDICATE
             and observed(a) and getattr(a.value, "entity_id", None) not in (None, start)]
    if len(names) != 1 or len(links) != 1:
        return None
    link, = links
    child = claims(link.value.entity_id)
    if not child.found or child.completeness.status != "complete":
        return None
    ends = [a for a in observed_names(child.assertions, link.value.entity_id)
        if _named_recap_matches(target, a.value.value)]
    if len(ends) != 1:
        return None
    ids = (names[0].assertion_id, link.assertion_id, ends[0].assertion_id)
    proofs = selective.get_assertions_evidence(ids) if selective is not None else evidence_service.get_assertions_evidence(read, ids)
    pairs = []
    for proof in proofs:
        if not proof.available or proof.completeness.status != "complete":
            return None
        pairs.append({(item.source_artifact_id, item.source_revision_id) for item in proof.evidence if item.evidence_role == "support"})
    if len(pairs) != len(ids) or any(len(group) != 1 for group in pairs) or len(set.union(*pairs)) != 1:
        return None
    (artifact_id, revision_id), = pairs[0]
    return NativeEpisodeCampaignFocusV1(
        predecessor_id=start, successor_id=link.value.entity_id,
        relationship_id=link.assertion_id, source_artifact_id=artifact_id,
        source_revision_id=revision_id,
    )



def _query_descriptors(access, space, revision_id):
    """Use the exact context Core admitted, including after a record publication."""
    parsed = access.parsed
    if ((access.space_id, access.revision_id, parsed.identity.space_id, parsed.identity.revision_id)
            != (space, revision_id, space, revision_id)):
        raise ValueError('Prepared native query differs from its pinned revision')
    return dict(domain_ref=descriptor_reference(parsed.domain_contract_ref, 'domain'),
                profile_ref=descriptor_reference(parsed.semantic_profile_ref, 'profile'))


def _checked_discovery(fn):
    from dungeonmind.domain.errors import DungeonMindError
    from application_state.errors import ApplicationStateError

    @wraps(fn)
    def checked(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except (ApplicationStateError, PermissionError, DungeonMindError) as exc:
            raise ValueError("Native query authority unavailable") from exc

    return checked


@_checked_discovery
def prepare_query(managed_world_id, question, principal, *, source_context=None,
                  revision_id=None, repository=None, resolve_binding=None,
                  scope_mode='world', campaign_id=None, authored_references=None,
                  measure_work=None, resolve_event_source_scope=False, authored_only=False,
                  world_attachments=False):
    _require_gm(principal)
    from apps.live_control_server.services.hosted_native_graph_access import require_guest_read_access
    require_guest_read_access(principal, managed_world_id)
    measure = measure_work or (lambda _name: nullcontext())
    if authored_references is not None:
        from application_state.agent_conversation.authored_graph_references import AuthoredGraphReferencesV1, AuthoredReferencesV2, object_selections
        if type(authored_references) not in {AuthoredGraphReferencesV1, AuthoredReferencesV2} or scope_mode != 'world' or campaign_id is not None:
            raise ValueError('Authored references require their exact World-scoped human input')
        authored_references.require_world(managed_world_id)
    if authored_only and (authored_references is None or not authored_references.references):
        raise ValueError('Exact authored preparation requires an attached reference')
    resolve = resolve_binding or resolve_managed_world_binding
    try:
        bound = resolve(managed_world_id)
    except WorldGraphProjectionServiceError as exc:
        if exc.code not in {'native_graph_binding_missing', 'native_graph_binding_inactive',
                            'native_graph_provisioning_pending'}:
            raise
        return None, NativePlanQueryUnavailableV1(managed_world_id=managed_world_id,
            reason='native_graph_binding_unavailable')
    if bound.managed_world_id != managed_world_id:
        raise ValueError('Active query binding differs from requested World')
    if authored_references is not None:
        from application_state.agent_conversation.authored_graph_references import matches_binding
        selected_objects = object_selections(authored_references, binding=bound if world_attachments else None)
        if any(not matches_binding(ref, bound) for ref in selected_objects):
            raise ValueError('Authored reference World binding changed')
    if source_context is not None:
        if repository is not None and repository is not source_context.repository:
            raise ValueError('Prepared native query requires its source repository')
        repo = source_context.repository
    else:
        repo = repository if repository is not None else statements.native.repository()
    space = bound.native_world_id
    selective = getattr(source_context, "selective_query", None)
    if source_context is not None:
        source = source_context.authority
        if ((source.managed_world_id, source.native_world_id, source.binding_version)
                != (managed_world_id, space, bound.binding_version)):
            raise ValueError('Independent native capabilities differ in World ownership')
        if revision_id is not None and revision_id != source.revision_id:
            raise ValueError('Independent native capabilities differ in pinned R')
        revision_id = source.revision_id
    elif revision_id is None:
        head = repo.get_head(space)
        if head is None:
            return None, NativePlanQueryUnavailableV1(managed_world_id=managed_world_id,
                reason='native_graph_head_unavailable')
        revision_id = head.head_revision_id

    from .record_graph_discovery import discovery

    records = (discovery(repo, bound, principal, revision_id, scope_mode, campaign_id)
               if selective is None else None)
    if records is None and getattr(source_context, "record_catalog", False):
        raise ValueError("Graph storage changed after source preparation")
    if records is not None:
        access = source_context.access if source_context is not None else records.source_access()
        h = _query_descriptors(access, space, revision_id)
        if (records.head.source_epoch != access.source_view.epoch
                or descriptor_reference(records.head.domain_contract_ref, "domain") != h["domain_ref"]
                or descriptor_reference(records.head.semantic_profile_ref, "profile") != h["profile_ref"]):
            raise ValueError("Graph discovery differs from the source revision")
        if source_context is not None and (
            source_context.principal != principal
            or any(getattr(source_context.binding, key) != getattr(source, key)
                   for key in ("managed_world_id", "native_world_id", "binding_version", "provisioning_id"))
            or source_context.resolve_identity(managed_world_id) != source_context.binding
            or source.domain_ref.model_dump(mode='json') != h['domain_ref']
            or source.profile_ref.model_dump(mode='json') != h['profile_ref']
            or source.acquisition_epoch != records.head.source_epoch
        ):
            raise ValueError("Prepared native query differs from its source authority")
        pinned = records.head
    elif source_context is not None:
        access = source_context.access
        parsed = access.parsed
        h = _query_descriptors(access, space, revision_id)
        if (source.domain_ref.model_dump(mode='json') != h['domain_ref']
                or source.profile_ref.model_dump(mode='json') != h['profile_ref']
                or source.acquisition_epoch != access.source_view.epoch):
            raise ValueError('Prepared native query differs from its source authority')
        from graph_memory.vnext.domain_runtime import (
            DungeonBuddyVNextProjectionInput, build_dungeonbuddy_read_context,
            resolve_dungeonbuddy_descriptors,
        )
        with measure("native_turn_graph_selective_projection" if selective is not None else "native_turn_graph_projection"):
            if selective is None:
                read = build_dungeonbuddy_read_context(parsed_revision=access.parsed,
                    projection_input=DungeonBuddyVNextProjectionInput(world_id=space,
                        revision_id=revision_id, role='gm', scope_mode=scope_mode, campaign_id=campaign_id),
                    source_reader=access.source_view)
                domain, profile = read.domain_contract, read.semantic_profile
            else:
                if authored_references is not None or scope_mode != 'world' or campaign_id is not None:
                    raise ValueError('Selective Plan query scope differs from its prepared input')
                read = selective
                domain, profile = resolve_dungeonbuddy_descriptors(
                    domain_ref=parsed.domain_contract_ref, profile_ref=parsed.semantic_profile_ref,
                )
        pinned = read, access, domain, profile
    else:
        with measure("native_turn_graph_projection"):
            pinned = statements._context(repo, space, revision_id, campaign_id, 'gm', scope_mode=scope_mode)
        h = _query_descriptors(pinned[1], space, revision_id)
    authority = NativePlanQueryAuthorityV1(managed_world_id=managed_world_id, native_world_id=space,
        binding_version=bound.binding_version, revision_id=revision_id,
        domain_ref=h['domain_ref'], profile_ref=h['profile_ref'],
        acquisition_epoch=records.head.source_epoch if records is not None else pinned[1].source_view.epoch,
        scope_mode=scope_mode, campaign_id=campaign_id)
    entities_by_revision = {}
    revisions = {revision_id: records} if records is not None else {}
    indexed = records if records is not None else selective

    def prefetch_entities(at_revision, entity_ids, context):
        pending = tuple(key for key in dict.fromkeys((at_revision, node) for node in entity_ids)
            if key not in entities_by_revision)
        if not pending:
            return
        reader = EntityReadService()
        with measure("native_turn_graph_complete_entity_read"):
            if records is not None:
                results = revisions[at_revision].get_entity_claims(tuple(node for _, node in pending))
            elif selective is not None:
                results = selective.get_entity_claims(tuple(node for _, node in pending))
            elif len(pending) == 1:
                results = (reader.get_complete_entity(context[0], pending[0][1]),)
            else:
                results = reader.get_complete_entities(context[0], tuple(node for _, node in pending))
        for key, entity in zip(pending, results, strict=True):
            if (entity.identity.space_id, entity.identity.revision_id, entity.identity.entity_id) != (space, *key):
                raise ValueError('Core entity read changed pinned authority')
            entities_by_revision[key] = entity

    def read_entity(at_revision, entity_id, context):
        prefetch_entities(at_revision, (entity_id,), context)
        return entities_by_revision[at_revision, entity_id]

    unavailable_nodes = set()
    if authored_references is not None:
        for ref in selected_objects:
            origin = pinned
            # A supplied source context may predate retirement of a selection.
            # Only reuse the context opened by this call at the same pin.
            if records is not None:
                if ref.graph_revision not in revisions:
                    try:
                        prior = discovery(repo, bound, principal, ref.graph_revision, "world", None)
                    except KnowledgeReadContextIntegrityError as exc:
                        if world_attachments and str(exc) == "missing retained graph revision":
                            unavailable_nodes.add(ref.node_id)
                            continue
                        raise
                    if prior is None or prior.head.source_epoch != authority.acquisition_epoch:
                        raise ValueError("Authored selection source authority changed")
                    revisions[ref.graph_revision] = prior
                origin = revisions[ref.graph_revision].head
            elif ref.graph_revision != revision_id or source_context is not None:
                try:
                    origin = statements._context(
                        repo, space, ref.graph_revision, None, 'gm', scope_mode='world')
                except KnowledgeReadContextIntegrityError:
                    # Only a missing revision may degrade to an unavailable attachment.
                    if repo.get_revision(space, ref.graph_revision) is not None:
                        raise
                    if world_attachments:
                        unavailable_nodes.add(ref.node_id)
                        continue
                    raise ValueError('Authored selection snapshot is unavailable') from None
                _query_descriptors(origin[1], space, ref.graph_revision)
                if (ref.graph_revision == revision_id
                        and origin[1].source_view.epoch != authority.acquisition_epoch):
                    raise ValueError('Authored selection source authority changed')
            selected = read_entity(ref.graph_revision, ref.node_id, origin)
            if not selected.found or selected.completeness.status != 'complete':
                if world_attachments:
                    unavailable_nodes.add(ref.node_id)
                    continue
                raise ValueError('Authored entity is unavailable in its selection snapshot')
    if authored_only:
        gaps, discovered = [], ()
        result_digest = digest({'authored_targets_only': authored_references.model_dump(mode='json', by_alias=True)})
    else:
        with measure("native_turn_graph_entity_search"):
            result = (SearchReadService().search_entities(pinned[0], question) if indexed is None
                      else indexed.search_entities(question))
        if (result.identity.space_id, result.identity.revision_id) != (space, revision_id):
            raise ValueError('Core search changed query authority')
        gaps = [] if result.completeness.status == 'complete' else ['native_search_partial']
        discovered = tuple(hit.entity.entity_id for hit in result.hits)
        result_digest = result.result_digest
    if scope_mode == 'campaign':
        from apps.live_control_server.services.native_recap_preparation import TIMELINE_PREDICATE

        campaign_scope = [(statements.CAMPAIGN_SCOPE_AXIS, campaign_id)]

        def belongs_to_campaign(assertion):
            return [(binding.axis, binding.value) for binding in assertion.metadata.scope] == campaign_scope

        timeline_events = []
        prefetch_entities(revision_id, discovered, pinned)
        for entity_id in discovered:
            entity = read_entity(revision_id, entity_id, pinned)
            if not entity.found or entity.completeness.status != 'complete':
                continue
            if not any(a.subject_entity_id == entity_id
                       and a.predicate == 'dnd5e:classification'
                       and getattr(a.value, 'term', None) == 'dungeonbuddy:campaign'
                       and belongs_to_campaign(a)
                       for a in entity.assertions):
                continue
            timeline_events.extend(
                a.subject_entity_id for a in entity.assertions
                if a.predicate == TIMELINE_PREDICATE
                and getattr(a.value, 'entity_id', None) == entity_id
                and belongs_to_campaign(a)
                and a.metadata.claim_mode == 'dungeonbuddy.claim:observed_event'
                and getattr(a.metadata.temporal_scope, 'schema_term', None)
                == 'dungeonbuddy.time:fictional_anchor_v1'
            )
        discovered = tuple(dict.fromkeys((*discovered, *timeline_events)))
    discovery_hops = []
    # Cache only the wire digest of an immutable record already admitted by
    # Core. Every query still runs scoped discovery, eligibility, and labels.
    if records is not None:
        assertion_digest = _wire_assertion_digest
    elif selective is not None:
        assertion_digest = _selective_offer_digest(access.parsed.identity)
    elif source_context is not None:
        assertion_digest = _offer_digest_for_revision(access.parsed)
    else:
        assertion_digest = _wire_assertion_digest
    matches, assertion_matches, _entities = (), (), {}
    if not authored_only:
        with measure("native_turn_graph_match_catalog"):
            matches, assertion_matches, entity_gaps, _entities = _entity_catalog(discovered, pinned,
                space=space, revision_id=revision_id, scope_mode=scope_mode, campaign_id=campaign_id,
                read_entity=read_entity, prefetch_entities=prefetch_entities,
                assertion_digest=assertion_digest, discovery_hops=discovery_hops)
        gaps.extend(entity_gaps)
    replay_entities = {
        node: value for (revision, node), value in entities_by_revision.items()
        if discovery_hops and revision == revision_id
    }
    targets = []
    if authored_references is not None:
        for ref in selected_objects:
            if ref.node_id in unavailable_nodes:
                missing = 'native_authored_entity_unavailable'
                gaps.append(missing)
                targets.append(NativeAuthoredTargetV1(node_id=ref.node_id, selection_revision_id=ref.graph_revision,
                    matches=(), assertion_matches=(), status='unavailable', gap_codes=(missing,)))
                continue
            target_matches, target_assertions, target_gaps, entities = _entity_catalog(
                (ref.node_id,), pinned, space=space, revision_id=revision_id,
                scope_mode=scope_mode, campaign_id=campaign_id, read_entity=read_entity,
                prefetch_entities=prefetch_entities, assertion_digest=assertion_digest)
            entity = entities[ref.node_id]
            if not entity.found:
                target_gaps = ('native_authored_entity_unavailable',)
                status = 'unavailable'
                target_matches, target_assertions = (), ()
            else:
                status = 'partial' if target_gaps else 'complete'
            targets.append(NativeAuthoredTargetV1(node_id=ref.node_id, selection_revision_id=ref.graph_revision,
                matches=target_matches, assertion_matches=target_assertions,
                status=status, gap_codes=target_gaps))
            gaps.extend(target_gaps)
    labels = _navigation_labels(_entities,
        scope=((statements.CAMPAIGN_SCOPE_AXIS,campaign_id),) if scope_mode=='campaign' else None)
    objects = [NativeObjectMatchV1(entity_id=identity,label=labels[identity]) for identity in discovered]
    scoped_read = None if indexed is not None else pinned[0]
    recap_bound = None
    if not authored_only and resolve_event_source_scope and _named_recap_words(question):
        with measure("native_turn_graph_named_recap_bound"):
            recap_bound = _resolve_named_recap_bound(question, scoped_read, selective=indexed)
    episode_focus = None
    if not authored_only and resolve_event_source_scope and (episode_shape := _episode_request(question)):
        with measure("native_turn_graph_episode_campaign_focus"):
            episode_focus = _resolve_episode_campaign_focus(
                episode_shape, objects, assertion_matches, scoped_read, selective=indexed,
            )
    query = NativeGraphQueryV4(authority=authority, question=question, named_recap_bound=recap_bound,
        episode_campaign_focus=episode_focus,
        assertion_matches=assertion_matches,
        search_result_sha256=result_digest, discovered_entity_ids=discovered,
        matches=tuple(matches), status='partial' if gaps else 'complete', gap_codes=tuple(sorted(set(gaps))),
        authored_targets=tuple(targets), object_matches=tuple(objects), discovery_hops=tuple(discovery_hops))
    replay_neighborhood = None
    if discovery_hops:
        from .retrieval_neighborhood_sample import sample_admitted_neighborhood

        replay_neighborhood = partial(
            sample_admitted_neighborhood,
            world_id=space, revision_id=revision_id, entities=replay_entities,
            roots={hop.from_node_id for hop in discovery_hops}, hops=discovery_hops,
        )
    for reader in revisions.values():
        reader.check_release()
    if records is not None and source_context is not None:
        if source_context.resolve_identity(managed_world_id) != source_context.binding:
            raise ValueError("Source ownership changed during discovery")
    if resolve(managed_world_id) != bound:
        raise ValueError('Active Graph binding changed during native query')
    if selective is not None:
        pinned = selective.retain_complete_facts(), access, domain, profile
    require_guest_read_access(principal, managed_world_id)
    return QueryContext(query, bound, pinned, repo, principal, resolve, replay_neighborhood,
                        access if records is not None else None), query


def read_selected(
    context, authorization, principal, *, measure_work=None, measure_detail=nullcontext,
    historical_view=False, reserve_transfer=None,
):
    """Open support only for records in an exact APP-authorized query selection."""
    measure = measure_work or nullcontext
    with measure("native_selected_graph_authority_check"):
        _require_gm(principal)
        from apps.live_control_server.services.hosted_native_graph_access import require_guest_read_access

        require_guest_read_access(principal, context.query.authority.managed_world_id)
        query = context.query
        if (not isinstance(query, NativePlanQueryV1)
                or not isinstance(authorization, (NativePlanStatementReadAuthorizedV1, NativePlanAssertionReadAuthorizedV1))
                or authorization.query_sha256 != query.sha256):
            raise ValueError('Selected read requires its exact native query authorization')
        if isinstance(authorization, NativePlanAssertionReadAuthorizedV1):
            if not isinstance(query, NativePlanQueryV2):
                raise ValueError('Selected assertions require an assertion-capable native query')
            identities = authorization.assertion_ids
            discovered = {m.assertion_id for m in query.assertion_matches}
            reader = partial(_read_assertions, principal=principal, historical_view=historical_view, reserve_transfer=reserve_transfer)
            family = "assertion"
        else:
            identities = authorization.statement_ids
            discovered = {m.statement_id for m in query.matches}
            reader = partial(_read_statements, principal=principal, reserve_transfer=reserve_transfer)
            family = "statement"
        if len(identities) != len(set(identities)) or not set(identities) <= discovered:
            raise ValueError('Selected record was not discovered by this query')
        authority = query.authority
        if context.resolve_binding(authority.managed_world_id) != context.binding:
            raise ValueError('Native query binding changed before selected read')
    with (measure_work("native_selected_graph_materialization",
                       attributes={"selected_graph_record_family": family, "count": len(identities)})
          if measure_work is not None else nullcontext()):
        result = reader(context, identities, measure_detail=measure_detail)
    with measure("native_selected_graph_authority_recheck"):
        if context.resolve_binding(authority.managed_world_id) != context.binding:
            raise ValueError('Native query binding changed during selected read')
        require_guest_read_access(principal, authority.managed_world_id)
    return result


@dataclass(frozen=True)
class AuthoredSupport:
    """Transient Core materialization; the existing APP owner admits the record."""
    query_sha256: str
    node_id: str
    statement_reads: tuple
    assertion_reads: tuple
    unavailable_statement_ids: tuple
    unavailable_assertion_ids: tuple
    status: str


def read_authored_reference(context, authorization, principal, *, historical_view=False, reserve_transfer=None):
    """Use the same pinned support readers for an explicitly human-origin grant."""
    from application_state.agent_conversation.authored_graph_references import BuildAuthoredReferenceAuthorizedV2
    _require_gm(principal)
    from apps.live_control_server.services.hosted_native_graph_access import require_guest_read_access
    require_guest_read_access(principal, context.query.authority.managed_world_id)
    query = context.query
    if (type(authorization) is not BuildAuthoredReferenceAuthorizedV2
            or not isinstance(query, NativeGraphQueryV3)
            or query.authority.scope_mode != 'world' or query.authority.campaign_id is not None
            or authorization.query_sha256 != query.sha256):
        raise ValueError('Authored read requires its exact native human-origin grant')
    target = next((target for target in query.authored_targets
        if target.node_id == authorization.node_id), None)
    if target is None:
        raise ValueError('Authored object was not requested by this native context')
    if context.resolve_binding(query.authority.managed_world_id) != context.binding:
        raise ValueError('Native query binding changed before authored read')
    releases = []
    statement_reads, unavailable_statements = _read_statements(context,
        tuple(match.statement_id for match in target.matches), matches=target.matches, principal=principal,
        reserve_transfer=reserve_transfer, deferred=releases)
    assertion_reads, unavailable_assertions = _read_assertions(context,
        tuple(match.assertion_id for match in target.assertion_matches),
        matches=target.assertion_matches, principal=principal, historical_view=historical_view, reserve_transfer=reserve_transfer)
    if context.resolve_binding(query.authority.managed_world_id) != context.binding:
        raise ValueError('Native query binding changed during authored read')
    require_guest_read_access(principal, query.authority.managed_world_id)
    # Assertions can change source authority after statement materialization.
    _release_statements(releases)
    return AuthoredSupport(query_sha256=query.sha256, node_id=target.node_id,
        statement_reads=statement_reads, assertion_reads=assertion_reads,
        unavailable_statement_ids=unavailable_statements,
        unavailable_assertion_ids=unavailable_assertions,
        status='partial' if target.status != 'complete' or unavailable_statements or unavailable_assertions else 'complete')


def _release_statements(releases):
    from dungeonmind.domain.errors import DungeonMindError
    from application_state.errors import ApplicationStateError

    try:
        for records in releases:
            records.check_release()
    except (ApplicationStateError, PermissionError, DungeonMindError) as exc:
        raise ValueError("Selected statement access unavailable") from exc


def _read_statements(context, identities, *, principal, matches=None, measure_detail=nullcontext,
                     reserve_transfer=None, deferred=None):
    from dungeonmind.domain.errors import DungeonMindError
    from application_state.errors import ApplicationStateError

    try:
        reads, unavailable, releases = _selected_statements(
            context, identities, principal, matches, measure_detail, reserve_transfer,
        )
    except (ApplicationStateError, PermissionError, DungeonMindError) as exc:
        raise ValueError("Selected statement access unavailable") from exc
    if deferred is not None:
        deferred.extend(releases)
    else:
        _release_statements(releases)
    return reads, unavailable


def _selected_statements(context, identities, principal, matches, measure_detail, reserve_transfer):
    from .record_statement_read import plan_selection

    query, repo = context.query, context.repository
    releases = []
    authority = query.authority
    matches = {m.statement_id: m for m in (query.matches if matches is None else matches)}
    reads, unavailable = [], []
    open_passage = (statements.statement_passage_reader(reserve_transfer)
                    if reserve_transfer is not None else statements._open_statement_passage)
    for identity in identities:
        match = matches[identity]
        try:
            with measure_detail("native_graph_statement_bundle"):
                selected = plan_selection(context, match, principal, open_passage)
                records = None
                if selected is None:
                    bundle = statements._bundle(repo, authority.native_world_id, authority.revision_id,
                        match.campaign_id, identity, 'gm', pinned=context.pinned, open_passage=open_passage)
                else:
                    records, bundle = selected
                    releases.append(records)
                if not set(match.discovery_assertion_ids) <= set(bundle['assertion_ids']):
                    raise ValueError('Selected bundle differs from discovery witness')
            support, body_size = build_support(repo, authority.native_world_id,
                authority.revision_id, bundle, context.pinned, with_body_size=True,
                measure_detail=measure_detail, open_passage=open_passage, records=records)
            with measure_detail("native_graph_read_validation"):
                read = NativePlanStatementReadV1(support=support, source_body_bytes=body_size)
                validate_support_authority(authority, read)
            reads.append(read)
        except statements.StatementUnavailableError:
            unavailable.append(identity)
    return tuple(reads), tuple(unavailable), releases


def _bounded_assertion_passages(access, support_ids, measure_detail, *, reserve_transfer=None):
    reuse = getattr(reserve_transfer, "reuse_transfer", None)
    reuse_options = {"reuse_transfer": reuse} if reuse is not None else {}
    with measure_detail("native_graph_source_batch"):
        batch = open_admitted_native_evidence_spans(
            access, support_ids, transfer_waves=MAX_NATIVE_TEXT_PASSAGE_WAVES,
            reserve_transfer=reserve_transfer, **reuse_options,
        )
    return dict(zip(support_ids, batch.passages, strict=True))


def _read_assertion_text_span(access, ref, *, opened, historical_view, measure_detail,
                              reserve_transfer=None):
    identity = ref.evidence_ref_id
    if opened is not None:
        passage = opened.get(identity)
        if passage is not None:
            pin = passage.pin
            with measure_detail("native_graph_span_projection"):
                return NativeAssertionSpanV1(
                    evidence_ref_id=pin.evidence_ref_id, source_artifact_id=pin.source_artifact_id,
                    source_revision_id=pin.source_revision_id, body_sha256=pin.content_sha256,
                    start_byte=pin.start_byte, end_byte=pin.end_byte,
                    span_sha256=pin.slice_sha256, text=passage.text,
                )
    if not historical_view and (opened is not None or reserve_transfer is not None):
        # Keep skipped recap bytes unexplored, including on views that lack
        # the bounded reader. A non-recap support may cover a complete source.
        if opened is not None and identity not in opened:
            return None
        with measure_detail("native_graph_source_open"):
            metadata = list_admitted_native_text_sources(access, evidence_ref_ids=(identity,))
        if not metadata.complete or len(metadata.sources) != 1:
            return None
        source, = metadata.sources
        if source.source_artifact.source_classification == "dungeonbuddy.source:session_recap":
            return None
        if opened is not None:
            # The bounded reader's full-source exception requires a whole proof.
            if not ref.source_revision_id or not ref.source_span_ref_id:
                return None
            key = (ref.source_artifact_id, ref.source_revision_id, ref.source_span_ref_id)
            with measure_detail("native_graph_source_open"):
                record, = access.source_view.get_native_span_metadata((key,))
            if record is None or (record.proof.start_byte, record.proof.end_byte) != (0, record.body_size):
                return None

    with measure_detail("native_graph_source_open"):
        original = open_admitted_native_text(access, identity)
    if original.status != "available":
        return None
    with measure_detail("native_graph_span_projection"):
        return NativeAssertionSpanV1(
            evidence_ref_id=identity, source_artifact_id=original.source_artifact_id,
            source_revision_id=original.source_revision_id, body_sha256=original.body_sha256,
            start_byte=original.span_start_byte, end_byte=original.span_end_byte,
            span_sha256=original.span_sha256,
            text=original.body_text.encode()[original.span_start_byte:original.span_end_byte].decode(),
        )


def _read_assertions(
    context, identities, *, principal, matches=None, measure_detail=nullcontext, historical_view=False,
    reserve_transfer=None,
):
    query = context.query
    inventory = {m.assertion_id: m for m in (query.assertion_matches if matches is None else matches)}
    if not identities:
        return (), ()
    materialize = partial(
        _materialize_assertions, context, inventory, identities,
        measure_detail=measure_detail, historical_view=historical_view, reserve_transfer=reserve_transfer,
    )
    if isinstance(context.pinned, RecordHead):
        from .record_plan_history import assertion_grant
        with assertion_grant(context, identities, principal) as selected:
            return materialize(selected.results, selected.support)
    read_context, access, _, _ = context.pinned
    with measure_detail("native_graph_assertion_lookup"):
        if isinstance(read_context, RetainedSelectiveQuery):
            evidence_results = read_context.get_assertions_evidence(identities)
        else:
            evidence_results = EvidenceReadService().get_assertions_evidence(read_context, identities)
    return materialize(evidence_results, access)


def _materialize_assertions(
    context, inventory, identities, evidence_results, access, *, measure_detail, historical_view, reserve_transfer,
):
    authority = context.query.authority
    reads, unavailable = [], []
    # Share frozen verified spans and a single ordered transfer across the entire grant.
    verified_spans = {}

    def admitted_supports(identity, result):
        with measure_detail("native_graph_assertion_verification"):
            if (result.identity.space_id, result.identity.revision_id) != (authority.native_world_id, authority.revision_id):
                raise ValueError('Core assertion read changed pinned authority')
            if not result.available or result.completeness.status != 'complete' or result.assertion is None:
                return identity, None, (), ()
            assertion = assertion_contract(result.assertion)
            match = inventory[identity]
            if digest(assertion) != match.assertion_sha256 or assertion.subject_entity_id != match.subject_entity_id:
                raise ValueError('Native assertion changed after discovery')
            refs = tuple(EvidenceRefV3.model_validate(e, from_attributes=True) for e in result.evidence)
            supports = [e for e in refs if e.evidence_role == 'support']
            if not supports:
                return identity, None, (), ()
            return identity, assertion, refs, supports

    selected = (admitted_supports(identity, result) for identity, result in zip(identities, evidence_results, strict=True))
    bounded = callable(getattr(access.source_view, "read_native_evidence_spans", None))
    opened = None
    if bounded:
        selected = tuple(selected)
        limit = MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS * MAX_NATIVE_TEXT_PASSAGE_WAVES
        support_ids = tuple(dict.fromkeys(
            ref.evidence_ref_id for _, _, _, supports in selected for ref in supports
            if not ref.evidence_ref_id.startswith('pdf-region:')
        ))[:limit]

    for identity, assertion, refs, supports in selected:
        if assertion is None:
            unavailable.append(identity)
            continue
        spans = []
        for ref in supports:
            span = verified_spans.get(ref.evidence_ref_id)
            if span is None and ref.evidence_ref_id.startswith('pdf-region:'):
                try:
                    with measure_detail("native_graph_source_open"):
                        region, _ = open_admitted_pdf_evidence(
                            ref, space_id=authority.native_world_id,
                            load=context.repository.get_native_pdf_source,
                        )
                except ValueError:
                    break
                with measure_detail("native_graph_span_projection"):
                    span = NativeAssertionPdfRegionV1(
                        evidence_ref_id=ref.evidence_ref_id,
                        source_artifact_id=ref.source_artifact_id,
                        source_revision_id=region.source_revision_id,
                        region=region,
                    )
                verified_spans[ref.evidence_ref_id] = span
            if span is None:
                if bounded and opened is None:
                    opened = _bounded_assertion_passages(
                        access, support_ids, measure_detail, reserve_transfer=reserve_transfer,
                    )
                span = _read_assertion_text_span(
                    access, ref, opened=opened, historical_view=historical_view,
                    measure_detail=measure_detail, reserve_transfer=reserve_transfer,
                )
                if span is None:
                    break
                verified_spans[ref.evidence_ref_id] = span
            spans.append(span)
        if len(spans) != len(supports):
            unavailable.append(identity)
            continue
        with measure_detail("native_graph_read_validation"):
            reads.append(NativePlanAssertionReadV1(assertion=assertion, evidence=refs, spans=tuple(spans)))
    return tuple(reads), tuple(unavailable)


def reopen_settled_context(query, principal, source):
    """Resume the saved selection alongside its independently reopened source catalog."""
    context = reopen_context(query, principal, support_only=True)
    if isinstance(context.pinned, RecordHead):
        from .record_plan_history import require_recovery_source
        require_recovery_source(context, source)
    return context


def reopen_context(query, principal, *, support_only=False):
    """Current access to a retained query's original R, without re-running search."""
    _require_gm(principal)
    authority = query.authority
    from apps.live_control_server.services.hosted_native_graph_access import require_guest_read_access
    require_guest_read_access(principal, authority.managed_world_id)
    if getattr(principal, 'managed_world_id', authority.managed_world_id) != authority.managed_world_id:
        raise ValueError('Historical native query World differs from principal World')
    bound = resolve_managed_world_binding(authority.managed_world_id)
    if (bound.managed_world_id, bound.native_world_id, bound.binding_version) != (
            authority.managed_world_id, authority.native_world_id, authority.binding_version):
        raise ValueError('Historical native query binding changed')
    repo = statements.native.repository()
    if support_only:
        from .record_plan_history import retained_support_head
        head = retained_support_head(repo, authority, principal)
        if head is not None:
            return QueryContext(query, bound, head, repo, principal, resolve_managed_world_binding)
    pinned = statements._context(repo, authority.native_world_id, authority.revision_id,
        authority.campaign_id, principal.role, scope_mode=authority.scope_mode)
    h = _query_descriptors(pinned[1], authority.native_world_id, authority.revision_id)
    if (h['domain_ref'] != authority.domain_ref.model_dump() or h['profile_ref'] != authority.profile_ref.model_dump()
            or pinned[1].source_view.epoch < authority.acquisition_epoch):
        raise ValueError('Historical native query authority changed')
    require_guest_read_access(principal, authority.managed_world_id)
    return QueryContext(query, bound, pinned, repo, principal, resolve_managed_world_binding)
