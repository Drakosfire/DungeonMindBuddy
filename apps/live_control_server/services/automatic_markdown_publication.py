"""Publish verified groups from one current retained Markdown extraction."""

from dataclasses import replace
from hashlib import sha256
import json

from dungeonmind.application.vnext import EntityReadService, open_admitted_native_text_batch
from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
from worldkeeper.application import contracts as wk
from worldkeeper.application.preparation import InvalidWorldChange

from graph_memory.extraction.processing_timing import span
from application_state.ingest.document_publication import (
    PublicationCandidate, read_publication_candidates, save_publication_candidate,
)
from application_state.ingest.components import get_component_bytes
from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as sources
from apps.live_control_server.integrations.dungeonmind.assertion_qualification import CURRENT_WORLD_BUILDING_V6_TARGET
from apps.live_control_server.services import automatic_record_identity
from apps.live_control_server.services.automatic_markdown_commit import (
    AutomaticPublicationBindingChanged, AutomaticPublicationPinChanged, commit_automatic_candidate, prepare_automatic_candidate,
)
from apps.live_control_server.services.automatic_markdown_evidence import (
    AutomaticEvidence, AutomaticSupportRoleConflict, register_candidate_support,
)
from apps.live_control_server.services.automatic_markdown_grounding import (
    assess_markdown_claims, model_visible_passage,
)
from apps.live_control_server.services.automatic_markdown_identity import (
    IdentityDisposition, PublicationIdentity, resolve_automatic_identity,
)
from apps.live_control_server.services.automatic_markdown_relationships import (
    automatic_relationship_operation, contradicts_admitted_relationship, recap_precedence_operation,
    relationship_predicate_is_declared,
)
from apps.live_control_server.services.extract_promote import ExtractPromoteError
from apps.live_control_server.services.graph_run_registry import load_reviewable_extraction_data
from apps.live_control_server.services.native_recap_preparation import (
    FICTIONAL_ANCHOR, TIMELINE_PREDICATE, ReviewRefused, _KINDS, _campaign_timeline,
    _reviewable_preview, _validate_unplaced_occurrence, is_explicit_prep_event,
)
from apps.live_control_server.services.tagged_document_context import graph_references
from apps.live_control_server.services.world_graph_binding import initialize_empty_world_graph
from graph_memory.anchor_quotes import find_anchor_quote_matches, normalize_for_match
from graph_memory.predicate_catalog import SOURCE_PRECEDENCE_PREDICATE
from graph_memory.vnext.domain_runtime import CAMPAIGN_SCOPE_AXIS


@span("identity_lookup")
def _current_identities(repository, space, revision, campaign, *, include_campaigns=False):
    read, access, _, _ = native.read_context(
        repository, space, revision, campaign, scope_mode="campaign" if campaign else "world",
    )
    listing = EntityReadService().list_entities_with_support(read).listing
    if listing.completeness.status != "complete":
        raise ValueError("Graph identity lookup was incomplete")
    rows, scoped = _identity_rows(
        {key: access.parsed.get_assertion(key) for key in listing.admitted_assertion_ids}, campaign, include_campaigns,
    )
    return rows, access, tuple(scoped)


def _corpus_surface(assertion):
    """A role surface labels one statement argument, never a canonical object."""
    from collections.abc import Mapping

    for entry in getattr(assertion.metadata, "domain_metadata", ()):
        payload = entry.payload
        if (isinstance(payload, Mapping)
                and payload.get("schema") == "dmb_corpus_topology_v1"
                and payload.get("kind") == "occurrence"):
            return True
    return False


