"""World-scoped metadata discovery and exact saved-page materialization."""

import json
from hashlib import sha256
from uuid import uuid4
from application_state.agent_conversation.build_related_pages import (
    POLICY as POLICY,
    PagePointer,
    PageReference,
    SavedRecap,
    RelatedPagesSelection,
    RelatedPageRead,
    RelatedPageClaim,
    read_role,
    should_read_page,
)
from apps.live_control_server.config import (
    repo_root,
    managed_world_data_root,
)
from .workspace_document_registry import (
    list_workspace_documents,
    get_committed_page_snapshot,
)


def root():
    return managed_world_data_root(repo_root())


def _recap(record):
    # A legacy page can carry a session association without being a recap.
    # Never upgrade an ambiguous or incomplete binding based on its title.
    if record.document_class != "recap" or not record.recap_campaign_id or record.recap_session is None:
        return None
    if record.campaign_id not in (None, record.world_id, record.recap_campaign_id):
        return None
    return SavedRecap(
        document_class=record.document_class,
        campaign_id=record.recap_campaign_id,
        session=record.recap_session,
    )


def focused_recap_reference(record, content_sha256):
    """Use the same verified designation as discovery on an already checked snapshot."""
    recap = _recap(record)
    if recap is None:
        return None
    return PageReference(
        world_id=record.world_id, document_id=record.document_id,
        registry_revision=record.revision, title=record.title,
        visibility=record.visibility_state, content_sha256=content_sha256, recap=recap,
    )


def readable_page_class(record, *, plain=True):
    # Plain Build pages defer processing until requested. Their saved text
    # is authored evidence even before enrollment in a processing workflow.
    return bool(record.document_class) or (
        plain and record.document_class is None and record.require_processing_intent
    )


def discover(request):
    """Use the admitted World and exclude a primary document only where one is required."""
    world_id = request.owner_scope.world_id
    primary = request.primary_work.object_id if request.primary_work else None
    return [
        PagePointer(
            world_id=world_id,
            document_id=r.document_id,
            registry_revision=r.revision,
            title=r.title,
            visibility=r.visibility_state,
            recap=_recap(r) if getattr(request, "world_question", False) else None,
        ).model_dump(mode="json")
        for r in sorted(
            list_workspace_documents(root(), world_id=world_id, kind="worldbuilding_source"),
            key=lambda r: r.document_id,
        )
        if r.world_id == world_id
        and r.document_id != primary
        and r.status == "active"
        and r.content_status == "committed"
        and r.source_domain == "worldbuilding"
        and readable_page_class(r, plain=getattr(request, "world_question", False))
        and r.authority_state in {"draft", "reviewed", "canonical"}
        and r.visibility_state in {"internal", "player_safe"}
    ]


def discover_world_pages(request):
    """Inventory failure cannot stop independent reads or the reply."""
    import logging
    import psycopg
    from .workspace_document_registry import WorkspaceDocumentRegistryError

    try:
        return tuple(PagePointer.model_validate(row) for row in discover(request))
    except (WorkspaceDocumentRegistryError, psycopg.Error):
        logging.getLogger(__name__).warning("Saved World page inventory unavailable")
        return ()


def navigation_matches(request, catalog):
    """Optional metadata for an already authorized offer, once per turn."""
    import logging
    import re
    from application_state.content.pages import saved_paragraph_matches
    from application_state.errors import ApplicationStateError
    import psycopg

    def tokenize(text):
        return re.findall(r"\w+", text)

    world = request.owner_scope.world_id
    catalog = tuple(catalog)
    revisions = {p.document_id: p.registry_revision for p in catalog if p.world_id == world}
    words = {word for word in tokenize(request.message)[:96] if 3 <= len(word) <= 48}
    if len(revisions) > 128:
        return {}
    try:
        recaps = {
            p.document_id: (p.recap.campaign_id, p.recap.session)
            for p in catalog if p.world_id == world and p.recap is not None
        } if getattr(request, "world_question", False) else {}
        matches = saved_paragraph_matches(world, revisions, words, recaps=recaps) if recaps else (
            saved_paragraph_matches(world, revisions, words)
        )
    except (ApplicationStateError, psycopg.Error):
        logging.getLogger(__name__).warning("Saved paragraph navigation unavailable")
        return {}
    return {(key, revisions[key]): hits for key, hits in matches.items()}


