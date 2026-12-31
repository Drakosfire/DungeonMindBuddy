"""Faithful native inspection; Core owns admission, identity and source access."""

from base64 import b64encode
from collections import OrderedDict
from collections.abc import Callable
from threading import Lock

from dungeonmind.application.vnext import (
    EntityReadService,
    NativeGraphOverviewCache,
    EvidenceReadService,
    list_admitted_native_text_sources,
    open_admitted_native_text,
    open_native_text_source_access_context,
)
from dungeonmind.application.vnext.errors import (
    KnowledgeReadContextIntegrityError,
    NativeTextSourceAccessIntegrityError,
)
from dungeonmind.application.vnext.native_source_access import NativeParsedRevisionCache
from dungeonmind.contracts.vnext.native_source import MAX_NATIVE_TEXT_BYTES
from dungeonmind.domain.errors import PersistenceIntegrityError
from dungeonmind.infrastructure.postgres.record_source_catalog import read_admitted_record_excerpts
from application_state.unit_of_work import unit_of_work
from apps.live_control_server.integrations.dungeonmind.native_world_source_admission import _repository
from fastapi.encoders import jsonable_encoder
from apps.live_control_server.services.native_pdf_evidence import pdf_region_text_evidence_id, render_admitted_pdf_evidence
from apps.live_control_server.integrations.dungeonmind import (
    native_registry_source as native,
)
from apps.live_control_server.models.native_graph_inspection import InspectionPin, NativeCompleteObjectRead, ObjectIndexRequest
from apps.live_control_server.integrations.dungeonmind.vnext_complete_object import (
    DungeonBuddyVNextReadIdentity,
    VNextCompleteObjectProjectionError,
    complete_object_projection_input,
    project_complete_world_object_vnext,
    render_complete_world_object,
    world_object_display_values,
)
from apps.live_control_server.services.agent_graph_auth import require_native_graph_gm


class InspectionUnavailable(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)




def _checked_binding(scope, principal, *, admitted_binding=None):
    require_native_graph_gm(principal)
    bound = admitted_binding
    if bound is None:
        bound = native.binding(scope.managed_world_id)
    if bound["managed_world_id"] != scope.managed_world_id:
        raise InspectionUnavailable("native_inspection_binding_changed")
    space = bound["native_world_id"]
    if isinstance(scope, InspectionPin):
        if (scope.native_world_id, scope.binding_version) != (
            space,
            bound["binding_version"],
        ):
            raise InspectionUnavailable("native_inspection_binding_changed")
    return bound


def _pinned(
    scope, principal, *, parsed_cache=None, reuse_revision=False,
    reuse_graph_proof=False, mark=None, measure=None, admitted_binding=None,
):
    bound = _checked_binding(scope, principal, admitted_binding=admitted_binding)
    space = bound["native_world_id"]
    verification_cache = None
    if reuse_revision:
        parsed_cache = _shared_parsed_cache
    if reuse_revision or reuse_graph_proof:
        verification_cache = (
            native.source_verification_caches.for_pin(scope) if isinstance(scope, InspectionPin)
            else native.source_verification_caches.for_scope(space, None)
        )
    if verification_cache is None:
        repo = native.read_repository()
    else:
        repo = native.read_repository(
            verification_cache=verification_cache,
            **({"measure": measure} if measure is not None else {}),
        )
    if isinstance(scope, InspectionPin):
        revision = scope.revision_id
    elif reuse_graph_proof:
        revision = None
    else:
        head = repo.get_head(space)
        if head is None:
            raise InspectionUnavailable("native_inspection_head_unavailable")
        revision = head.head_revision_id
    if mark:
        mark("graph_binding" if revision is None else "graph_head")
    try:
        read, access, _, profile = native.read_context(
            repo,
            space,
            revision,
            scope.campaign_id,
            principal.role,
            scope_mode=scope.scope_mode,
            parsed_cache=parsed_cache,
            prefer_verified_source_rows=verification_cache is not None,
            **({"overview_facts": True} if reuse_graph_proof else {}),
            **({"measure": measure} if measure is not None else {}),
        )
    except KnowledgeReadContextIntegrityError as exc:
        # The combined read also fails for corrupt revisions. Only translate an absent head.
        if isinstance(scope, ObjectIndexRequest) and repo.get_head(space) is None:
            raise InspectionUnavailable("native_inspection_head_unavailable") from exc
        raise
    if mark:
        mark("core_context")
    pin = InspectionPin(
        managed_world_id=scope.managed_world_id,
        native_world_id=space,
        binding_version=bound["binding_version"],
        revision_id=access.revision_id,
        scope_mode=scope.scope_mode,
        campaign_id=scope.campaign_id,
    )
    return bound, read, access, pin, profile


def _response(bound, pin, **payload):
    if native.binding(pin.managed_world_id) != bound:
        raise InspectionUnavailable("native_inspection_binding_changed")
    return {"scope": pin.model_dump(mode="json"), **payload}


def catalog(scope, principal):
    bound, pin, listing, assertions, _ = presentation_records(
        scope, principal, catalogue_receipt=not isinstance(scope, ObjectIndexRequest),
    )
    if isinstance(scope, ObjectIndexRequest) and scope.view == "named-classes":
        admitted = set(listing.admitted_assertion_ids)
        names, classes = {}, {}
        for assertion in assertions:
            if assertion.assertion_id not in admitted:
                raise InspectionUnavailable("native_inspection_unadmitted_assertion")
            key, value = assertion.subject_entity_id, assertion.value
            if (assertion.predicate == "dnd5e:name" and value.kind == "literal"
                    and isinstance(value.value, str)):
                names.setdefault(key, set()).add(value.value)
            elif assertion.predicate == "dnd5e:classification" and value.kind == "term_ref":
                classes.setdefault(key, set()).add(value.term)
        return _response(
            bound, pin, schema="dmb_native_named_classes_v1",
            identity=jsonable_encoder(listing.identity),
            completeness=jsonable_encoder(listing.completeness),
            objects=[{"id": key, "names": sorted(names[key]), "classes": sorted(classes[key])}
                     for entity in listing.entities
                     if (key := entity.entity_id) in names and key in classes],
        )
    if isinstance(scope, ObjectIndexRequest):
        names = {entity.entity_id: [] for entity in listing.entities}
        connections = 0
        for assertion in assertions:
            value = assertion.value
            if value.kind == "entity_ref":
                connections += 1
            elif (assertion.predicate == "dnd5e:name" and value.kind == "literal"
                  and isinstance(value.value, str) and assertion.subject_entity_id in names):
                names[assertion.subject_entity_id].append(value.value)
        return _response(
            bound, pin, schema="dmb_native_graph_objects_v1",
            identity=jsonable_encoder(listing.identity),
            completeness=jsonable_encoder(listing.completeness),
            connections=connections,
            objects=[{"id": key, "names": values} for key, values in names.items()],
        )
    return _response(
        bound,
        pin,
        schema="dmb_native_graph_catalog_v1",
        catalogue=jsonable_encoder(listing),
        assertions=[_wire_assertion(assertion) for assertion in assertions],
    )


# One worker-local overview, never a reader, request or response. Snapshot the
# slot under the lock, then verify provenance outside it on this request's view.
_overview_lock = Lock()
_last_overview = None