def _identity_rows(admitted, campaign, include_campaigns=False):
    facts = {}
    scoped = {}
    for key, assertion in admitted.items():
        scope = next((part.value for part in assertion.metadata.scope if part.axis == CAMPAIGN_SCOPE_AXIS), None)
        if not include_campaigns and scope is not None and scope != campaign:
            continue
        scoped[key] = assertion
        if assertion.predicate == "dnd5e:name" and _corpus_surface(assertion):
            continue
        if assertion.predicate not in {"dnd5e:name", "dnd5e:classification", "dnd5e:summary"}:
            continue
        facts.setdefault((assertion.subject_entity_id, scope), []).append(assertion)
    from graph_memory.vnext.world_vocabulary import KIND_ALIASES
    kinds = {term: kind for kind, term in _KINDS.items() if kind not in KIND_ALIASES}
    kinds["dnd5e:encounter"] = "combat_encounter"
    kinds.update({"dnd5e:npc": "character", "dnd5e:player_character": "character"})
    roles = {}
    for a in scoped.values():
        if a.predicate == "dnd5e:classification" and a.value.kind == "term_ref":
            roles.setdefault(a.subject_entity_id, set()).add(a.value.term)
    rows = []
    for (entity, scope), assertions in facts.items():
        names, summaries, classifications = [], [], []
        terms = roles.get(entity, set())
        endpoint_kind = ""
        if len(terms) == 1:
            term, = terms
            endpoint_kind = {"dnd5e:npc": "npc", "dnd5e:player_character": "pc"}.get(term, kinds.get(term, ""))
        observed_sessions, occurrence_supports = set(), []
        for item in assertions:
            if item.predicate == "dnd5e:name" and item.value.kind == "literal" and isinstance(item.value.value, str):
                names.append(item.value.value)
            elif item.predicate == "dnd5e:summary" and item.value.kind == "literal" and isinstance(item.value.value, str):
                summaries.append(item.value.value)
                if item.metadata.claim_mode == "dungeonbuddy.claim:observed_event":
                    temporal = native.assertion_contract(item).metadata.temporal_scope
                    if temporal.kind == "domain_ref" and temporal.schema_term == FICTIONAL_ANCHOR:
                        payload = temporal.payload
                        if isinstance(payload, dict) and isinstance(payload.get("start"), dict):
                            session = payload["start"].get("session")
                            if type(session) is int and session > 0:
                                observed_sessions.add(session)
                                occurrence_supports.append(tuple(item.metadata.evidence_ref_ids))
            elif item.predicate == "dnd5e:classification" and item.value.kind == "term_ref":
                label = kinds.get(item.value.term, item.value.term)
                classifications.append(label)
        if names:
            rows.append(PublicationIdentity(
                entity, scope, classifications[0] if len(set(classifications)) == 1 else "",
                tuple(names), tuple(summaries), frozenset(observed_sessions), tuple(occurrence_supports),
                endpoint_kind=endpoint_kind,
            ))
    return tuple(rows), scoped


def _metadata(refs, campaign, audience_schema):
    model = wk.AudienceAssertionMetadata if audience_schema else wk.AssertionMetadata
    state = {"lifecycle": "active"} if audience_schema else {"standing": "provisional"}
    return model(
        scope=(wk.ScopeBinding(CAMPAIGN_SCOPE_AXIS, campaign),) if campaign else (),
        visibility=wk.Visibility("labels_any", (native.GM_LABEL,)), epistemic_basis="asserted",
        claim_mode="dungeonbuddy.claim:fact", evidence_ref_ids=tuple(sorted(refs)),
        temporal_scope=wk.TemporalScope(kind="unknown"), **state,
    )


def _observed_metadata(metadata, session):
    return replace(
        metadata, claim_mode="dungeonbuddy.claim:observed_event",
        temporal_scope=wk.TemporalScope.domain_ref(FICTIONAL_ANCHOR, {"start": {"session": session}}),
    )


def _recap_placement(record, entity_id, metadata, *, access, space, campaign, session, reader=None):
    """Place the occurrence only on an independently admitted campaign timeline."""
    try:
        timeline = reader.timeline(entity_id, TIMELINE_PREDICATE) if reader else _campaign_timeline(access, space, campaign)
        if timeline is None:
            return ()
        if not reader and entity_id is not None:
            _validate_unplaced_occurrence(access, space, campaign, entity_id, timeline)
    except ReviewRefused as exc:
        if exc.code in {"campaign_timeline_requires_unique_identity", "event_already_placed_on_timeline"}:
            return ()
        raise
    return (wk.CreateRelationship(
        f"{record.node_id}:placement",
        wk.DurableObjectRef(entity_id) if entity_id is not None else wk.ResultOf(record.node_id),
        TIMELINE_PREDICATE, wk.DurableObjectRef(timeline), _observed_metadata(metadata, session),
    ),)