def materialize(pointer):
    page = PagePointer.model_validate(pointer)
    snapshot = get_committed_page_snapshot(root(), str(page.document_id))
    r = snapshot.record
    if (
        r.world_id != page.world_id
        or r.document_id != str(page.document_id)
        or r.kind != "worldbuilding_source"
        or r.status != "active"
        or r.content_status != "committed"
        or r.revision != page.registry_revision
        or snapshot.loaded_revision != page.registry_revision
        or r.title != page.title
        or r.visibility_state != page.visibility
        or r.source_domain != "worldbuilding"
        or not readable_page_class(r)
        or (page.recap is not None and page.recap != _recap(r))
        or r.authority_state not in {"draft", "reviewed", "canonical"}
        or snapshot.content_sha256 != sha256(snapshot.markdown.encode()).hexdigest()
    ):
        raise ValueError(
            "The selected saved authoring page changed or is unavailable; no newer page was substituted"
        )
    return {
        **page.model_dump(mode="json"),
        "content_sha256": snapshot.content_sha256,
        "markdown": snapshot.markdown,
    }


def select_pages(driver, prepared, response):
    from .agent_turn_service import _require_fresh_execution_append
    from .build_jev_driver import canonical, digest
    from application_state.agent_conversation import types as t

    a = driver._adapter
    from application_state.agent_conversation.build_related_pages import effective_catalog
    offered = effective_catalog(a._broker_execution()) or []
    questions = json.loads(prepared.body)["questions"]
    selected = sorted(
        [
            p.document_id
            for i, p in enumerate(offered)
            if should_read_page(p, questions[f"related_page_{i}"], response.answers[f"related_page_{i}"],
                semantic=getattr(driver._pending,"host_phase",None)=="select")
        ],
        key=str,
    )
    auth = next(
        e
        for e in a._broker_execution().events
        if isinstance(e, t.ProviderAttemptAuthorizedEventV3)
        and e.provider_attempt_id == a.last_provider_attempt_id
    )
    raw = canonical(response.model_dump(mode="json"))
    event = RelatedPagesSelection(
        event_id=uuid4(),
        sequence=len(a._broker_execution().events),
        controller_attempt_id=auth.provider_attempt_id,
        controller_envelope_sha256=auth.envelope_sha256,
        controller_response_sha256=digest(response.model_dump(mode="json")),
        document_ids=selected,
    )
    a.turn = _require_fresh_execution_append(
        a.fence.append(
            "record_build_related_pages",
            "event",
            event,
            producer_proof={
                "request_json": prepared.body.decode(),
                "response_json": raw,
            },
        )
    )
    return event


def acquire_selected_pages(a):
    from .agent_turn_service import _require_fresh_execution_append
    from application_state.agent_conversation.build_related_pages import (
        effective_catalog,
        records,
    )

    offered = effective_catalog(a._broker_execution())
    if offered is None:
        return
    from application_state.agent_conversation.types import BuildReviewedActionSelectionV1
    if not offered and any(isinstance(e, BuildReviewedActionSelectionV1) for e in a._broker_execution().events):
        return
    selections = [
        e for e in a._broker_execution().events if isinstance(e, RelatedPagesSelection)
    ]
    if len(selections) != 1 or records(a._broker_execution()):
        raise ValueError("Related authoring reads require a fresh selected page wave")
    event = selections[0]
    selected = event.document_ids
    for pointer in offered:
        if pointer.document_id not in selected:
            continue
        actual = materialize(pointer)
        body = actual.pop("markdown")
        read = RelatedPageRead(
            event_id=uuid4(),
            sequence=len(a._broker_execution().events),
            read_id=uuid4(),
            selection_event_id=event.event_id,
            page=PageReference.model_validate(actual),
            markdown=body,
        )
        a.turn = _require_fresh_execution_append(
            a.fence.append(
                "record_build_related_pages",
                "event",
                read,
                materializer=lambda p=pointer: materialize(p),
            )
        )
        if a.context_capture is not None:
            a.context_capture.observe(
                {
                    "kind": "context_decision",
                    "action": "retrieved",
                    "item_ids": [
                        f"{read.page.title} · saved revision {read.page.registry_revision} · {read.read_id}"
                    ],
                    "reason_code": "question_relevance",
                    "policy_version": POLICY,
                }
            )