def presentation_records(
    scope, principal, *, reuse_graph_proof: bool = False, mark: Callable[[str], None] | None = None,
    measure: Callable[[str, float], None] | None = None, conditional=None,
    admitted_binding=None, catalogue_receipt: bool = False,
):
    global _last_overview
    # Object lists need the same admitted facts as the canvas, without detail lookup indexes.
    reuse_graph_proof = reuse_graph_proof or isinstance(scope, ObjectIndexRequest)
    bound, read, access, pin, profile = _pinned(
        scope, principal,
        parsed_cache=_shared_overview_cache if reuse_graph_proof else _shared_parsed_cache,
        reuse_graph_proof=reuse_graph_proof, mark=mark, measure=measure,
        admitted_binding=admitted_binding,
    )
    if conditional is not None and conditional.display_requested:
        from .native_graph_display import begin

        conditional.display_base = begin(
            principal, pin, access, conditional.admitted_support,
        )
    share = reuse_graph_proof and not catalogue_receipt and principal.auth_method != "hosted_guest"
    if share or conditional is not None:
        basis = (
            pin.model_dump(mode="json"), read.parsed.graph_payload_sha256,
            read.request.model_dump(mode="json"), read.parsed.domain_contract_ref,
            read.parsed.semantic_profile_ref,
        )
        if conditional is not None and conditional.matches(basis, read.source_reader):
            if mark:
                mark("verified_projection_reuse")
            return bound, pin, None, None, profile
    if share:
        key = (principal.subject, principal.auth_method, principal.role, basis)
        with _overview_lock:
            previous = _last_overview
        # A failed projection proof already established that we need a new listing.
        if (previous is not None and previous[0] == key
                and (conditional is None or not conditional.provenance_checked)
                and read.source_reader.matches_graph_proof(previous[1])):
            _, proof, listing, assertions = previous
            if conditional is not None:
                conditional.capture(basis, proof)
            if mark:
                mark("verified_listing_reuse")
            return bound, pin, listing, assertions, profile

    service = EntityReadService()
    if catalogue_receipt:
        listing, assertions = service.list_entities_with_assertions(read)
    else:
        listing = service.list_entity_rows(read)
        assertions = listing.assertions
    if share and read.source_reader.proof is not None:
        with _overview_lock:
            _last_overview = (key, read.source_reader.proof, listing, assertions)
    if conditional is not None:
        conditional.capture(basis, read.source_reader.proof)
    if mark:
        mark("entity_listing")
    return bound, pin, listing, assertions, profile


def _wire_assertion(record):
    return native.assertion_contract(record).model_dump(mode="json")


def authoring_identities(scope, principal):
    """Read authorized identity fields at one binding and graph revision."""
    bound, read, _, pin, _ = _pinned(scope, principal)
    service = EntityReadService()
    listing, admitted_aliases = service.list_entities_with_aliases(read)
    if listing.completeness.status != "complete":
        raise InspectionUnavailable("native_authoring_identities_partial")

    assertions_by_entity = {}
    for assertion_id in listing.admitted_assertion_ids:
        assertion = read.parsed.get_assertion(assertion_id)
        assertions_by_entity.setdefault(assertion.subject_entity_id, []).append(assertion)
    aliases_by_entity = {}
    for alias in admitted_aliases:
        aliases_by_entity.setdefault(alias.entity_id, []).append(alias.alias_text)

    identities = []
    for entity in listing.entities:
        entity_id = entity.entity_id
        assertions = tuple(assertions_by_entity.get(entity_id, ()))
        aliases = aliases_by_entity.get(entity_id, [])
        try:
            label, kind, summary = world_object_display_values(assertions, entity_id)
            selectable = True
        except VNextCompleteObjectProjectionError:
            label, kind, summary = f"Unresolved identity · {entity_id}", "entity", None
            selectable = False
            names = set()
            for assertion in assertions:
                if assertion.subject_entity_id == entity_id and assertion.predicate == "dnd5e:name":
                    value = getattr(assertion.value, "value", None)
                    if isinstance(value, str):
                        names.add(value)
            aliases.extend(sorted(names.difference(aliases)))
        identities.append({
            "node_id": entity_id,
            "label": label,
            "kind": kind,
            "role": kind,
            "summary": summary,
            "aliases": aliases,
            "selectable": selectable,
        })
    return _response(bound, pin, identities=identities)


SESSION_RECAP_SOURCE = "dungeonbuddy.source:session_recap"


def related_recaps(scope, principal, assertion_id):
    """Discover readable recap spans attached as support to the pinned assertion."""
    from .native_graph_record_assertion import open_pinned_support

    pin = scope
    bound = _checked_binding(pin, principal)
    with open_pinned_support(bound, pin, principal, assertion_id) as (result, access):
        support = tuple(e.evidence_ref_id for e in result.evidence if e.evidence_role == "support")
        sources = list_admitted_native_text_sources(access, evidence_ref_ids=support)
    if not sources.complete:
        raise InspectionUnavailable("native_inspection_source_unavailable")
    targets = [
        {
            "selection": {"kind": "source", "assertion_id": assertion_id, "evidence_ref_id": ref},
            "source_artifact_id": row.source_artifact.source_artifact_id,
            "source_revision_id": row.source_revision.source_revision_id,
        }
        for row in sources.sources
        if row.source_artifact.source_classification == SESSION_RECAP_SOURCE
        for ref in row.evidence_ref_ids
    ]
    return _response(bound, pin, schema="dmb_native_related_recaps_v1", targets=targets)


def read_assertion(pin: InspectionPin, principal, assertion_id: str):
    from .native_graph_record_assertion import read_pinned_assertion

    bound = _checked_binding(pin, principal)
    result = read_pinned_assertion(native.read_repository(), bound, pin, principal, assertion_id)
    if (
        not result.available or result.completeness.status != "complete"
        or result.assertion is None or result.assertion.assertion_id != assertion_id
        or (result.identity.space_id, result.identity.revision_id)
        != (pin.native_world_id, pin.revision_id)
    ):
        raise InspectionUnavailable("native_inspection_assertion_unavailable")
    return _response(bound, pin, assertion=_wire_assertion(result.assertion))


def _current_entity_context(pin, selection, principal):
    from apps.live_control_server.services.tagged_document_context import tagged_document_candidates

    related_context = {}
    documents = None
    with unit_of_work() as conn:
        if selection.include_tagged_documents:
            documents = tagged_document_candidates(conn, pin.managed_world_id, selection.entity_id)
        if selection.include_depictions:
            from application_state.graph_depictions import GraphDepictionTarget, list_graph_depictions
            from application_state.map_publication import map_evidence_links
            from apps.live_control_server.services.hosted_native_graph_access import hosted_world_media_owner

            target = GraphDepictionTarget(pin.managed_world_id, pin.native_world_id, pin.binding_version, selection.entity_id)
            owner = hosted_world_media_owner(pin.managed_world_id) if principal.auth_method == "hosted_owner" else principal.subject
            depictions = list_graph_depictions(target, media_owner=owner, connection=conn)
            related_context["depictions"] = jsonable_encoder(depictions)
            if depictions:
                regions = {region["region_id"] for depiction in depictions for region in depiction.visual_regions or []}
                related_context["map_evidence_regions"] = {
                    evidence: region for evidence, region in map_evidence_links(target, connection=conn).items() if region in regions
                } if regions else {}
    if documents is not None:
        related_context["tagged_documents"] = list(documents)
    return related_context