def _node_operations(record, entity_id, metadata, *, identity_scope, supported_summary, observed_session=None):
    facts = []
    if entity_id is None:
        identity_metadata = replace(metadata, scope=identity_scope)
        facts.extend((
            wk.CreateFact(f"{record.node_id}:name", "dnd5e:name", wk.LiteralFactValue.from_json(record.label), identity_metadata),
            wk.CreateFact(f"{record.node_id}:kind", "dnd5e:classification", wk.TermRefFactValue(_KINDS[record.node_type]), identity_metadata),
        ))
    if supported_summary:
        summary_metadata = _observed_metadata(metadata, observed_session) if observed_session is not None else metadata
        facts.append(wk.CreateFact(
            f"{record.node_id}:summary", "dnd5e:summary", wk.LiteralFactValue.from_json(supported_summary), summary_metadata,
        ))
    if entity_id:
        return (wk.UseExisting(entity_id, tuple(facts)),)
    return (wk.CreateObject(record.node_id, tuple(facts)),)


@span("journal")
def _mark(candidate, state, reason, **attrs):
    return save_publication_candidate(replace(candidate, state=state, payload={"reason": reason, **attrs}))


def _committed_endpoint(candidate, record):
    payload = candidate.payload
    if payload.get("entity_id"):
        return payload["entity_id"], record.node_type
    result = payload.get("result", {})
    for entry in result.get("object_results", []):
        if entry["client_op_id"] == record.node_id:
            return entry["durable_object_id"], record.node_type
    return None


def _occurrence_witnesses(access, admitted, spans, identities):
    expected = {
        (span.start_byte, span.end_byte, span.expected_slice_sha256)
        for span in spans
    }
    eligible_groups = [
        (entity.entity_id, support) for entity in identities for support in entity.occurrence_supports
        if support and all(
            (ref := access.parsed.get_evidence(evidence_id)) is not None
            and ref.source_artifact_id == admitted.source_artifact_id
            and ref.source_revision_id == admitted.source_revision_id
            for evidence_id in support
        )
    ]
    ids = list(dict.fromkeys(evidence_id for _, group in eligible_groups for evidence_id in group))
    opened = dict(zip(ids, open_admitted_native_text_batch(access, ids), strict=True)) if ids else {}
    return frozenset(
        entity_id for entity_id, group in eligible_groups
        if all(opened[evidence_id].status == "available" for evidence_id in group)
        and {
            (opened[evidence_id].span_start_byte, opened[evidence_id].span_end_byte, opened[evidence_id].span_sha256)
            for evidence_id in group
        } == expected
    )


def _linked_ids(record, source_blocks):
    return {
        href.removeprefix("#dmb-ref:graph-node:").removeprefix("dmb-node:")
        for block in source_blocks for href, label in graph_references(block)
        if normalize_for_match(label) == normalize_for_match(record.label)
    }


def _occurrence_rows(identities, campaign, session, label, explicit=None):
    name = normalize_for_match(label)
    return tuple(
        row for row in identities
        if row.campaign_id == campaign and row.observed_sessions == {session}
        and (row.entity_id == explicit or any(normalize_for_match(value) == name for value in row.names))
    )


@span("identity_match")
def _candidate_identity(
    record, identities, campaign, quoted_passages, source_blocks, *, observed_session=None, occurrence_source=None, occurrence_ids=None,
):
    linked_ids = _linked_ids(record, source_blocks)
    if len(linked_ids) > 1:
        return IdentityDisposition("defer", "ambiguous_identity")
    explicit = next(iter(linked_ids), None)
    if observed_session is not None:
        identities = _occurrence_rows(identities, campaign, observed_session, record.label, explicit)
        if explicit is None:
            matched = occurrence_ids if occurrence_ids is not None else _occurrence_witnesses(*occurrence_source, identities)
            identities = tuple(row for row in identities if row.entity_id in matched)
        return resolve_automatic_identity(
            record, identities, campaign_id=campaign, explicit_id=explicit,
            corroborated_ids=frozenset(row.entity_id for row in identities),
        )
    corroborated = frozenset(
        entity.entity_id for entity in identities if any(
            find_anchor_quote_matches(passage, list(entity.summaries)) for passage in quoted_passages
        )
    )
    return resolve_automatic_identity(
        record, identities, campaign_id=campaign, explicit_id=explicit, corroborated_ids=corroborated,
    )