def open_page(service, world_id, turn_id, read_id, *, segment_index=None):
    turn = service.inspect_turn(world_id=world_id, turn_id=turn_id)
    from application_state.agent_conversation.native_completion import SurfaceNativeCompletionV1
    from application_state.agent_conversation.types import (
        Turn, BuildAuthoringCompletionV1,
        BuildDraftContextCompletionV1, BuildIntentionalResponseCompletionV1,
    )
    from application_state.agent_conversation.rules_authority_reads import (
        MixedCompletedTurnV1,
    )

    if isinstance(turn, MixedCompletedTurnV1):
        if turn.base_projection.kind != "approved":
            raise ValueError("Related authored page lacks an approved base answer")
        turn = turn.base_projection.turn
    if turn.world_id != world_id or turn.turn_id != turn_id:
        raise ValueError("Related authoring read belongs to another World or turn")
    if (
        not isinstance(turn, Turn)
        or turn.status != "completed"
        or not isinstance(turn.completion, (BuildDraftContextCompletionV1, BuildIntentionalResponseCompletionV1, SurfaceNativeCompletionV1, BuildAuthoringCompletionV1))
    ):
        raise ValueError("Related page requires its completed authored answer")
    matches = [
        s
        for s in turn.completion.answer_segments
        if isinstance(s, RelatedPageClaim) and s.read_id == read_id
    ]
    from application_state.agent_conversation.build_related_pages import citation_pages, validate_claims
    from application_state.agent_conversation.native_execution import FocusedRecapRead

    rows = [e for e in citation_pages(turn.graph_context_execution) if e.read_id == read_id]
    if any(isinstance(row, FocusedRecapRead) for row in rows):
        if segment_index is None:
            raise ValueError("Focused recap permits only a cited passage")
        validate_claims(turn.completion, turn.graph_context_execution)
    if isinstance(turn.completion, BuildAuthoringCompletionV1):
        from application_state.agent_conversation.build_authoring import proposal_result_digest
        from application_state.build_proposal.service import BuildProposalService

        completion = turn.completion
        record = BuildProposalService().get(world_id, completion.action_id)
        if (record.reservation.origin is None or record.reservation.origin.durable_turn_id != turn_id
                or proposal_result_digest(record) != completion.proposal_result_sha256):
            raise ValueError("Related page differs from its exact completed proposal")
        matches = [citation for citation in record.proposal.citations if citation.read_id == read_id]
    from application_state.agent_conversation.collaboration import ProposedConnectedPage
    proposed=getattr(turn.completion,"collaboration",None)
    review_match=isinstance(proposed,ProposedConnectedPage) and str(proposed.read_id)==str(read_id)
    if (
        not (matches or review_match)
        or len(rows) != 1
        or any(s.page != rows[0].page for s in matches)
        or rows[0].page.world_id != world_id
    ):
        raise ValueError("Related page differs from the completed answer's exact read")
    if segment_index is not None:
        if not 0 <= segment_index < len(turn.completion.answer_segments):
            raise ValueError("Related page citation segment is absent")
        claim = turn.completion.answer_segments[segment_index]
        if not isinstance(claim, RelatedPageClaim) or claim.read_id != read_id or not claim.passages:
            raise ValueError("Related page citation requires an exact recorded passage")
        markdown = rows[0].markdown.encode("utf-8")
        excerpts = []
        for passage in claim.passages:
            excerpt = markdown[passage.start_byte:passage.end_byte]
            if passage.end_byte > len(markdown) or sha256(excerpt).hexdigest() != passage.content_sha256:
                raise ValueError("Related page citation differs from the recorded passage")
            excerpts.append(excerpt.decode("utf-8"))
        return {
            "schema": "dmb_agent_related_page_passage_read_v1",
            "world_id": world_id,
            "turn_id": str(turn_id),
            "read_id": str(read_id),
            "segment_index": segment_index,
            "title": f"{claim.page.title} · saved revision {claim.page.registry_revision}",
            "passages": [passage.model_dump(mode="json") for passage in claim.passages],
            "excerpts": excerpts,
        }
    return {
        "schema": "dmb_agent_related_page_read_v1",
        "world_id": world_id,
        "turn_id": str(turn_id),
        "read_id": str(read_id),
        "page": rows[0].page.model_dump(mode="json"),
        "markdown": rows[0].markdown,
    }