def _reviewed_events(pin, principal, listing, admitted):
    """Return only IDs with all three independent Core witnesses."""
    if principal.auth_method == "hosted_guest":
        return []
    allowed = set(listing.admitted_assertion_ids)
    visible = [
        a for a in admitted
        if a.assertion_id in allowed
        and a.metadata.claim_mode == "dungeonbuddy.claim:observed_event"
    ]
    if not any(a.predicate == "dnd5e:associated_with" for a in visible):
        return []
    from application_state.content.pages import page_read_snapshot
    from application_state.ingest.role_publication import reviewed_events

    with page_read_snapshot() as conn:
        return reviewed_events(
            conn, pin.managed_world_id, pin.native_world_id, pin.binding_version, visible,
        )


def _event_term(profile, term):
    return term == "dnd5e:event" or (
        profile.profile_revision in {"1", "2", "3", "4"} and term == "dungeonbuddy:event"
    )


def inspect(
    request, principal, *, include_source_span=False, source_classification=None,
    _reuse_revision=False,
):
    selection = request.selection
    if selection.kind == "source":
        from .native_graph_record_assertion import open_pinned_support

        pin = request.scope
        bound = _checked_binding(pin, principal)
        with open_pinned_support(
            bound, pin, principal, selection.assertion_id,
            parsed_cache=_shared_parsed_cache if _reuse_revision else None,
        ) as (result, access):
            return _source_response(
                bound, pin, selection, result, access, include_source_span, source_classification,
            )
    if selection.kind == "chronology":
        bound, pin, listing, admitted, profile = presentation_records(
            request.scope, principal, reuse_graph_proof=True,
        )
        event_ids = {
            row.subject_entity_id for row in admitted
            if row.predicate == "dnd5e:classification" and row.value.kind == "term_ref"
            # Historical descriptors admitted the old Event term.
            and _event_term(profile, row.value.term)
        }
        # Core always supplies a temporal scope, including unknown and timeless.
        # Preserve all admitted Event claims, including order without a timestamp.
        assertions = [_wire_assertion(row) for row in admitted if row.subject_entity_id in event_ids]
        return _response(
            bound, pin, schema="dmb_native_graph_chronology_v1",
            reviewed_event_groups=_reviewed_events(pin, principal, listing, admitted),
            assertions=assertions,
            completeness=jsonable_encoder(listing.completeness),
        )
    if selection.kind == "neighborhood":
        from graph_memory.retrieval.models import WorldGraphRetrievalBounds
        from .native_graph_record_neighborhood import resolve_neighborhood

        pin = request.scope
        bound = _checked_binding(pin, principal)
        rows = resolve_neighborhood(
            bound, pin, principal, selection.seed_node_ids, selection.max_depth,
            WorldGraphRetrievalBounds(
                maxNodes=selection.max_nodes,
                maxRelationships=selection.max_relationships,
            ),
            include_attributes=False, reuse_revision=_reuse_revision,
        )
        return _response(
            bound, pin, schema="dmb_native_graph_neighborhood_v1",
            node_ids=rows.bounded.node_ids,
            nodes=[node.model_dump(mode="json", by_alias=True) for node in rows.nodes],
            missing_seed_node_ids=rows.result.missing_seed_entity_ids,
            relationships=[edge.model_dump(mode="json", by_alias=True) for edge in rows.edges],
            nodes_truncated=rows.bounded.nodes_truncated,
            relationships_truncated=rows.bounded.relationships_truncated,
        )
    if selection.kind == "entity":
        from .native_graph_record_assertion import read_pinned_entity

        pin = request.scope
        bound = _checked_binding(pin, principal)
        if not isinstance(pin, InspectionPin):
            head = native.read_repository().get_head(bound["native_world_id"])
            if head is None:
                raise InspectionUnavailable("native_inspection_head_unavailable")
            pin = InspectionPin(
                **request.scope.model_dump(), native_world_id=bound["native_world_id"],
                binding_version=bound["binding_version"], revision_id=head.head_revision_id,
            )
        result = read_pinned_entity(
            bound, pin, principal, selection.entity_id, complete=True, parsed_cache=_shared_parsed_cache,
        )
        # Catalog membership requires an admitted subject or incoming relationship.
        if not result.assertions or not result.found or result.entity is None:
            raise InspectionUnavailable("native_inspection_entity_unavailable")
        related_context = {}
        if (selection.include_tagged_documents or selection.include_depictions) and principal.auth_method != "hosted_guest":
            # Historical Graph evidence remains inspectable. Current documents
            # only belong on the current Graph, where this object is admitted.
            head = native.read_repository().get_head(pin.native_world_id)
            if head is not None and head.head_revision_id == pin.revision_id:
                related_context = _current_entity_context(pin, selection, principal)
        entity = native.encode_native_record(result)
        for assertion in entity["assertions"]:
            assertion["metadata"].pop("evidence_groups", None)
        return _response(
            bound,
            pin,
            schema="dmb_native_graph_entity_v1",
            entity=entity,
            **related_context,
        )
    raise InspectionUnavailable("native_inspection_selection_unavailable")


def _source_response(bound, pin, selection, result, access, include_source_span, source_classification):
    if not any(
        e.evidence_ref_id == selection.evidence_ref_id and e.evidence_role == "support"
        for e in result.evidence
    ):
        raise InspectionUnavailable("native_inspection_evidence_unavailable")
    evidence = access.parsed.get_evidence(selection.evidence_ref_id)
    if source_classification is not None:
        sources = list_admitted_native_text_sources(
            access, evidence_ref_ids=(selection.evidence_ref_id,),
        )
        if not sources.complete or not any(
            row.source_artifact.source_classification == source_classification
            and selection.evidence_ref_id in row.evidence_ref_ids
            for row in sources.sources
        ):
            raise InspectionUnavailable("native_inspection_source_unavailable")
    if evidence is not None and evidence.evidence_ref_id.startswith("pdf-region:"):
        try:
            region, image = render_admitted_pdf_evidence(
                evidence, space_id=pin.native_world_id, load=_repository().get_native_pdf_source,
            )
        except ValueError as exc:
            raise InspectionUnavailable("native_inspection_source_unavailable") from exc
        return _response(
            bound, pin, schema="dmb_native_graph_pdf_region_v1",
            evidence_ref_id=evidence.evidence_ref_id,
            region=region.model_dump(mode="json"),
            png_base64=b64encode(image).decode("ascii"),
        )
    try:
        excerpts = read_admitted_record_excerpts(
            access, (selection.evidence_ref_id,), max_bytes=MAX_NATIVE_TEXT_BYTES,
        )
    except PersistenceIntegrityError as exc:
        raise NativeTextSourceAccessIntegrityError("record source verification failed") from exc
    if excerpts is None:
        opened = open_admitted_native_text(access, selection.evidence_ref_id)
        if opened.status != "available":
            raise InspectionUnavailable("native_inspection_source_unavailable")
        span = opened.model_dump(mode="json", exclude={"body_text"})
        span["text"] = opened.body_text.encode("utf-8")[
            opened.span_start_byte : opened.span_end_byte
        ].decode("utf-8")
    else:
        excerpt = excerpts.get(selection.evidence_ref_id)
        if excerpt is None:
            raise InspectionUnavailable("native_inspection_source_unavailable")
        span = {
            "schema_version": "dm_native_source_access_v1",
            "status": "available",
            "evidence_ref_id": excerpt.proof.evidence_ref_id,
            "source_artifact_id": excerpt.source_artifact_id,
            "source_revision_id": excerpt.proof.source_revision_id,
            "body_sha256": excerpt.body_sha256,
            "span_start_byte": excerpt.proof.start_byte,
            "span_end_byte": excerpt.proof.end_byte,
            "span_sha256": excerpt.proof.slice_sha256,
            "source_authority_epoch": excerpt.source_authority_epoch,
            "text": excerpt.text,
        }
    if include_source_span:
        span["source_span_ref_id"] = evidence.source_span_ref_id
    return _response(bound, pin, schema="dmb_native_graph_source_v1", source=span)