def _literal_name_is_supported(name, passages):
    for passage in passages:
        for match in find_anchor_quote_matches(passage, [name]):
            if ((match.char_start == 0 or not passage[match.char_start - 1].isalnum())
                    and (match.char_end == len(passage) or not passage[match.char_end].isalnum())):
                return True
    return False


@span("grounding")
def _ground_candidates(data, records, work_id, *, recap=False, assessment_model=None):
    node_labels = {identifier: label for kind, identifier, label, _ in records if kind == "node"}
    evidence = None
    support = {}
    claims = []
    keys = []
    for kind, identifier, label, record in records:
        if record.proposed_action in {"defer", "reject", "ignore"} or record.semantic_state.evidence_role in {
            "contradiction", "contradicted",
        }:
            continue
        try:
            if evidence is None:
                evidence = AutomaticEvidence(data)
            spans, source_blocks = evidence.support(record)
        except (ExtractPromoteError, ValueError):
            continue
        excerpts = tuple(data.source_bytes[span.start_byte:span.end_byte].decode("utf-8") for span in spans)
        context = {
            "excerpts": [model_visible_passage(text) for text in excerpts],
            "surrounding_blocks": [model_visible_passage(text) for text in source_blocks],
        }
        support[kind, identifier] = (spans, excerpts, source_blocks)
        if kind == "node":
            identity_claim = {"name": label, "kind": record.node_type}
            if recap and record.node_type == "event":
                identity_claim["requires_played_occurrence"] = True
            claims.append({"assertion": identity_claim, **context})
            keys.append((kind, identifier, "identity"))
            if (record.description or "").strip():
                assertion = {"subject": label, "description": record.description}
                if recap and record.node_type == "event":
                    assertion["requires_played_occurrence"] = True
                claims.append({"assertion": assertion, **context})
                keys.append((kind, identifier, "summary"))
        elif kind == "edge":
            if record.from_node_id in node_labels and record.to_node_id in node_labels:
                claims.append({"assertion": {
                    "source": node_labels[record.from_node_id], "predicate": record.relationship_type,
                    "target": node_labels[record.to_node_id],
                }, **context})
                keys.append((kind, identifier, "relationship"))
        elif record.subject_candidate_node_id in node_labels and record.description.strip():
            claims.append({"assertion": {
                "subject": node_labels[record.subject_candidate_node_id], "description": record.description,
            }, **context})
            keys.append((kind, identifier, "summary"))
    if not claims:
        return support, {}
    model = assessment_model or data.run.lineage.get("model_id")
    if not model:
        raise ValueError("Saved reader run does not specify its assessment model")
    return support, dict(zip(keys, assess_markdown_claims(work_id, model, claims), strict=True))


def _record_reader_rejections(work_id, run, prior, binding_version):
    ref = getattr(run, "components", {}).get("consolidation_diagnostics")
    if ref is None:
        return
    diagnostics = json.loads(get_component_bytes(run_id=run.run_id, kind=ref.kind, content_sha256=ref.sha256))
    for item in diagnostics.get("rejected_world_edge_endpoints", []):
        identifier = f"reader-rejected-edge:{item['ordinal']}"
        if ("edge", identifier) not in prior:
            _mark(PublicationCandidate(
                work_id, "edge", identifier, run.run_id, "Unresolved relationship endpoint", "deferred", 0, {}, binding_version,
            ), "rejected", "unknown_candidate_endpoint")


_REVIEW_REASONS = {
    "node": {"missing_candidate_identity", "explicit_identity_unavailable", "ambiguous_identity"},
    "edge": {"relationship_endpoint_unavailable"},
    "source_observation": {"observation_subject_unavailable"},
}