class WorldPageUnavailable(Exception):
    """The selected revision could not be read. No claim or substitute is authorized."""


def acquire_plan_page(adapter, pointer, selection):
    """The current selection grants only its frozen exact saved-page read."""
    from application_state.agent_conversation.native_retrieval import current_selection
    from application_state.agent_conversation.build_related_pages import effective_catalog, plan_handle, discussion_page_read_enabled, records
    from .agent_turn_service import _require_fresh_execution_append
    current = current_selection(adapter.fence.turn)
    if (not discussion_page_read_enabled(adapter._broker_execution())
            or current != selection or current.operation != 'select_candidates'
            or plan_handle(pointer) not in current.selected_handles
            or pointer not in (effective_catalog(adapter._broker_execution()) or ())
            or any(read.page.document_id == pointer.document_id for read in records(adapter._broker_execution()))):
        raise ValueError('Saved-page acquisition requires its current native selection')
    def snapshot():
        import psycopg
        if adapter.request.world_question and adapter.authorize_saved_context(pointer.world_id) is not None:
            raise ValueError("World read authorization expired")
        try:
            return materialize(pointer)
        except (ValueError, psycopg.Error) as exc:
            if adapter.request.world_question:
                raise WorldPageUnavailable() from exc
            raise

    actual = snapshot()
    markdown = actual.pop('markdown')
    read = RelatedPageRead(event_id=uuid4(), sequence=len(adapter._broker_execution().events),
        read_id=uuid4(), selection_event_id=current.event_id,
        page=PageReference.model_validate(actual), markdown=markdown, role=read_role(pointer))
    adapter.turn = _require_fresh_execution_append(adapter.fence.append('record_build_related_pages',
        'event', read, materializer=snapshot))
    return read


def acquire_plan_pages_with_passages(adapter, pointers, selection, following_passage_handles):
    """Return only the passage grants from the acknowledged Prep batch."""
    from application_state.agent_conversation.native_reads import following_passage_grants
    from .agent_turn_service import _require_fresh_execution_append

    requests = tuple((page.document_id, uuid4(), uuid4()) for page in pointers)
    updated, fresh, failure = adapter.fence.commit('read_plan_saved_pages_with_passages',
        selection_event_id=selection.event_id, requests=requests, following_passage_handles=following_passage_handles)
    if failure is not None:
        if fresh:
            adapter.turn = updated
        # The claim owner returned a stale page. No following grants were
        # issued. World discussion may still read independent corpus evidence.
        if adapter.request.world_question:
            raise WorldPageUnavailable() from failure
        raise failure
    adapter.turn = _require_fresh_execution_append((updated, fresh))
    events = updated.graph_context_execution.events
    last = next(event for event in reversed(events) if event.event_id == requests[-1][1])
    return following_passage_grants(events, last)