def statblock_pdf_support(reference, regions, principal, *, expected_source_epoch=None):
    """Resolve exact stored passages for reviewed regions through admitted assertions."""
    scope = InspectionPin(
        managed_world_id=reference.managed_world_id,
        native_world_id=reference.native_world_id,
        binding_version=reference.binding_version,
        revision_id=reference.graph_revision,
    )
    bound, read, access, pin, _ = _pinned(scope, principal)
    opened_epoch = access.source_view.epoch
    if expected_source_epoch is not None and opened_epoch != expected_source_epoch:
        raise InspectionUnavailable("statblock_pdf_source_epoch_changed")
    entity = EntityReadService().get_complete_entity(read, reference.node_id)
    if not entity.found or entity.completeness.status != "complete":
        if expected_source_epoch is not None:
            raise InspectionUnavailable("statblock_pdf_review_incomplete")
        return _response(bound, pin, support=[])
    reviewed_ids = {pdf_region_text_evidence_id(pin.native_world_id, region) for region in regions}
    support = {}
    evidence = EvidenceReadService()
    for assertion in entity.assertions:
        if len(support) == len(reviewed_ids):
            break
        if assertion.subject_entity_id != reference.node_id:
            continue
        result = evidence.get_assertion_evidence(read, assertion.assertion_id)
        if not result.available or result.completeness.status != "complete":
            continue
        for item in result.evidence:
            ref_id = item.evidence_ref_id
            if item.evidence_role != "support" or ref_id not in reviewed_ids or ref_id in support:
                continue
            opened = open_admitted_native_text(access, ref_id)
            if opened.status != "available":
                continue
            text = opened.body_text.encode("utf-8")[
                opened.span_start_byte : opened.span_end_byte
            ].decode("utf-8")
            if not text.strip():
                continue
            support[ref_id] = {
                "assertion_id": assertion.assertion_id,
                "evidence_ref_id": ref_id,
                "text": text,
            }
    if support and _repository().open_native_source_view(pin.native_world_id).epoch != opened_epoch:
        raise InspectionUnavailable("statblock_pdf_source_epoch_changed")
    if expected_source_epoch is not None and support.keys() != reviewed_ids:
        raise InspectionUnavailable("statblock_pdf_review_incomplete")
    return _response(bound, pin, support=list(support.values()))


def complete_object(body: NativeCompleteObjectRead, principal):
    scope, request = body.scope, body.request
    if request.admissibility != principal.role:
        raise InspectionUnavailable("native_complete_object_scope_mismatch")
    if scope is not None and (
        request.world_id != scope.managed_world_id
        or request.scope_mode != scope.scope_mode
        or (scope.campaign_id is not None and request.campaign_id != scope.campaign_id)
        or request.revision_pin != scope.revision_id
    ):
        raise InspectionUnavailable("native_complete_object_scope_mismatch")
    require_native_graph_gm(principal)
    bound = native.binding(request.world_id)
    space = bound["native_world_id"]
    version = bound["binding_version"]
    if scope is not None and (scope.native_world_id, scope.binding_version) != (space, version):
        raise InspectionUnavailable("native_inspection_binding_changed")
    repo = native.read_repository()
    head = repo.get_head(space)
    if head is None:
        raise InspectionUnavailable("native_inspection_head_unavailable")
    pin = scope or InspectionPin(
        managed_world_id=request.world_id,
        native_world_id=space,
        binding_version=version,
        revision_id=request.revision_pin or head.head_revision_id,
        scope_mode=request.scope_mode,
        campaign_id=request.campaign_id if request.scope_mode == "campaign" else None,
    )

    from .native_graph_record_assertion import open_pinned_object

    identity = DungeonBuddyVNextReadIdentity(
        space_id=pin.native_world_id,
        revision_id=pin.revision_id,
        head_revision_id=head.head_revision_id,
        is_head=pin.revision_id == head.head_revision_id,
    )
    request = request.model_copy(update={"world_id": pin.native_world_id})
    projection_input = complete_object_projection_input(request, identity)
    with open_pinned_object(
        repo, bound, pin, principal, request.node_id, projection_input
    ) as selected:
        if selected is not None:
            result = render_complete_world_object(
                request=request,
                read_identity=identity,
                complete=selected.complete,
                related_results={row.identity.entity_id: row for row in selected.related},
                source_reader=selected.support.source_view,
                allow_multiple_display_values=True,
            )
            return _complete_response(bound, pin, request, selected.support, result)

    def resolve_domain(domain_ref, profile_ref):
        domain, _ = native.resolve_dungeonbuddy_descriptors(
            domain_ref=domain_ref, profile_ref=profile_ref,
        )
        return domain

    access = open_native_text_source_access_context(
        repository=repo, space_id=pin.native_world_id, revision_id=pin.revision_id,
        domain_contract=resolve_domain, audience_labels=(native.GM_LABEL, native.PLAYER_LABEL),
        parsed_cache=_shared_parsed_cache,
    )
    result = project_complete_world_object_vnext(
        parsed_revision=access.parsed,
        source_reader=access.source_view,
        request=request,
        allow_multiple_display_values=True,
        read_identity=identity,
    )
    return _complete_response(bound, pin, request, access, result)


def _complete_response(bound, pin, request, access, result):
    from apps.live_control_server.models.world_graph_object_projection import (
        object_projection_semantic_fingerprint,
    )

    for binding in result.source_bindings:
        if binding.provenance_status != "span_unresolvable":
            continue
        opened = open_admitted_native_text(access, binding.evidence_ref_id)
        if opened.status != "available":
            continue
        binding.excerpt = opened.body_text.encode("utf-8")[
            opened.span_start_byte : opened.span_end_byte
        ].decode("utf-8")
        binding.provenance_status = "excerpt_ready"
        result.telemetry.excerpt_count += 1
    if result.telemetry.excerpt_count:
        from apps.live_control_server.services.world_graph_object_projection import (
            hydrate_adjacency_excerpts,
        )

        bindings_by_evidence = {
            binding.evidence_ref_id: binding for binding in result.source_bindings
        }
        result.node = hydrate_adjacency_excerpts(
            result.node, bindings_by_evidence=bindings_by_evidence
        )
        result.related_nodes = [
            hydrate_adjacency_excerpts(node, bindings_by_evidence=bindings_by_evidence)
            for node in result.related_nodes
        ]
        result.semantic_fingerprint = object_projection_semantic_fingerprint(
            revision_id=pin.revision_id,
            node_id=request.node_id,
            admissibility=request.admissibility,
            assertions=result.assertions,
            relationships=result.relationships,
            related_node_ids=[node.node_id for node in result.related_nodes],
            source_bindings=result.source_bindings,
        )
    if native.binding(pin.managed_world_id) != bound:
        raise InspectionUnavailable("native_inspection_binding_changed")
    return result.model_dump(mode="json", by_alias=True)