def _review_ready(records, journal, run_id, binding):
    """An explicit request owns one assessment. Human holds survive its completion."""
    expected = {(kind, identifier) for kind, identifier, _, _ in records}
    if len(expected) != len(records) or not expected.issubset(journal):
        return False
    held = False
    for key, row in journal.items():
        if (key != (row.kind, row.candidate_id) or row.run_id != run_id
                or row.binding_version != binding["binding_version"]):
            return False
        if row.state == "rejected":
            continue
        if key not in expected:
            return False
        if row.state == "published":
            if row.payload.get("binding") != binding:
                return False
            if row.payload.get("reason") != "existing_identity":
                result = row.payload.get("result") or {}
                if (result.get("verification", {}).get("exact_child_read_back") is not True
                        or not (result.get("object_results") or result.get("assertion_results"))):
                    return False
            continue
        pin = row.payload.get("pin")
        if (row.state != "deferred" or row.payload.get("reason") not in _REVIEW_REASONS.get(row.kind, ())
                or not isinstance(pin, list) or len(pin) != 2 or not pin[0] or pin[1] is None):
            return False
        held = True
    return held


def publish_markdown_run(root, work, run, saved_revision, *, is_current, settle_holds=False):
    """Drain source-backed candidates under the reader's existing per-work lease."""
    return _publish_saved_run(
        root, work, run, saved_revision, is_current=is_current, source_campaign=work.campaign_id, settle_holds=settle_holds,
    )


def publish_recap_run(root, work, run, saved, *, is_current, settle_holds=False):
    """Adapt the recap's native World and campaign to the shared document writer."""
    return _publish_saved_run(
        root, work, run, saved.page.object_revision, is_current=is_current,
        source_campaign=saved.page.campaign_id, settle_holds=settle_holds, recap_session=saved.metadata.recap_session,
    )


