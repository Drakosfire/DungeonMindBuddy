"""Bind a direct answer's private GM choice after ordinary completion verification."""

import logging
from uuid import UUID

from psycopg import DataError, IntegrityError
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateNotFoundError,
)

from . import creative_store as store, repository
from .creative_decisions import Adoption, Constraint, Decision, Revision, Scope, adopt, extend_constraint
from .creative_writer import FORMAT, split
from .dialogue_projection import completed_pair, dialogue_messages, prior_base
from .native_statement_input import digest
from .source_writer_output import strict_json
from .statement_access import DialogueAccess


def authorized_pair(conn, scope, turn):
    """Local proof limited to direct workspace or verified World lore discussion."""
    from .native_evidence_view import direct_selection
    from .native_execution import NativeWorldActionV1, SurfaceNativeExecutionV1

    envelope, prior, card = prior_base(turn)
    execution = getattr(prior, "graph_context_execution", None)
    if (
        envelope.world_id != scope.world
        or card is not None
        or not isinstance(execution, SurfaceNativeExecutionV1)
        or type(execution.policy.action) is not NativeWorldActionV1
        or not direct_selection(execution)
    ):
        return None
    intent = execution.policy.action.intent
    if (
        intent.authored_references
        or intent.working_text
        or intent.pending_scene
        or intent.saved_lineup
        or intent.client_work_state != "none"
        or intent.surface_id not in ("build", "workspace")
    ):
        return None
    origin = intent.origin_work
    if origin is not None:
        work = origin.work
        if (
            intent.surface_id != "build"
            or work.kind != "build"
            or origin.text_selection
            or not conn.execute(
                """
            SELECT 1 FROM content.work_object w JOIN content.page_metadata p USING (work_object_id)
            JOIN content.work_revision r ON r.work_revision_id=w.current_revision_id AND r.work_object_id=w.work_object_id
            WHERE w.work_object_id=%s AND w.world_id=%s AND w.kind='worldbuilding_source'
              AND w.status='active' AND (w.campaign_id IS NULL OR w.campaign_id=w.world_id)
              AND p.document_class='lore' AND p.recap_campaign_id IS NULL AND p.recap_session IS NULL
              AND w.object_revision=%s AND r.content_sha256=%s
        """,
                (
                    UUID(work.object_id),
                    scope.world,
                    work.expected_revision,
                    work.expected_content_sha256,
                ),
            ).fetchone()
        ):
            return None
    return completed_pair(turn)


def record(conn, turn, scope: Scope, proof):
    """Only called inside the locked completion after verifying the real provider reply."""
    try:
        with conn.transaction():
            _record(conn, turn, scope, proof)
    except (
        ValueError,
        DataError,
        IntegrityError,
        ApplicationStateConflictError,
        ApplicationStateNotFoundError,
    ):
        # Roll back only the optional memory change. Never log private selection text.
        logging.getLogger(__name__).warning(
            "Creative decision unavailable at completion"
        )


def _record(conn, turn, scope, proof):
    body = strict_json(proof.prepared_request_json)
    if body.get("text", {}).get("format", {}).get("name") != FORMAT:
        return
    messages = strict_json(body["input"][0]["content"])["dialogue_reference"]
    _, proposal = split(
        strict_json(proof.raw_output_json), messages=messages, format_name=FORMAT
    )
    if proposal is None:
        return
    access = DialogueAccess()
    pairs, _, _ = repository.opening_pairs(
        conn,
        scope.world,
        turn.conversation_id,
        before_sequence=turn.sequence,
        access=access,
    )
    if access.inputs or list(dialogue_messages(pairs)) != messages:
        return

    def authorize(scope, row):
        return authorized_pair(conn, scope, row)

    # The producer saw every pair. Do not extract from a mixed-owner thread
    # even when its chosen exchange would be eligible on its own.
    if any("turn_id" not in pair for pair in pairs):
        return
    offers = tuple(
        store.source(conn, scope, UUID(pair["turn_id"]), authorize) for pair in pairs
    )
    gm = store.source(conn, scope, turn.turn_id, authorize)
    if not all(offers) or not gm:
        return
    offer = offers[proposal.offer_exchange]
    change = proposal.change
    if isinstance(change, Adoption) and not conn.execute(
        "SELECT 1 FROM agent.creative_revision WHERE world_id=%s AND offer_id=%s",
        (scope.world, offer.turn),
    ).fetchone():
        store.save(conn, scope, adopt(offers, gm, change), authorize)
        return

    # The selected exchange can be the offer, the GM adoption or a later
    # correction. One exchange can both accept A and introduce B. Resolve
    # only an unambiguous lineage, even when one choice was withdrawn.
    lineages = conn.execute(
        """
        SELECT DISTINCT adoption_id FROM agent.creative_revision
        WHERE world_id=%s AND (offer_id=%s OR turn_id=%s)
    """,
        (scope.world, offer.turn, offer.turn),
    ).fetchall()
    if not lineages:
        if isinstance(change, Constraint):
            choice = change
        elif isinstance(change, Revision) and change.operation == "exclude":
            choice = change.replacement
        else:
            return
        store.save(conn, scope, Decision(sources=(offer, gm), choice=choice), authorize)
        return
    if len(lineages) != 1:
        return
    adoption_id = lineages[0][0]
    head = store.current(conn, scope, adoption_id, authorize)
    if head is None or offer not in head.sources:
        return
    visible = {s.turn for s in offers}
    if any(s.turn not in visible for s in head.sources):
        return
    if isinstance(change, (Adoption, Constraint)):
        pick = change.choice if isinstance(change, Adoption) else change
        change = extend_constraint(head, offer, pick)
        if change is None:
            return
    store.change(
        conn,
        scope,
        adoption_id,
        authorize,
        expected=digest(head),
        turn_id=turn.turn_id,
        revision=change,
    )