def open_neighborhood_anchor(request, principal, *, include_receipt=False, authority=None):
    from graph_memory.retrieval.models import WorldGraphSourceAnchorReadResult
    from apps.live_control_server.integrations.dungeonmind.vnext_neighborhood import native_anchor_selection
    from apps.live_control_server.models.native_graph_inspection import InspectionRead

    require_native_graph_gm(principal)
    managed_world_id = authority.managed_world_id if authority is not None else request.world_id
    bound = native.binding(managed_world_id)
    if authority is not None and (
        request.world_id != authority.native_world_id
        or bound["native_world_id"] != authority.native_world_id
        or bound["binding_version"] != authority.binding_version
        or request.revision_pin != authority.graph_revision
    ):
        raise InspectionUnavailable("native_inspection_binding_changed")
    from apps.live_control_server.integrations.dungeonmind.world_graph_reads import ResolvedSourceAnchorReadV2

    result = WorldGraphSourceAnchorReadResult(outcome="empty", anchor_id=request.anchor_id)
    empty = ResolvedSourceAnchorReadV2(result, None, None, None, None, None, None, None, None) if include_receipt else result
    if request.revision_pin is None:
        return empty
    try:
        assertion_id, evidence_ref_id = native_anchor_selection(request.anchor_id)
    except ValueError:
        return empty
    if request.admissibility != principal.role:
        return empty
    pin = InspectionPin(
        managed_world_id=managed_world_id,
        native_world_id=bound["native_world_id"],
        binding_version=bound["binding_version"],
        revision_id=request.revision_pin,
        scope_mode=request.scope_mode,
        campaign_id=request.campaign_id if request.scope_mode == "campaign" else None,
    )
    try:
        packet = inspect(InspectionRead(
            scope=pin,
            selection={"kind": "source", "assertion_id": assertion_id, "evidence_ref_id": evidence_ref_id},
        ), principal, include_source_span=include_receipt, _reuse_revision=True)
    except KnowledgeReadContextIntegrityError:
        if native.read_repository().get_revision(pin.native_world_id, pin.revision_id) is None:
            return empty
        raise
    source = packet.get("source")
    if source is None or native.binding(managed_world_id) != bound:
        return empty
    excerpt = source["text"]
    result = WorldGraphSourceAnchorReadResult(
        outcome="enough", anchor_id=request.anchor_id, evidence_ref_id=evidence_ref_id,
        source_artifact_id=source["source_artifact_id"], locator_kind="source_span",
        media_type="text/plain", content=excerpt[:request.max_chars],
        content_sha256=source["body_sha256"], truncated=len(excerpt) > request.max_chars,
    )
    if not include_receipt:
        return result
    from graph_memory.retrieval.models import WorldGraphRetrievalSnapshot

    span = source["source_span_ref_id"]
    head = native.read_repository().get_head(pin.native_world_id)
    if head is None:
        return empty
    result = result.model_copy(update={
        "source_span_ref_id": span,
        "snapshot": WorldGraphRetrievalSnapshot(
            world_id=request.world_id, campaign_id=request.campaign_id,
            revision_id=pin.revision_id, head_revision_id=head.head_revision_id,
            is_head=pin.revision_id == head.head_revision_id, focus=request.focus.model_dump(), admissibility=request.admissibility,
            scope_mode=request.scope_mode,
        ),
    })
    return ResolvedSourceAnchorReadV2(
        result, source["source_revision_id"], source["body_sha256"], evidence_ref_id,
        source["source_artifact_id"], span, "source_span", span, pin.revision_id,
    )


class _ParsedRevisionPool(NativeParsedRevisionCache):
    """Keep two parsed revisions, with Core's full-content check per slot."""

    def __init__(self, cache_factory=NativeParsedRevisionCache) -> None:
        self._cache_factory = cache_factory
        self._lock = Lock()
        self._entries = OrderedDict()

    def _parse_using(self, stored, load):
        revision = stored.revision
        key = (revision.space_id, revision.revision_id)
        with self._lock:
            cache = self._entries.get(key)
            if cache is None:
                cache = self._cache_factory()
                self._entries[key] = cache
                if len(self._entries) > 2:
                    self._entries.popitem(last=False)
            self._entries.move_to_end(key)
        return cache._parse_using(stored, load)


_shared_parsed_cache = _ParsedRevisionPool()
_shared_overview_cache = _ParsedRevisionPool(NativeGraphOverviewCache)


def _shared_retrieval_pin(request, principal):
    require_native_graph_gm(principal)
    if request.admissibility != principal.role:
        raise InspectionUnavailable("native_neighborhood_scope_mismatch")
    bound = native.binding(request.world_id)
    head = native.read_repository().get_head(bound["native_world_id"])
    if head is None:
        raise InspectionUnavailable("native_inspection_head_unavailable")
    pin = InspectionPin(
        managed_world_id=request.world_id,
        native_world_id=bound["native_world_id"],
        binding_version=bound["binding_version"],
        revision_id=request.revision_pin or head.head_revision_id,
        scope_mode=request.scope_mode,
        campaign_id=request.campaign_id if request.scope_mode == "campaign" else None,
    )
    return bound, head, pin


def shared_exact_object(request, principal):
    from graph_memory.retrieval.models import WorldGraphNeighborhoodRequest

    neighborhood = WorldGraphNeighborhoodRequest(
        schema="dmb_world_graph_neighborhood_request_v1",
        seedNodeIds=[request.node_id],
        maxDepth=1,
        **request.model_dump(by_alias=True, exclude={"schema_", "node_id"}),
    )
    return shared_neighborhood(neighborhood, principal, object_id=request.node_id)


def shared_neighborhood(request, principal, *, object_id=None):
    bound, head, pin = _shared_retrieval_pin(request, principal)
    if object_id is None:
        from .native_graph_record_neighborhood import resolve_neighborhood

        rows = resolve_neighborhood(
            bound, pin, principal, request.seed_node_ids, request.max_depth,
            request.bounds, include_attributes=True, reuse_revision=True,
        )
        return _shared_retrieval_projection(
            request, bound, head, pin, None, neighborhood=rows,
        )
    from .native_graph_record_assertion import open_compact_object

    with open_compact_object(bound, pin, principal, object_id) as compact:
        if compact is not None:
            return _shared_retrieval_projection(
                request, bound, head, pin, None, object_id=object_id, compact=compact,
            )
    _, read, _, _, _ = _pinned(
        pin, principal, reuse_revision=True,
    )
    return _shared_retrieval_projection(request, bound, head, pin, read, object_id=object_id)


def _search_subjects(read, entity_ids):
    return {
        entity.identity.entity_id: entity
        for entity in EntityReadService().get_entities(read, tuple(entity_ids))
    }