def _publish_saved_run(root, work, run, saved_revision, *, is_current, source_campaign, recap_session=None, settle_holds=False):
    data = load_reviewable_extraction_data(root, run.run_id)
    artifact = data.source_artifact
    if (
        artifact.workspace_document_id != str(work.source_id)
        or artifact.campaign_id != work.campaign_id
        or artifact.content_sha256 != work.content_sha256
        or sha256(data.source_bytes).hexdigest() != work.content_sha256
    ):
        raise ValueError("Retained reader output does not belong to this document revision")

    if recap_session is None:
        if artifact.world_id != work.world_id or data.run.source_domain == "recap":
            raise ValueError("Retained Markdown reader output belongs to another source scope")
    else:
        current = native.binding(work.world_id)
        launch = data.run.lineage.get("world_campaign_ingest_context", {})
        if (
            data.run.source_domain != "recap"
            or artifact.source_domain != "recap"
            or data.run.campaign_id != work.campaign_id
            or artifact.session_id != f"session-{recap_session}"
            or data.run.session_id != artifact.session_id
            or artifact.world_id != current["native_world_id"]
            or launch.get("managed_world_id") != work.world_id
            or launch.get("native_world_id") != current["native_world_id"]
            or launch.get("binding_version") != current["binding_version"]
            or launch.get("campaign_id") != work.campaign_id
        ):
            raise ValueError("Retained recap reader output belongs to another source scope")
    preview = _reviewable_preview(data)
    campaign = work.campaign_id if recap_session is not None or work.campaign_id != work.world_id else None
    records = [("node", item.node_id, item.label, item) for item in preview.nodes]
    records.extend(("edge", item.edge_id, item.label, item) for item in preview.edges)
    records.extend(("source_observation", item.observation_id, item.title, item) for item in preview.source_observations)
    def authorize_world(world):
        if world != work.world_id or not is_current():
            raise AutomaticPublicationPinChanged("Saved document is no longer current")

    initialize_empty_world_graph(work.world_id, authorize_world=authorize_world)
    binding = native.binding(work.world_id)
    if recap_session is not None and binding != current:
        raise AutomaticPublicationPinChanged("Saved recap World binding changed")
    space = binding["native_world_id"]
    binding_version = binding["binding_version"]
    prior = read_publication_candidates(work.work_id, binding_version=binding_version)
    _record_reader_rejections(work.work_id, data.run, prior, binding_version)
    if all(
        (candidate := prior.get((kind, identifier))) is not None
        and candidate.run_id == run.run_id and candidate.state in {"published", "rejected"}
        for kind, identifier, _, _ in records
    ):
        return True
    # Recover a fully journaled explicit operation before any source admission,
    # assessment or Graph write. Legacy imports still reopen on pin changes.
    if settle_holds and _review_ready(records, prior, run.run_id, binding):
        return True
    repository = native.repository()

    if prior and all(
        (candidate := prior.get((kind, identifier))) is not None and candidate.run_id == run.run_id
        and (candidate.state in {"published", "rejected"} or candidate.payload.get("pin"))
        for kind, identifier, _, _ in records
    ):
        # This poll can only defer work. Admission and writes below still
        # verify their own authority when either version changes.
        head = repository.get_head(space)
        if head is None:
            raise ValueError("native World has no head")
        pin = [head.head_revision_id, repository.open_native_source_view(space).epoch]
        if all(row.state in {"published", "rejected"} or row.payload.get("pin") == pin for row in prior.values()):
            return False

    def authorize_native(world, native_world):
        authorize_world(world)
        if native_world != space or native.binding(world) != binding:
            raise AutomaticPublicationPinChanged("Saved document Graph binding changed")

    try:
        admission = sources.admit_native_world_source(
            root, str(work.source_id), expected_revision=saved_revision,
            expected_body_sha256=work.content_sha256, expected_campaign_id=source_campaign,
            authorize_world=authorize_world,
        )
    except sources.NativeWorldSourceAdmissionError as exc:
        if exc.code not in {"source_too_large", "unsupported_visibility", "unsupported_source"}:
            raise
        for kind, identifier, label, _ in records:
            candidate = prior.get((kind, identifier)) or PublicationCandidate(
                work.work_id, kind, identifier, run.run_id, label, "deferred", 0, {}, binding_version,
            )
            if candidate.state == "deferred":
                _mark(candidate, "rejected", exc.code)
        return not any(row.state == "prepared" for row in prior.values())
    if admission.state != "admitted" or admission.space_id != space:
        raise AutomaticPublicationPinChanged("Saved document source admission changed")
    source_fence = sources.bind_native_source_write(
        root, str(work.source_id), expected_revision=saved_revision,
        expected_body_sha256=work.content_sha256, expected_campaign_id=source_campaign, authorize_world=authorize_native,
    )
    candidates_to_assess = records if recap_session is None else [
        item for item in records if not is_explicit_prep_event(item[3])
    ]
    support, judgments = _ground_candidates(
        data, candidates_to_assess, work.work_id, recap=recap_session is not None,
        assessment_model="gpt-5.4-mini" if recap_session is not None else None,
    )
    endpoints = {}
    rejected_nodes = set()
    deferred = False
    for kind, identifier, label, record in records:
        candidate = prior.get((kind, identifier)) or PublicationCandidate(
            work.work_id, kind, identifier, run.run_id, label, "deferred", 0, {}, binding_version,
        )
        if candidate.run_id != run.run_id:
            raise ValueError("Publication journal belongs to another retained run")
        if candidate.state == "prepared":
            try:
                candidate = commit_automatic_candidate(repository, candidate, binding=binding, source_fence=source_fence)
            except AutomaticPublicationBindingChanged:
                return False
            except AutomaticPublicationPinChanged:
                authorize_native(work.world_id, space)
                candidate = _mark(candidate, "deferred", "native_pin_changed")
        if candidate.state == "published":
            if candidate.payload.get("binding") != binding:
                return False
            if kind == "node" and (endpoint := _committed_endpoint(candidate, record)):
                endpoints[identifier] = endpoint
            continue
        if candidate.state == "rejected":
            if kind == "node":
                rejected_nodes.add(identifier)
            continue
        if record.proposed_action in {"defer", "reject", "ignore"}:
            _mark(candidate, "rejected", "reader_did_not_propose_publication")
            if kind == "node":
                rejected_nodes.add(identifier)
            continue
        if record.semantic_state.evidence_role in {"contradiction", "contradicted"}:
            _mark(candidate, "rejected", "candidate_evidence_contradicts_claim")
            if kind == "node":
                rejected_nodes.add(identifier)
            continue
        if recap_session is not None and is_explicit_prep_event(record):
            _mark(candidate, "rejected", "recap_preparation_not_played")
            if kind == "node":
                rejected_nodes.add(identifier)
            continue
        evidence = support.get((kind, identifier))
        if evidence is None:
            _mark(candidate, "rejected", "no_exact_candidate_support")
            if kind == "node":
                rejected_nodes.add(identifier)
            continue
        spans, quoted_passages, source_blocks = evidence
        reader = automatic_record_identity.select(repository, binding, campaign)
        if reader:
            pin = [reader.head.revision_id, reader.head.source_epoch]
        else:
            context, _ = native.access_context(repository, space)
            pin = [context["revision_id"], context["source_epoch"]]
        if candidate.payload.get("pin") == pin:
            deferred = True
            continue
        object_id = None
        assessed = {
            field: judgments[kind, identifier, field] for field in ("identity", "summary", "relationship")
            if (kind, identifier, field) in judgments
        }
        supported_summary = getattr(record, "description", None) if assessed.get("summary") == "entailed" else None
        if kind == "node":
            observed_session = recap_session if record.node_type == "event" else None
            if observed_session is not None and not supported_summary:
                _mark(candidate, "rejected", "recap_occurrence_not_entailed", assessment=assessed)
                rejected_nodes.add(identifier)
                continue
            identity_record = record if recap_session is None else replace(record, description=supported_summary)

            def resolve_identity(selected, revision):
                if selected:
                    return selected.identity(
                        identity_record, quoted_passages, source_blocks, observed_session, admission, spans,
                    )
                identities, identity_access, _ = _current_identities(repository, space, revision, campaign)
                return _candidate_identity(
                    identity_record, identities, campaign, quoted_passages, source_blocks, observed_session=observed_session,
                    occurrence_source=(identity_access, admission, spans),
                )

            identity = resolve_identity(reader, pin[0])
            if identity.state == "defer":
                _mark(candidate, "deferred", identity.reason, pin=pin)
                deferred = True
                continue
            object_id = identity.entity_id
            if object_id is None and (
                record.node_type not in _KINDS or not record.label.strip()
                or (observed_session is None and not _literal_name_is_supported(record.label, quoted_passages))
                or assessed.get("identity") != "entailed"
            ):
                _mark(candidate, "rejected", "new_identity_not_supported", assessment=assessed)
                rejected_nodes.add(identifier)
                continue
            if object_id is not None and not supported_summary:
                candidate = _mark(candidate, "published", "existing_identity", entity_id=object_id, binding=binding, assessment=assessed)
                endpoints[identifier] = _committed_endpoint(candidate, record)
                continue
        elif kind == "edge":
            dependencies = {record.from_node_id, record.to_node_id}
            if dependencies & rejected_nodes:
                _mark(candidate, "rejected", "relationship_endpoint_rejected")
                continue
            if not dependencies <= endpoints.keys():
                _mark(candidate, "deferred", "relationship_endpoint_unavailable", pin=pin)
                deferred = True
                continue
            if assessed.get("relationship") != "entailed":
                _mark(candidate, "rejected", "relationship_not_entailed", assessment=assessed)
                continue
        elif kind == "source_observation":
            if record.subject_candidate_node_id in rejected_nodes:
                _mark(candidate, "rejected", "observation_subject_rejected")
                continue
            endpoint = endpoints.get(record.subject_candidate_node_id)
            if endpoint is None:
                _mark(candidate, "deferred", "observation_subject_unavailable", pin=pin)
                deferred = True
                continue
            if not supported_summary:
                _mark(candidate, "rejected", "observation_not_entailed", assessment=assessed)
                continue
            object_id = endpoint[0]

        try:
            evidence_context, evidence = register_candidate_support(repository, admission, spans, source_fence=source_fence)
        except AutomaticSupportRoleConflict:
            _mark(candidate, "rejected", "exact_passage_has_incompatible_evidence_role", assessment=assessed)
            if kind == "node":
                rejected_nodes.add(identifier)
            continue
        reader = automatic_record_identity.select(repository, binding, campaign)
        if reader:
            current, access = evidence_context, None
            if "document_selection" not in current or (
                current["space_id"], current["revision_id"], current["source_epoch"]
            ) != (space, reader.head.revision_id, reader.head.source_epoch):
                raise AutomaticPublicationPinChanged("Graph changed after document evidence registration")
            schema = reader.head.graph_schema
        else:
            current, access = native.access_context(repository, space)
            if current != evidence_context:
                raise AutomaticPublicationPinChanged("Native source or Graph changed after evidence admission")
            schema = access.parsed.graph_schema
        metadata = _metadata(evidence, campaign, schema == NATIVE_AUDIENCE_GRAPH_SCHEMA)
        if kind == "node":
            if resolve_identity(reader, current["revision_id"]) != identity:
                raise AutomaticPublicationPinChanged("Candidate identity changed during publication")
            operations = _node_operations(
                record, object_id, metadata, identity_scope=metadata.scope, supported_summary=supported_summary,
                observed_session=observed_session,
            )
            if observed_session is not None:
                operations += _recap_placement(
                    record, object_id, metadata, access=access, space=space, campaign=campaign, session=observed_session, reader=reader,
                )
        elif kind == "edge":
            if reader:
                identities, assertions = reader.edge(
                    endpoints[record.from_node_id][0], endpoints[record.to_node_id][0],
                    precedence=recap_session is not None and record.relationship_type == SOURCE_PRECEDENCE_PREDICATE,
                )
            else:
                identities, read_access, admitted_ids = _current_identities(repository, space, current["revision_id"], campaign)
                assertions = tuple(read_access.parsed.get_assertion(i) for i in admitted_ids)
            visible_kinds = {}
            for identity_row in identities:
                role = identity_row.endpoint_kind
                visible_kinds.setdefault(identity_row.entity_id, set()).add(
                    identity_row.node_type if role is None else role
                )
            verified_endpoints = {}
            for key in (record.from_node_id, record.to_node_id):
                entity, _ = endpoints[key]
                kinds = visible_kinds.get(entity, set())
                if len(kinds) == 1 and "" not in kinds:
                    verified_endpoints[key] = (entity, next(iter(kinds)))
            try:
                if recap_session is not None and record.relationship_type == SOURCE_PRECEDENCE_PREDICATE:
                    operation = recap_precedence_operation(record, verified_endpoints, metadata, assertions)
                else:
                    operation = automatic_relationship_operation(
                        record, verified_endpoints, metadata, target=CURRENT_WORLD_BUILDING_V6_TARGET,
                    )
            except ValueError as exc:
                _mark(candidate, "rejected", str(exc))
                continue
            _, profile = native.descriptors(repository, space, current["revision_id"])
            if not relationship_predicate_is_declared(profile, operation.predicate):
                _mark(candidate, "rejected", "relationship_predicate_not_admitted_by_world")
                continue
            if contradicts_admitted_relationship(operation, assertions):
                _mark(candidate, "rejected", "contradicts_admitted_relationship")
                continue
            operations = (operation,)
        else:
            operations = (wk.UseExisting(object_id, (wk.CreateFact(
                identifier, "dnd5e:summary", wk.LiteralFactValue.from_json(record.description), metadata,
            ),)),)
        try:
            candidate = prepare_automatic_candidate(
                repository, current, candidate, operations, evidence, binding=binding, assessment=assessed, entity_id=object_id,
            )
        except InvalidWorldChange as exc:
            if exc.reason == "durable_endpoint_absent":
                _mark(candidate, "deferred", "relationship_endpoint_unavailable", pin=pin)
                deferred = True
                continue
            if exc.reason in {"malformed_semantic_contract", "no_contribution_items"}:
                _mark(candidate, "rejected", exc.reason, assessment=assessed)
                if kind == "node":
                    rejected_nodes.add(identifier)
                continue
            raise
        candidate = commit_automatic_candidate(repository, candidate, binding=binding, source_fence=source_fence)
        if kind == "node":
            endpoints[identifier] = (object_id, record.node_type) if object_id else _committed_endpoint(candidate, record)
    if deferred and settle_holds:
        journal = read_publication_candidates(work.work_id, binding_version=binding_version)
        return _review_ready(records, journal, run.run_id, binding)
    return not deferred