def _selected_supporters(selected_entities):
    """Index admitted support by both subject and evidence reference."""
    supporters = {}
    for entity_id, selected in selected_entities.items():
        eligible = {ref.evidence_ref_id for ref in selected.evidence
                    if ref.evidence_role == "support" and ref.source_span_ref_id}
        if not eligible:
            continue
        for assertion in selected.assertions:
            for evidence_id in assertion.metadata.evidence_ref_ids:
                if evidence_id in eligible:
                    supporters.setdefault((entity_id, evidence_id), set()).add(assertion.assertion_id)
    return supporters


def _shared_retrieval_projection(
    request, bound, head, pin, read, *, object_id=None, search_entities=None, compact=None, neighborhood=None,
):
    from graph_memory.retrieval.models import (
        WorldGraphRetrievalCoverage, WorldGraphRetrievalResult,
        WorldGraphRetrievalSnapshot, WorldGraphSourceAnchor,
    )
    from apps.live_control_server.integrations.dungeonmind.vnext_neighborhood import (
        map_relationships_from_sources, native_anchor_id,
    )
    attributes = []
    selected_entities = {}
    if search_entities is not None:
        from types import SimpleNamespace
        from dungeonmind.application.vnext.records import ParsedEntityRefValue
        from apps.live_control_server.integrations.dungeonmind.vnext_neighborhood import BoundedNeighborhood

        complete = search_entities.values()
        edges = {
            row.assertion_id: row
            for item in complete for row in item.assertions
            if isinstance(row.value, ParsedEntityRefValue)
        }
        cap = request.bounds.max_relationships
        bounded = BoundedNeighborhood(
            tuple(search_entities), tuple(edges[key] for key in sorted(edges)[:cap]),
            False, len(edges) > cap,
        )
        result = SimpleNamespace(
            evidence=[row for item in complete for row in item.evidence],
            source_artifacts=[row for item in complete for row in item.source_artifacts],
            missing_seed_entity_ids=(),
        )
        from apps.live_control_server.integrations.dungeonmind.vnext_neighborhood import map_entity_result

        selected_entities = read.subjects
        nodes = [
            map_entity_result(entity, entity_id, attributes=attributes, allow_multiple=True)
            for entity_id, entity in selected_entities.items()
        ]
    elif object_id is not None:
        from apps.live_control_server.integrations.dungeonmind.vnext_neighborhood import BoundedNeighborhood, map_entity_result
        from dungeonmind.application.vnext.records import ParsedEntityRefValue

        result = (
            compact.complete if compact is not None
            else EntityReadService().get_complete_entity(read, object_id)
        )
        relationships = sorted(
            (row for row in result.assertions if isinstance(row.value, ParsedEntityRefValue)),
            key=lambda row: row.assertion_id,
        )
        # Existence alone does not grant visibility. An admitted incoming
        # link establishes presence without giving the target its evidence.
        visible = result.found and bool(result.assertions)
        cap = request.bounds.max_relationships
        bounded = BoundedNeighborhood(
            node_ids=(object_id,) if visible else (),
            edges=tuple(relationships[:cap]),
            nodes_truncated=False,
            relationships_truncated=len(relationships) > cap,
        )
        selected = None
        if visible:
            selected = (
                compact.subject if compact is not None
                else EntityReadService().get_entity(read, object_id)
            )
        nodes = [map_entity_result(
            selected, object_id, attributes=attributes, allow_multiple=True,
        )] if selected else []
        if selected is not None:
            selected_entities[object_id] = selected
    elif neighborhood is not None:
        result, bounded = neighborhood.result, neighborhood.bounded
        nodes, edges, attributes = neighborhood.nodes, neighborhood.edges, neighborhood.attributes
    else:
        raise InspectionUnavailable("native_inspection_neighborhood_unavailable")
    if neighborhood is None:
        sources = compact.support.source_view if compact is not None else read.source_reader
        edges = map_relationships_from_sources(sources, result, bounded)
    evidence = {row.evidence_ref_id: row for row in result.evidence}
    artifacts = {row.source_artifact_id: row for row in result.source_artifacts}
    from apps.live_control_server.integrations.dungeonmind.vnext_complete_object import _source_domain

    supporting_edges = {}
    for edge in edges:
        for evidence_id in edge.evidence_ref_ids:
            ref = evidence[evidence_id]
            if ref.evidence_role == "support" and ref.source_span_ref_id:
                supporting_edges.setdefault(evidence_id, []).append(edge)

    anchors = []
    for evidence_id, supporters in sorted(supporting_edges.items()):
        ref = evidence[evidence_id]
        artifact = artifacts[ref.source_artifact_id]
        assertion_ids = sorted({edge.edge_id for edge in supporters})
        object_ids = sorted({
            node_id for edge in supporters
            for node_id in (edge.source_node_id, edge.target_node_id)
        })
        anchors.append(WorldGraphSourceAnchor(
            anchor_id=native_anchor_id(assertion_ids[0], evidence_id),
            revision_id=pin.revision_id,
            evidence_ref_id=evidence_id,
            source_artifact_id=ref.source_artifact_id,
            source_domain=_source_domain(artifact.source_classification),
            source_span_ref_id=ref.source_span_ref_id,
            supporting_graph_object_ids=object_ids,
            supporting_assertion_ids=assertion_ids,
            readable=ref.can_open_source, locator_kind="source_span",
        ))
    by_id = {anchor.evidence_ref_id: anchor for anchor in anchors}
    selected_supporters = _selected_supporters(selected_entities)
    for entity_id, selected in selected_entities.items():
        selected_sources = {source.source_artifact_id: source for source in selected.source_artifacts}
        for ref in selected.evidence:
            if ref.evidence_role != "support" or not ref.source_span_ref_id:
                continue
            supporters = selected_supporters.get((entity_id, ref.evidence_ref_id))
            if not supporters:
                continue
            existing = by_id.get(ref.evidence_ref_id)
            if existing is not None:
                existing.supporting_assertion_ids = sorted(supporters.union(existing.supporting_assertion_ids))
                existing.supporting_graph_object_ids = sorted({entity_id, *existing.supporting_graph_object_ids})
                continue
            by_id[ref.evidence_ref_id] = WorldGraphSourceAnchor(
                anchor_id=native_anchor_id(min(supporters), ref.evidence_ref_id),
                revision_id=pin.revision_id,
                evidence_ref_id=ref.evidence_ref_id,
                source_artifact_id=ref.source_artifact_id,
                source_domain=_source_domain(selected_sources[ref.source_artifact_id].source_classification),
                source_span_ref_id=ref.source_span_ref_id,
                supporting_graph_object_ids=[entity_id],
                supporting_assertion_ids=sorted(supporters),
                readable=ref.can_open_source, locator_kind="source_span",
            )
    anchors = [by_id[key] for key in sorted(by_id)]
    _response(bound, pin)
    truncated = [
        field for field in ("nodes", "relationships") if getattr(bounded, f"{field}_truncated")
    ]
    if len(anchors) > request.bounds.max_source_anchors:
        truncated.append("source_anchors")
    attributes.sort(key=lambda row: row.assertion_id)
    if len(attributes) > request.bounds.max_attributes:
        truncated.append("attributes")
    missing = [] if object_id is not None else list(result.missing_seed_entity_ids)
    if search_entities is not None:
        operation = "search"
        request_summary = {"query_text": request.query_text, "seed_node_ids": request.seed_node_ids}
    elif object_id is not None:
        operation = "object"
        request_summary = {"node_id": object_id}
    else:
        operation = "neighborhood"
        request_summary = {"seed_node_ids": list(request.seed_node_ids), "max_depth": request.max_depth}
    return WorldGraphRetrievalResult(
        operation=operation,
        requested_node_id=object_id,
        resolved_node_id=object_id if nodes else None,
        outcome="partial" if truncated or missing else "enough" if nodes else "empty",
        snapshot=WorldGraphRetrievalSnapshot(
            world_id=request.world_id, campaign_id=request.campaign_id,
            revision_id=pin.revision_id, head_revision_id=head.head_revision_id,
            is_head=pin.revision_id == head.head_revision_id,
            focus=request.focus.to_projection_focus(), admissibility=request.admissibility,
            scope_mode=request.scope_mode,
        ),
        request_summary=request_summary,
        nodes=nodes, relationships=edges,
        attributes=attributes[:request.bounds.max_attributes],
        source_anchors=anchors[:request.bounds.max_source_anchors],
        coverage=WorldGraphRetrievalCoverage(
            requested_seed_node_ids=request.seed_node_ids,
            missing_seed_node_ids=missing, truncated_fields=truncated,
        ),
    )


def shared_evidence(request, principal):
    from dungeonmind.application.vnext.records import ParsedEntityRefValue
    from graph_memory.retrieval.models import (
        WorldGraphRetrievalAttribute,
        WorldGraphRetrievalCoverage,
        WorldGraphRetrievalResult,
        WorldGraphRetrievalSnapshot,
        WorldGraphSourceAnchor,
    )
    from apps.live_control_server.integrations.dungeonmind.vnext_complete_object import (
        _map_assertion,
        _source_domain,
    )
    from apps.live_control_server.integrations.dungeonmind.vnext_neighborhood import (
        BoundedNeighborhood,
        map_entity_result,
        map_relationships_from_sources,
        native_anchor_id,
    )

    bound, head, pin = _shared_retrieval_pin(request, principal)
    target = request.target
    nodes, relationships, attributes = [], [], []
    supporters = {}
    if target.kind == "node":
        from .native_graph_record_assertion import read_pinned_entity

        result = read_pinned_entity(
            bound, pin, principal, target.id, complete=False, parsed_cache=_shared_parsed_cache,
        )
        object_ids = [target.id]
        # Membership requires an admitted claim. Incoming-only endpoints remain
        # visible, but their neighbors' evidence does not belong in this packet.
        visible = result.found and bool(result.assertions)
        if result.found and not visible:
            touching = read_pinned_entity(
                bound, pin, principal, target.id, complete=True, parsed_cache=_shared_parsed_cache,
            )
            visible = touching.found and bool(touching.assertions)
        if visible:
            nodes.append(map_entity_result(result, target.id))
            for assertion in result.assertions:
                for ref_id in assertion.metadata.evidence_ref_ids:
                    supporters.setdefault(ref_id, set()).add(assertion.assertion_id)
    else:
        from .native_graph_record_assertion import open_pinned_support

        with open_pinned_support(
            bound, pin, principal, target.id, parsed_cache=_shared_parsed_cache, allow_empty=True,
        ) as (result, access):
            assertion = result.assertion
            object_ids = []
            if result.available and assertion is not None:
                is_relationship = isinstance(assertion.value, ParsedEntityRefValue)
                if is_relationship == (target.kind == "relationship"):
                    object_ids = [assertion.subject_entity_id]
                    evidence = {row.evidence_ref_id: row for row in result.evidence}
                    if is_relationship:
                        relationships = map_relationships_from_sources(
                            access.source_view, result, BoundedNeighborhood((), (assertion,), False, False)
                        )
                        object_ids = sorted({relationships[0].source_node_id, relationships[0].target_node_id})
                    else:
                        view = _map_assertion(assertion, evidence_by_id=evidence)
                        attributes.append(WorldGraphRetrievalAttribute(
                            **view.model_dump(include=set(WorldGraphRetrievalAttribute.model_fields))
                        ))
                    supporters = {ref_id: {target.id} for ref_id in evidence}

    sources = {row.source_artifact_id: row for row in result.source_artifacts}
    anchors = []
    for ref in result.evidence:
        assertion_ids = sorted(supporters.get(ref.evidence_ref_id, ()))
        if not assertion_ids or ref.evidence_role != "support" or not ref.source_span_ref_id:
            continue
        anchors.append(WorldGraphSourceAnchor(
            anchor_id=native_anchor_id(assertion_ids[0], ref.evidence_ref_id),
            revision_id=pin.revision_id,
            evidence_ref_id=ref.evidence_ref_id,
            source_artifact_id=ref.source_artifact_id,
            source_domain=_source_domain(sources[ref.source_artifact_id].source_classification),
            source_span_ref_id=ref.source_span_ref_id,
            supporting_graph_object_ids=object_ids,
            supporting_assertion_ids=assertion_ids,
            readable=ref.can_open_source,
            locator_kind="source_span",
        ))
    _response(bound, pin)
    cap = request.bounds.max_source_anchors
    truncated = len(anchors) > cap
    return WorldGraphRetrievalResult(
        operation="evidence",
        outcome="partial" if truncated else "enough" if supporters else "empty",
        snapshot=WorldGraphRetrievalSnapshot(
            world_id=request.world_id, campaign_id=request.campaign_id,
            revision_id=pin.revision_id, head_revision_id=head.head_revision_id,
            is_head=pin.revision_id == head.head_revision_id,
            focus=request.focus.to_projection_focus(), admissibility=request.admissibility,
            scope_mode=request.scope_mode,
        ),
        request_summary={"target_kind": target.kind, "target_id": target.id},
        nodes=nodes, relationships=relationships, attributes=attributes,
        source_anchors=anchors[:cap],
        coverage=WorldGraphRetrievalCoverage(
            truncated_fields=["source_anchors"] if truncated else [],
        ),
    )


def _reviewed_search_matches(hits, result, evidence_by_id, space, repository, *, publication_revision=None):
    from hashlib import sha256

    from graph_memory.retrieval.models import WorldGraphNativeReviewedSourceObservationMatch
    from dungeonmind.application.vnext.prospective import get_prospective_publication
    from graph_memory.vnext.domain_runtime import (
        CAMPAIGN_SCOPE_AXIS, DUNGEONBUDDY_OBSERVATION_PREDICATE, PLAYER_LABEL,
    )

    nodes = {node.node_id: node for node in result.nodes}
    publications = {}
    first_readable = None
    matches = []
    for hit in hits:
        node = nodes.get(hit.entity.entity_id)
        if node is None:
            continue
        for assertion in hit.admitted_match_assertions:
            if assertion.predicate != DUNGEONBUDDY_OBSERVATION_PREDICATE:
                continue
            row = native.assertion_contract(assertion).model_dump(mode="json")
            text = row["value"].get("value")
            metadata = row["metadata"]
            ids = [item["payload"].get("reviewed_observation_publication_id")
                   for item in metadata["domain_metadata"]
                   if item["schema"] == "dungeonbuddy.domain_metadata:world_context_v1"
                   and isinstance(item["payload"], dict)]
            if not isinstance(text, str) or len(ids) != 1 or not isinstance(ids[0], str):
                continue
            publication_id = ids[0]
            if first_readable is None:
                first_readable = {}
                for emitted in result.source_anchors:
                    if emitted.readable:
                        for supporter in emitted.supporting_assertion_ids:
                            first_readable.setdefault(supporter, emitted)
            anchor = first_readable.get(assertion.assertion_id)
            if anchor is None:
                continue
            evidence = evidence_by_id.get(anchor.evidence_ref_id)
            if evidence is None:
                continue
            if publication_revision is not None:
                revision = publication_revision(publication_id, assertion.assertion_id)
                if revision is None:
                    continue
            else:
                if publication_id not in publications:
                    publications[publication_id] = get_prospective_publication(
                        space, publication_id, repository=repository,
                    )
                publication = publications[publication_id]
                if publication is None or not any(
                    binding.result_kind == "assertion" and binding.durable_id == assertion.assertion_id
                    for binding in publication.prospective_result.results
                ):
                    continue
                revision = publication.publication_receipt.published_revision_id
            excerpt = text[:768]
            matches.append(WorldGraphNativeReviewedSourceObservationMatch(
                assertion_id=assertion.assertion_id,
                subject_node_id=node.node_id,
                observation_kind="worldbuilding_observation",
                text_excerpt=excerpt, excerpt_start=0, excerpt_end=len(excerpt),
                text_length=len(text), text_sha256=sha256(text.encode("utf-8")).hexdigest(),
                entity_kind=node.kind,
                publication_id=publication_id,
                publication_revision_id=revision,
                source_artifact_id=evidence.source_artifact_id,
                source_revision_id=evidence.source_revision_id,
                evidence_ref_ids=[anchor.evidence_ref_id],
                campaign_scope=next((binding["value"] for binding in metadata["scope"]
                                     if binding["axis"] == CAMPAIGN_SCOPE_AXIS), None),
                visibility="player" if PLAYER_LABEL in metadata["visibility"].get("labels", ()) else "gm",
                epistemic_kind=metadata["epistemic_basis"],
                temporal_scope=metadata["temporal_scope"],
            ))
    return matches


def shared_search(request, principal, *, include_source_pins=False,
                  expected_native_world_id=None, expected_binding_version=None):
    from .native_graph_record_search import open_search

    bound, head, pin = _shared_retrieval_pin(request, principal)
    if expected_native_world_id is not None and (
        pin.native_world_id != expected_native_world_id or pin.binding_version != expected_binding_version
    ):
        raise InspectionUnavailable("native_inspection_binding_changed")
    with open_search(bound, pin, principal, request) as rows:
        result = _search_response(request, bound, head, pin, rows, include_source_pins)
        _response(bound, pin)
        return result


def _search_response(request, bound, head, pin, rows, include_source_pins):
    selection = rows.selection
    selected = list(selection.ids)
    reasons = selection.reasons
    missing = selection.missing
    seeds = list(dict.fromkeys(request.seed_node_ids))
    result = _shared_retrieval_projection(
        request, bound, head, pin, rows, search_entities=rows.complete,
    )
    truncated = list(result.coverage.truncated_fields)
    if selection.truncated:
        truncated = list(dict.fromkeys([*truncated, "nodes"]))
    evidence_by_id = rows.evidence_by_id
    observations = _reviewed_search_matches(
        selection.hits, result, evidence_by_id, pin.native_world_id,
        native.read_repository() if rows.publication_revision is None else None,
        publication_revision=rows.publication_revision,
    )
    for match in observations:
        if "reviewed_source_observation" not in reasons[match.subject_node_id]:
            reasons[match.subject_node_id].append("reviewed_source_observation")
    result = result.model_copy(update={
        "outcome": "partial" if missing or truncated else "enough" if selected else "empty",
        "matched_node_ids": selected,
        "reviewed_source_observation_matches": observations,
        "match_reasons": {entity_id: reasons[entity_id] for entity_id in selected},
        "coverage": result.coverage.model_copy(update={
            "requested_seed_node_ids": seeds,
            "missing_seed_node_ids": missing,
            "truncated_fields": truncated,
        }),
    })

    if not include_source_pins:
        return result

    from apps.live_control_server.integrations.dungeonmind.world_graph_reads import (
        ResolvedSourceAnchorMetadataV2, ResolvedWorldGraphOperationV3,
    )

    pins = []
    for anchor in result.source_anchors:
        if not anchor.readable:
            continue
        evidence = evidence_by_id.get(anchor.evidence_ref_id)
        if (evidence is None or evidence.source_artifact_id != anchor.source_artifact_id
                or not evidence.source_revision_id or anchor.revision_id != pin.revision_id):
            raise InspectionUnavailable("native_search_source_identity_mismatch")
        pins.append(ResolvedSourceAnchorMetadataV2(
            anchor_id=anchor.anchor_id, graph_revision=pin.revision_id,
            evidence_ref_id=evidence.evidence_ref_id,
            source_artifact_id=evidence.source_artifact_id,
            source_revision_id=evidence.source_revision_id,
        ))
    return ResolvedWorldGraphOperationV3(result, tuple(pins))


def plan_subject_search(request, principal):
    """Return navigation labels from the broker's pinned native read."""
    from .native_graph_record_search import navigation_subjects
    from graph_memory.retrieval.models import (
        WorldGraphRetrievalCoverage,
        WorldGraphRetrievalNode,
        WorldGraphRetrievalResult,
        WorldGraphRetrievalSnapshot,
    )
    from .native_graph_reads import _navigation_labels

    if not (request.revision_pin or "").strip() or request.seed_node_ids:
        raise ValueError("Plan subject search requires a pinned query without seeds")
    bound, head, pin = _shared_retrieval_pin(request, principal)
    hits, completeness, subjects = navigation_subjects(bound, pin, principal, request)
    limit = request.bounds.max_nodes
    retained = {hit.entity.entity_id: hit for hit in hits[:limit]}
    labels = _navigation_labels(subjects)
    nodes = [
        WorldGraphRetrievalNode(node_id=entity_id, label=labels[entity_id], kind="entity", role="match")
        for entity_id in retained
    ]
    reasons = {entity_id: list(hit.match_kinds) for entity_id, hit in retained.items()}
    _response(bound, pin)
    truncated = len(hits) > limit or completeness.status != "complete"
    return WorldGraphRetrievalResult(
        operation="search",
        outcome="partial" if truncated else "enough" if nodes else "empty",
        snapshot=WorldGraphRetrievalSnapshot(
            world_id=request.world_id, campaign_id=request.campaign_id,
            revision_id=pin.revision_id, head_revision_id=head.head_revision_id,
            is_head=pin.revision_id == head.head_revision_id,
            focus=request.focus.to_projection_focus(), admissibility=request.admissibility,
            scope_mode=request.scope_mode,
        ),
        request_summary={"query_text": request.query_text, "seed_node_ids": []},
        matched_node_ids=list(reasons), match_reasons=reasons, nodes=nodes,
        coverage=WorldGraphRetrievalCoverage(truncated_fields=["nodes"] if truncated else []),
    )
