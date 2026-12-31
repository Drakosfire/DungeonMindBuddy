"""Names and bounded inspection; never activates or changes conversation history."""

from contextlib import contextmanager
from datetime import datetime
from typing import Literal
from uuid import UUID
import unicodedata
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field, field_validator
from . import statement_access
from application_state.agent_conversation.service import AgentConversationService, _turn_write
from application_state.cli import assert_connection_at_head
from application_state.unit_of_work import checked_unit_of_work, unit_of_work
from application_state.storage_observation import storage_phase
from application_state.errors import (
    ApplicationStateIntegrityError,
    ApplicationStateConflictError,
    ApplicationStateNotFoundError,
    ApplicationStateValidationError,
)


class NameChange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    title: str = Field(min_length=1, max_length=160)
    expected_revision: int = Field(ge=0)

    @field_validator("title")
    @classmethod
    def title_is_one_line(cls, value):
        value = value.strip()
        if not value or any(unicodedata.category(c) == "Cc" for c in value):
            raise ValueError("Use a nonempty single-line conversation name")
        return value


class ConversationSummary(BaseModel):
    conversation_id: UUID
    world_id: str
    title: str
    name_revision: int
    status: Literal["active", "archived", "trashed"]
    library_archived: bool
    turn_count: int
    created_at: datetime
    updated_at: datetime


# Starting or switching a chat changes its execution status without writing an
# Archive receipt. Only explicit Archive/Reopen choices affect the library.
_SELECT = """WITH library_choices AS (
    SELECT DISTINCT ON (conversation_id) conversation_id, command_kind
    FROM agent.command_receipt
    WHERE world_id=%s AND command_kind IN ('archive', 'reopen')
    ORDER BY conversation_id, result_pointer_revision DESC
)
    SELECT c.conversation_id,c.world_id,c.status,c.created_at,c.updated_at,
    COALESCE(l.command_kind='archive', false) AS library_archived,
    c.next_turn_sequence-1 AS turn_count,COALESCE(n.revision,0) AS name_revision,
    COALESCE(n.title,(SELECT left(regexp_replace(t.user_text,'[[:space:]]+',' ','g'),160)
        FROM agent.turn t
        WHERE t.world_id=c.world_id AND t.conversation_id=c.conversation_id
        ORDER BY sequence LIMIT 1),'') AS title
    FROM agent.conversation c
    LEFT JOIN agent.conversation_name n USING(conversation_id,world_id)
    LEFT JOIN library_choices l ON l.conversation_id=c.conversation_id"""


def _summary(row):
    if row["name_revision"] == 0:
        row["title"] = " ".join(row["title"].split())[:160] or "Untitled conversation"
    return ConversationSummary.model_validate(row)


def _one(conn, world, conversation):
    row = conn.execute(
        _SELECT + " WHERE c.world_id=%s AND c.conversation_id=%s", (world, world, conversation)
    ).fetchone()
    if row is None:
        raise ApplicationStateNotFoundError("Conversation not found in this World")
    return _summary(row)


def get_name(world: str, conversation: UUID):
    with checked_unit_of_work() as conn:
        conn.row_factory = dict_row
        return _one(conn, world, conversation)


def list_library(
    world: str, *, status: str = "all", limit: int = 25, before: str | UUID | None = None
):
    if status not in {"all", "recent", "archived", "explicitly_archived", "trashed"} or not 1 <= limit <= 50:
        raise ApplicationStateValidationError(
            "Invalid conversation library page selector"
        )
    with checked_unit_of_work() as conn:
        conn.row_factory = dict_row
        params = [world, world]
        clauses = ["c.world_id=%s"]
        order_column = "updated_at" if status == "recent" else "created_at"
        if status == "trashed":
            clauses.append("c.status='trashed'")
        else:
            clauses.append("c.status<>'trashed'")
            if status == "recent":
                clauses.append("l.command_kind IS DISTINCT FROM 'archive'")
            elif status == "explicitly_archived":
                clauses.append("l.command_kind='archive'")
            elif status == "archived":
                clauses.append("c.status='archived'")
        if before is not None:
            if status == "recent":
                try:
                    activity, cursor_id = str(before).split("|", 1)
                    cursor_id = UUID(cursor_id)
                    cursor_time = datetime.fromisoformat(activity)
                    if cursor_time.tzinfo is None:
                        raise ValueError
                except ValueError as exc:
                    raise ApplicationStateValidationError("Invalid Recent conversation cursor") from exc
            else:
                try:
                    cursor_id = UUID(str(before))
                except ValueError as exc:
                    raise ApplicationStateValidationError("Invalid conversation cursor") from exc
                cursor = conn.execute(
                    "SELECT created_at FROM agent.conversation WHERE world_id=%s AND conversation_id=%s",
                    (world, cursor_id),
                ).fetchone()
                if cursor is None:
                    raise ApplicationStateNotFoundError("Conversation cursor not found in this World")
                cursor_time = cursor["created_at"]
            clauses.append(f"(c.{order_column},c.conversation_id)<(%s,%s)")
            params.extend([cursor_time, cursor_id])
        params.append(limit + 1)
        rows = conn.execute(
            _SELECT
            + " WHERE "
            + " AND ".join(clauses)
            + f" ORDER BY c.{order_column} DESC,c.conversation_id DESC LIMIT %s",
            params,
        ).fetchall()
        items = [_summary(r) for r in rows[:limit]]
        next_before = None
        if len(rows) > limit:
            last = items[-1]
            next_before = str(last.conversation_id)
            if status == "recent":
                next_before = f"{last.updated_at.isoformat()}|{next_before}"
        return {
            "schema": "dmb_conversation_library_v1",
            "world_id": world,
            "status": status,
            "items": [r.model_dump(mode="json") for r in items],
            "next_before": next_before,
        }


def rename(world: str, conversation: UUID, change: NameChange, *, authorize_write=None):
    with checked_unit_of_work() as conn:
        conn.row_factory = dict_row
        parent = conn.execute(
            "SELECT 1 FROM agent.conversation WHERE world_id=%s AND conversation_id=%s FOR KEY SHARE",
            (world, conversation),
        ).fetchone()
        if parent is None:
            raise ApplicationStateNotFoundError("Conversation not found in this World")
        saved_name = conn.execute(
            "SELECT title, revision FROM agent.conversation_name WHERE world_id=%s AND conversation_id=%s",
            (world, conversation),
        ).fetchone()
        revision = saved_name["revision"] if saved_name else 0
        if (
            saved_name is not None
            and revision == change.expected_revision + 1
            and saved_name["title"] == change.title
        ):
            current = _one(conn, world, conversation)
            if current.name_revision == revision and current.title == change.title:
                return current
        if revision != change.expected_revision:
            raise ApplicationStateConflictError(
                "Conversation name changed. Reload its name before replacing it."
            )
        if authorize_write is not None:
            authorize_write()
        row = conn.execute(
            """INSERT INTO agent.conversation_name(conversation_id,world_id,title,revision,updated_at)
            VALUES(%s,%s,%s,1,clock_timestamp()) ON CONFLICT(conversation_id,world_id) DO UPDATE
            SET title=EXCLUDED.title,revision=agent.conversation_name.revision+1,updated_at=clock_timestamp()
            WHERE agent.conversation_name.revision=%s RETURNING revision""",
            (conversation, world, change.title, change.expected_revision),
        ).fetchone()
        if row is None:
            raise ApplicationStateConflictError(
                "Conversation name changed. Your edit was not substituted."
            )
        return _one(conn, world, conversation)


def _reply_object(turn, world, conversation):
    """Project validated historical objects without supplying action authority."""
    from .types import Turn
    from .rules_authority_reads import MixedCompletedTurnV1, RulesApprovedBaseV1

    meta = getattr(turn, "envelope", turn)
    base = turn
    if isinstance(turn, MixedCompletedTurnV1):
        if not isinstance(turn.base_projection, RulesApprovedBaseV1):
            return None
        base = turn.base_projection.turn
        if (base.world_id, base.conversation_id, base.turn_id, base.provenance.primary_work) != (
            meta.world_id, meta.conversation_id, meta.turn_id, meta.provenance.primary_work
        ):
            return None
    if not isinstance(base, Turn) or base.status != "completed" or (base.world_id,base.conversation_id)!=(world,conversation):
        return None
    return _reply_object_projection(base.completion,base.provenance,world,conversation,base.turn_id)


def _reply_object_projection(completion, provenance, world, conversation, turn_id):
    """One display descriptor owner for full and lightweight saved messages."""
    from .types import BuildCollaborationCompletionV1, BuildGraphReferenceCompletionV1, BuildImageMoveCompletionV1, BuildIntentionalResponseCompletionV1
    from .native_completion import SurfaceNativeCompletionV1
    codecs=(BuildCollaborationCompletionV1,BuildIntentionalResponseCompletionV1,SurfaceNativeCompletionV1)
    work=provenance.primary_work
    surface=provenance.surface_id
    if isinstance(completion, (BuildGraphReferenceCompletionV1, BuildImageMoveCompletionV1)):
        if (surface != 'build' or provenance.surface_resolution != 'resolved' or provenance.world_id != world
                or work.resolution != 'resolved' or work.kind != 'build' or not work.object_id
                or completion.disposition != 'ready' or completion.action_id != turn_id):
            return None
        kind = 'build_image_move' if isinstance(completion, BuildImageMoveCompletionV1) else 'build_graph_reference'
        return {'kind': kind, 'placement_sha256': completion.placement_sha256,
                'source': {'world_id': world, 'conversation_id': str(conversation), 'turn_id': str(turn_id),
                           'document_id': work.object_id, 'surface_id': surface}}
    if (surface not in {'build','plan'} or provenance.surface_resolution!='resolved' or work.resolution!='resolved' or provenance.world_id!=world
            or work.kind!=surface or not work.object_id or not isinstance(completion,codecs)
            or isinstance(completion,SurfaceNativeCompletionV1) and completion.surface_id!=surface
            or not isinstance(completion,SurfaceNativeCompletionV1) and surface!='build'):
        return None
    obj=completion.collaboration
    if obj is None or surface=='plan' and (not isinstance(completion,SurfaceNativeCompletionV1) or obj.kind!='connected_page'):
        return None
    source={'world_id':world,'conversation_id':str(conversation),'turn_id':str(turn_id),
        'document_id':work.object_id,'surface_id':surface}
    if obj.kind=='questions':
        descriptor = {'kind':'questions','questions':[q.model_dump(mode='json') for q in obj.questions],'source':source}
        if isinstance(completion, SurfaceNativeCompletionV1) and completion.contextual_choice_requests is not None:
            descriptor['continuations'] = list(completion.contextual_choice_requests)
        return descriptor
    if obj.kind in {'plan','connected_page','relationship'}:
        return {'kind':'page_object','object_kind':obj.kind,'source':source}
    return None


def _build_suggestion_id(row, provenance):
    from .types import BuildAuthoringCompletionV1

    work = provenance.primary_work
    raw = row["completion"]
    if (row["status"] != "completed" or provenance.surface_id != "build"
            or provenance.surface_resolution != "resolved" or work.kind != "build"
            or work.resolution != "resolved" or not work.object_id
            or not isinstance(raw, dict) or raw.get("schema") != "dmb_build_authoring_completion_v1"):
        return None
    try:
        completion = BuildAuthoringCompletionV1.model_validate(raw)
    except ValueError:
        return None
    if row["answer_composition_kind"] != "base" or row["assistant_text"] != completion.answer_segments[0].text:
        return None
    return str(completion.action_id)


def _message_reply_object(row, provenance, conversation):
    """Parse stored completion only; opening the review still reads its exact Turn."""
    if row['status'] != 'completed' or provenance.surface_id not in {'build', 'plan'}:
        return None
    raw = row['completion']
    if not isinstance(raw, dict):
        return None
    # Plain answers have an explicit null collaboration. Build placement
    # receipts omit that field and still need full validation below.
    if 'collaboration' in raw and raw['collaboration'] is None:
        return None
    from .types import BuildCollaborationCompletionV1, BuildGraphReferenceCompletionV1, BuildImageMoveCompletionV1, BuildIntentionalResponseCompletionV1
    from .native_completion import SurfaceNativeCompletionV1
    from pydantic import ValidationError
    codecs={cls.model_fields['schema_'].default:cls for cls in (
        BuildCollaborationCompletionV1,BuildIntentionalResponseCompletionV1,SurfaceNativeCompletionV1,
        BuildGraphReferenceCompletionV1, BuildImageMoveCompletionV1)}
    codec=codecs.get(raw.get('schema'))
    if codec is None:return None
    try:completion=codec.model_validate(raw)
    except (ValidationError,ValueError,TypeError):return None
    if isinstance(completion, (BuildGraphReferenceCompletionV1, BuildImageMoveCompletionV1)) and (
        row['answer_composition_kind'] != 'base' or row['assistant_text'] != completion.answer_segments[0].text
    ):
        return None
    try:
        from .rules_authority_reads import validate_base_composition_summary,read_completed_binding_summary
        if row['answer_composition_kind']=='base':
            validate_base_composition_summary(row['rules_summary'])
        elif row['answer_composition_kind']=='rules_mixed_v1':
            binding=read_completed_binding_summary(row['rules_summary'],world_id=row['world_id'],
                conversation_id=conversation,turn_id=row['turn_id'],attempt=row['attempt'],revision=row['revision'])
            if binding.base_disposition!='approved':return None
            binding.validate_text(row['assistant_text'],tuple(s.text for s in completion.answer_segments))
        else:return None
    except (ApplicationStateIntegrityError,ValueError,TypeError,KeyError):return None
    return _reply_object_projection(completion,provenance,row['world_id'],conversation,row['turn_id'])


# Only return the scalar World choice. Writer output and chat text cannot create a preview.
_OPENING_ACTION_SELECT = """CASE WHEN t.status='completed'
    AND t.completion->>'schema'='dmb_surface_native_completion_v1'
    THEN jsonb_path_query_first(t.graph_context_execution,
        '$ ? (@.policy.action.surface_id == "world").events[*] ? (@.kind == "native_retrieval_selected_v1")'
    )->>'world_action' END AS opening_action,
    CASE WHEN t.status='completed' AND t.completion->>'schema'='dmb_surface_native_completion_v1'
    THEN jsonb_path_exists(t.graph_context_execution,
        '$.events[*] ? (@.kind == "native_writer_authorized_v1" && exists(@.build_suggestion.placement))')
    END AS build_was_bound, """


_SAVED_STATBLOCK_PREVIEW_SELECT = """CASE WHEN status='completed' THEN (
            SELECT jsonb_agg(jsonb_build_object(
                'name', event->'definition'->'identity'->'name',
                'world_id', event->'world_id', 'draft_id', event->'draft_id',
                'revision_id', event->'locator'->'revision_id',
                'pdf_sources', CASE WHEN jsonb_typeof(event->'pdf_support'->'support')='array'
                THEN jsonb_build_object('scope', event->'pdf_support'->'scope', 'support', (
                    SELECT COALESCE(jsonb_agg(item - 'text'), '[]'::jsonb)
                    FROM jsonb_array_elements(event->'pdf_support'->'support') AS item
                    WHERE EXISTS (
                        SELECT 1 FROM jsonb_array_elements(completion->'answer_segments') AS claim
                        WHERE claim->>'kind'='statblock_pdf_claim'
                            AND claim->'scope'=event->'pdf_support'->'scope'
                            AND claim->>'assertion_id'=item->>'assertion_id'
                            AND claim->>'evidence_ref_id'=item->>'evidence_ref_id')))
                ELSE NULL END))
            FROM (
                SELECT CASE WHEN item->>'kind'='world_sheet_read_v1'
                    THEN (item->'sheet') || jsonb_build_object('definition', item->'definition')
                    ELSE item END AS event
                FROM jsonb_array_elements(graph_context_execution->'events') AS item
                WHERE (item->>'kind'='world_sheet_read_v1' AND jsonb_typeof(item->'definition')='object')
                   OR (t.surface_id='build' AND item->>'kind'='build_saved_statblock_read_v1')
            ) AS sheets
            WHERE event->>'world_id'=t.world_id
        ) END AS saved_statblocks"""


_VARIANT_APPROVAL_PREVIEW_SELECT = """(
    t.status = 'completed' AND t.surface_id = 'build' AND
    jsonb_path_exists(t.graph_context_execution, '$.events[*] ? (
        @.kind == "build_requested_work_resolved_v1" &&
        @.requested_work == "review_variant_approval"
    )')
) AS variant_approval_requested"""


_PENDING_QUESTION = """(SELECT jsonb_build_object('capability', q.capability, 'payload', q.pending, 'preview', c.grant_basis='preview')
           FROM agent.objective_transition q JOIN agent.capability_claim c USING (turn_id)
           WHERE t.turn_id=q.turn_id AND q.outcome='question'
             AND NOT EXISTS (SELECT 1 FROM agent.objective_transition n WHERE n.previous_question=q.turn_id)
        )"""


def _question_card(question, turn_id):
    from .surface_action_catalog import CAPABILITIES

    owner = CAPABILITIES.get(question["capability"])
    if owner is None:
        return None
    pending = owner.restore(question["payload"])
    if pending.question_turn != turn_id:
        raise ApplicationStateIntegrityError("Question belongs to a different turn")
    return {**pending.card(preview=question["preview"]), "surfaces": list(owner.surfaces)}


def _message_page(conn, world, conversation, limit, before_sequence, *, metadata=False, retry_lineage=False):
    """Bounded message display; never load execution or a full context receipt."""
    from . import repository as repo
    from .authored_reference_preview import SELECT as reference_select
    from .conversation_drafts import CANONICAL_REVIEWED_DRAFT

    from .revision_output import SAVED
    from .revision_replay import ALREADY_SAVED
    opening = _OPENING_ACTION_SELECT if retry_lineage else ""
    presentation = (", " + repo.graph_write_select("t") + ", " + opening + """failure_code,completion,
        """ + _PENDING_QUESTION + """ AS pending_question,
        CASE WHEN t.status='completed' AND starts_with(t.assistant_text, %s)
            THEN t.graph_context_execution #> '{events,-1,revision_receipt}' END AS revision_receipt,
        CASE WHEN t.status='completed' AND t.assistant_text=%s
            THEN t.graph_context_execution #> '{events,-1,revision_replay}' END AS revision_replay,
        CASE WHEN jsonb_typeof(completion->'saved_source_citations')='array'
            AND completion->'saved_source_citations'<>'[]'::jsonb
            THEN graph_context_receipt->'work_context'->'source_basis'
            ELSE NULL END AS citation_source_basis,
        """ + _SAVED_STATBLOCK_PREVIEW_SELECT + """,
        (SELECT max(d.draft_number) FROM agent.conversation_draft_revision d
            WHERE d.turn_id=t.turn_id AND d.world_id=t.world_id
                AND d.conversation_id=t.conversation_id AND d.revision=d.draft_number) AS draft_count,
        """ + _VARIANT_APPROVAL_PREVIEW_SELECT + """,
        (t.status='completed' AND t.surface_id='build' AND
        """ + CANONICAL_REVIEWED_DRAFT + """) AS variant_draft_reviewed,
        CASE WHEN t.status='completed' AND t.surface_id='plan' THEN (
            SELECT jsonb_build_object('id', a.action_id, 'state', a.authoring_review->>'state',
                                      'basis', a.authoring_origin->'basis')
            FROM plan_action.action a
            WHERE a.world_id=t.world_id AND a.status='completed'
              AND a.authoring_origin->>'schema'='dmb_plan_action_authoring_result_v1'
              AND a.authoring_origin->>'turn_id'=t.turn_id::text
              AND a.authoring_origin->>'product_attempt'=t.attempt::text
              AND a.authoring_origin->>'conversation_id'=t.conversation_id::text
        ) END AS plan_suggestion,
        t.answer_composition_kind, """ + reference_select + ", " + repo._rules_summary_select("t")) if metadata else ""
    with storage_phase("history_message_fetch"):
        rows = conn.execute(
            f"""SELECT turn_id,conversation_id,sequence,status,{repo.delivery_status_sql()} AS delivery_status,user_text,assistant_text,idempotency_key,
                revision,world_id,surface_resolution,surface_id,surface_instance_id,attempt,
                jsonb_path_query_first(t.graph_context_execution,
                    '$.policy.action.intent ? (@.schema == "dmb_world_question_intent_v1" && @.surface_id == "build").working_text
                        ? (@.text == "" && @.truncated == false && !exists(@.requested_change))') AS discussion_selection,
                {statement_access.MESSAGE_ACCESS}{presentation}
            FROM agent.turn t WHERE world_id=%s AND conversation_id=%s
                AND (%s::bigint IS NULL OR sequence<%s)
            ORDER BY sequence DESC LIMIT %s""",
            (*([SAVED, ALREADY_SAVED] if metadata else []), world, conversation, before_sequence, before_sequence, limit + 1),
        ).fetchall()
    page = list(reversed(rows[:limit]))
    delivery = repo.confirm_history_delivery(world, page)
    for row in page:
        row["status"] = delivery.get(row["turn_id"], row["status"])
    with storage_phase("history_message_references"):
        references = repo._turn_reference_page(conn, page) if metadata else {}
    lineage = {}
    if retry_lineage and page:
        with storage_phase("history_retry_lineage"):
            lineage = {row["id"]: row for row in conn.execute(
                """SELECT page.id, i.root_id, i.predecessor_id, i.ordinal, o.successor_id
                FROM unnest(%s::uuid[]) AS page(id)
                LEFT JOIN agent.turn_retry i ON i.successor_id=page.id
                    AND i.world_id=%s AND i.conversation_id=%s
                LEFT JOIN agent.turn_retry o ON o.predecessor_id=page.id
                    AND o.world_id=%s AND o.conversation_id=%s""",
                ([row["turn_id"] for row in page], world, conversation, world, conversation),
            ).fetchall()}
    if metadata and retry_lineage:
        from application_state.build_proposal.suggestion_reference import message_links
        links = message_links(conn, world, conversation, page)
        for row in page:
            row["build_link"] = links.get(row["turn_id"])
    with storage_phase("history_message_projection"):
        messages = _project_message_rows(page, world, conversation, metadata, references, lineage,
                                         include_suggestions=retry_lineage)
    return messages, page[0]["sequence"] if len(rows) > limit else None, statement_access.message_inputs(page)


def _project_message_rows(page, world, conversation, metadata, references, lineage, *, include_suggestions):
    from . import repository as repo
    from .authored_reference_preview import project as reference_preview

    messages = []
    for row in page:
        message = {
            key: row[key]
            for key in ("sequence", "status", "user_text", "assistant_text")
        }
        message["turn_id"] = str(row["turn_id"])
        if (selection := row.get("discussion_selection")) and selection["selection"].strip():
            message["selected_passage"] = {"title": selection["title"], "text": selection["selection"]}
        edge = lineage.get(row["turn_id"])
        if edge and (edge["root_id"] is not None or edge["successor_id"] is not None):
            message["retry_lineage"] = {
                "root_id": str(edge["root_id"] or row["turn_id"]),
                "predecessor_id": str(edge["predecessor_id"]) if edge["predecessor_id"] else None,
                "successor_id": str(edge["successor_id"]) if edge["successor_id"] else None,
                "ordinal": edge["ordinal"] if edge["ordinal"] is not None else 0,
            }
        if metadata:
            from .saved_citation_preview import project
            from .retry import author_interaction
            provenance=repo.turn_provenance(row,references[row["turn_id"]])
            if row["draft_count"]:
                if provenance.primary_work.resolution == "absent" and not row["variant_draft_reviewed"]:
                    # A Build origin does not make a World draft a legacy page draft.
                    if include_suggestions:
                        message["conversation_draft_count"] = row["draft_count"]
                elif provenance.surface_id == "build":
                    message["conversation_draft_available"] = True
            if include_suggestions and (action := _build_suggestion_id(row, provenance)):
                message["build_suggestion_id"] = action
            elif (include_suggestions and row.get("build_link") and provenance.primary_work.resolution == "absent"
                    and provenance.surface_resolution == "resolved"):
                message.update(row["build_link"])
            if suggestion := row["plan_suggestion"]:
                if suggestion["state"] in ("applied", "discarded"):
                    message["plan_review_state"] = suggestion["state"]
                elif include_suggestions:
                    # Only the shared history projection carries an inert lookup key.
                    if provenance.primary_work.resolution == "absent":
                        from .saved_outcome import plan_reference
                        message.update(plan_reference(suggestion["id"], suggestion["basis"], suggestion["state"]))
                    else:
                        message["plan_suggestion_id"] = suggestion["id"]
            if row["variant_draft_reviewed"]:
                message["variant_draft_reviewed"] = True
            if row["variant_approval_requested"]:
                message["variant_approval_requested"] = True
            if row["saved_statblocks"]:
                message["saved_statblocks"] = row["saved_statblocks"]
            from .revision_commit import SavedPassageLink
            link = row.get("saved_passage") or SavedPassageLink.historical(
                row.get("revision_receipt"), row.get("revision_replay"), row["turn_id"], row["assistant_text"],
            )
            if link:
                message["saved_passage"] = link.model_dump(mode="json")
            if row.get("saved_loose_end"):
                message["saved_loose_end"] = row["saved_loose_end"].model_dump(mode="json")
            if include_suggestions and row["status"] == "completed":
                from .surface_action_catalog import ACCENT_PREVIEWS, BUILD_SUGGESTIONS
                # A closed review also loses its link. Only an unbound writer fell back to chat.
                if (row.get("opening_action") in BUILD_SUGGESTIONS and row.get("build_was_bound") is False
                        and "build_suggestion_id" not in message):
                    message["build_chat_only"] = True
                if accent := ACCENT_PREVIEWS.get(row.get("opening_action")):
                    message["accent_preview"] = accent
            if row.get("saved_document"):
                message["saved_document"] = row["saved_document"].model_dump(mode="json")
            if row.get("prepared_roster"):
                message["prepared_roster"] = row["prepared_roster"].model_dump(mode="json")
            if row.get("pending_question") and row["status"] == "completed":
                if card := _question_card(row["pending_question"], row["turn_id"]):
                    message["user_question"] = card
            if row["graph_write_receipt"] is not None:
                from .types import ConversationGraphWriteReceipt
                receipt = ConversationGraphWriteReceipt.model_validate(row["graph_write_receipt"])
                message["graph_write_receipt"] = receipt.model_dump(mode="json")
            try:
                selections = reference_preview(row["authored_reference_inputs"], world)
            except ApplicationStateIntegrityError:
                if not include_suggestions:
                    raise
                # Display only. Never log labels or exception text from captured GM input.
                import logging
                logging.getLogger(__name__).warning("Invalid message reference preview omitted")
                selections = None
            message.update(
                reply_object=_message_reply_object(row,provenance,conversation),
                citation_preview=project(row),
                authored_references=selections,
                idempotency_key=str(row["idempotency_key"]),
                revision=row["revision"],
                provenance=provenance.model_dump(mode="json"),
            )
            interaction = author_interaction(
                provenance.surface_id, provenance.primary_work.kind, row["status"], row["failure_code"],
            )
            if interaction:
                message["author_interaction"] = interaction
        messages.append(message)
    return messages


@contextmanager
def _history_snapshot(*, active=False, saved_outcome=False):
    with (_turn_write() if active or saved_outcome else unit_of_work()) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        # Active reads check the schema in the same statement as the pointer.
        if not active:
            with storage_phase("history_schema_readiness"):
                assert_connection_at_head(conn)
        previous_factory = conn.row_factory
        try:
            yield conn
        finally:
            conn.row_factory = previous_factory


def _message_selector(limit, before_sequence):
    if not 1 <= limit <= 100 or (before_sequence is not None and before_sequence < 1):
        raise ApplicationStateValidationError("Invalid message page selector")


def read_messages(
    world: str,
    conversation: UUID,
    *,
    limit: int = 50,
    before_sequence: int | None = None,
    statement_authorizer=None,
):
    """Stored text grants no evidence, retry or authoring authority."""
    _message_selector(limit, before_sequence)
    with _history_snapshot() as conn:
        conn.row_factory = dict_row
        owner = conn.execute(
            "SELECT 1 FROM agent.conversation WHERE world_id=%s AND conversation_id=%s",
            (world, conversation),
        ).fetchone()
        if owner is None:
            raise ApplicationStateNotFoundError("Conversation not found in this World")
        messages, cursor, inputs = _message_page(
            conn, world, conversation, limit, before_sequence
        )
    statement_access.protect(messages, inputs, statement_authorizer)
    return {
        "schema": "dmb_conversation_messages_v1",
        "world_id": world,
        "conversation_id": str(conversation),
        "messages": messages,
        "next_before_sequence": cursor,
    }


def _active_owner(conn, world):
    from . import repository as repo
    from application_state.errors import ApplicationStateIntegrityError

    conn.row_factory = dict_row
    with storage_phase("history_active_pointer"):
        pointer, active = repo.get_active_conversation_snapshot(conn, world, check_schema=True)
    ident = pointer.active_conversation_id if pointer else None
    if (
        (active.conversation_id if active else None) != ident
        or active
        and active.status != "active"
    ):
        raise ApplicationStateIntegrityError(
            "Active conversation pointer has no matching owner"
        )
    return pointer, active


def _reserved_first_send(conn, world, key, pointer, active):
    from .repository import get_command_receipt
    from .types import ConversationBaseline, request_fingerprint

    if not pointer or pointer.revision < 1 or not active or active.next_turn_sequence != 1:
        return False
    command = ConversationBaseline(
        expected_active_conversation_id=None, expected_pointer_revision=pointer.revision - 1,
    ).first_send_command(world, key)
    stored = get_command_receipt(conn, world, command.command_id)
    if stored is None:
        return False
    receipt, fingerprint = stored
    return (
        receipt.command_kind == "new"
        and receipt.pointer_revision == pointer.revision
        and receipt.conversation_id == receipt.active_conversation_id == active.conversation_id
        and fingerprint == request_fingerprint(command)
    )


def read_active_selection(world: str, *, first_turn_id: str | None = None):
    """Resolve Send independently of transcript decoding, with a fixed history boundary."""
    with _history_snapshot(active=True) as conn:
        pointer, active = _active_owner(conn, world)
        # Match the creation receipt, active thread and revision in one snapshot.
        # Only attest the caller's key. Never disclose another tab's command.
        reserved = first_turn_id and _reserved_first_send(conn, world, first_turn_id, pointer, active)
        return {
            **({"reserved_by": first_turn_id} if reserved else {}),
            "schema": "dmb_active_conversation_selection_v1",
            "world_id": world,
            "active_conversation_id": str(active.conversation_id) if active else None,
            "pointer_revision": pointer.revision if pointer else 0,
            "next_turn_sequence": active.next_turn_sequence if active else 1,
        }


def read_active_messages(
    world: str, *, limit: int = 50, before_sequence: int | None = None,
    retry_lineage: bool = False, statement_authorizer=None,
):
    """Pointer and message metadata share one APP snapshot, never a replay authority."""
    _message_selector(limit, before_sequence)
    with _history_snapshot(active=True) as conn:
        pointer, active = _active_owner(conn, world)
        ident = active.conversation_id if active else None
        messages, cursor, inputs = (
            _message_page(conn, world, ident, limit, before_sequence, metadata=True, retry_lineage=retry_lineage)
            if ident
            else ([], None, {})
        )
    statement_access.protect(messages, inputs, statement_authorizer)
    return {
        "schema": "dmb_active_conversation_messages_v5" if retry_lineage else "dmb_active_conversation_messages_v4",
        "world_id": world,
        "conversation_state": "active" if ident else "absent",
        "conversation_id": str(ident) if ident else None,
        "active_conversation_id": str(ident) if ident else None,
        "pointer_revision": pointer.revision if pointer else 0,
        "messages": messages,
        "next_before_sequence": cursor,
    }


def _turn_row(turn, world, conversation, delivery):
    from .authored_graph_references import reference_input

    meta = getattr(turn, "envelope", turn)
    row = {
        "turn_id": str(meta.turn_id),
        "sequence": meta.sequence,
        "status": delivery.get(meta.turn_id, meta.status),
        "user_text": meta.user_text,
        "assistant_text": turn.assistant_text,
        "reply_object": _reply_object(turn, world, conversation),
    }
    from .selected_passage import selected_passage
    if passage := selected_passage(turn):
        row["selected_passage"] = passage
    captured = reference_input(turn)
    if captured is not None:
        row["authored_references"] = captured.model_dump(mode="json", by_alias=True)
    return row


def read_turns(
    world: str,
    conversation: UUID,
    *,
    limit: int = 50,
    before_sequence: int | None = None,
    statement_authorizer=None,
):
    service = AgentConversationService()
    from .retry import library_contexts

    with _history_snapshot() as conn:
        turns, more = service.list_turn_page(
            world, conversation, limit=limit, before_sequence=before_sequence,
            connection=conn,
        )
        contexts = library_contexts(conn, world, conversation, turns)
        from .repository import history_delivery_overrides
        delivery = history_delivery_overrides(conn, world, turns)
    rows = [_turn_row(turn, world, conversation, delivery) for turn in turns]
    statement_access.protect(rows, statement_access.turn_inputs(turns), statement_authorizer)
    for row, retry_context in zip(rows, contexts, strict=True):
        row["retry_context"] = retry_context
    return {
        "schema": "dmb_conversation_library_turns_v3",
        "world_id": world,
        "conversation_id": str(conversation),
        "turns": rows,
        "next_before_sequence": min(r["sequence"] for r in rows)
        if more
        else None,
    }


def _project_saved_turns(conn, world, owner, turns):
    from . import repository
    from .retry import saved_turn_retries
    from .saved_outcome import plan_receipt, project_saved_turn
    from .types import world_turn_key

    if not turns:
        return []
    conversation = owner.conversation_id
    pointer = repository.get_world_state(conn, world)
    active = (
        owner.status == "active"
        and pointer is not None
        and pointer.active_conversation_id == conversation
    )
    metadata = [getattr(turn, "envelope", turn) for turn in turns]
    identities = conn.execute(
        """SELECT turn_id, client_turn_id, client_thread_id
             FROM agent.turn_client_identity WHERE turn_id = ANY(%s)""",
        ([turn.turn_id for turn in metadata],),
    ).fetchall()
    client_turn_ids = {turn: key for turn, key, _ in identities}
    threads = {turn: thread for turn, _, thread in identities if thread}
    for meta in metadata:
        client_key = client_turn_ids.get(meta.turn_id)
        if client_key is not None and world_turn_key(world, client_key) != meta.idempotency_key:
            raise ApplicationStateIntegrityError("Stored client identity differs from its World turn")
    # Ordinary discussion incurs no question lookup. Project live controls
    # only for completed owner turns in the same history snapshot.
    owner_turns = [m.turn_id for m in metadata if m.status == "completed" and m.provenance.owner_reply]
    questions = {}
    if owner_turns:
        for turn_id, previous, pending in conn.execute(
            """SELECT t.turn_id, t.previous_question, """ + _PENDING_QUESTION + """
                 FROM agent.objective_transition t WHERE t.turn_id = ANY(%s)""",
            (owner_turns,),
        ).fetchall():
            question = {}
            if previous is not None:
                question["previous_question"] = str(previous)
            if pending and (card := _question_card(pending, turn_id)):
                question["user_question"] = card
            questions[turn_id] = question
    from .conversation_drafts import editable_chat_requested
    from .plan_authoring import turn_parts
    draft_candidates = [
        meta.turn_id for meta, turn in zip(metadata, turns, strict=True)
        if meta.status == "completed" and (meta.provenance.surface_id == "build"
            or editable_chat_requested(getattr(turn_parts(turn)[1], "graph_context_execution", None)))
    ]
    draft_counts = {}
    if draft_candidates:
        draft_counts = dict(conn.execute(
            """SELECT turn_id, max(draft_number) FROM agent.conversation_draft_revision
            WHERE world_id = %s AND conversation_id = %s AND turn_id = ANY(%s)
              AND revision = draft_number GROUP BY turn_id""",
            (world, conversation, draft_candidates),
        ).fetchall())
    from application_state.build_proposal.suggestion_reference import saved_links
    build_links = saved_links(conn, world, conversation, turns) if active else {}
    delivery = repository.history_delivery_overrides(conn, world, metadata)
    retries = saved_turn_retries(conn, world, conversation, turns, active=active)
    return [
        project_saved_turn(
            turn,
            delivery_status=delivery.get(meta.turn_id),
            client_turn_id=client_turn_ids.get(meta.turn_id),
            client_thread_id=threads.get(meta.turn_id),
            **questions.get(meta.turn_id, {}),
            retry_context=retry_context,
            retry_lineage=lineage,
            **plan_receipt(conn, turn, active=active),
            build_link=build_links.get(meta.turn_id),
            draft_count=draft_counts.get(meta.turn_id, 0),
        )
        for turn, meta, (retry_context, lineage) in zip(turns, metadata, retries, strict=True)
    ]


def read_turn_status(world: str, client_turn_id: str, *, expected_conversation_id: UUID | None = None):
    """A delivery observation cannot authorize a retry or stand in for a receipt."""
    from . import repository
    from .types import world_turn_key

    from psycopg.errors import LockNotAvailable

    try:
        with checked_unit_of_work() as conn:
            row = repository.turn_delivery_status(conn, world, world_turn_key(world, client_turn_id))
            if (row and row["status"] in {"expired", "abandoned", "effect_uncertain"}
                    and row["client_turn_id"] == client_turn_id
                    and expected_conversation_id in (None, row["conversation_id"])):
                from .service import TurnContinuation

                if TurnContinuation.candidate(repository.get_turn(conn, world, row["turn_id"])):
                    row["continuation"] = True
    except LockNotAvailable as exc:
        raise ApplicationStateConflictError("Turn is changing. Check again.") from exc
    if row is None:
        return {"status": "unseen"}
    if row["client_turn_id"] != client_turn_id:
        raise ApplicationStateConflictError("The saved turn has no matching client identity")
    if expected_conversation_id is not None and row["conversation_id"] != expected_conversation_id:
        raise ApplicationStateConflictError("The saved turn belongs to another conversation")
    return {"world_id": world, **row}


def read_saved_outcome(world: str, idempotency_key: UUID, *, expected_conversation_id: UUID | None = None,
                       statement_authorizer=None):
    """Read an exact turn by World key without a pointer requirement or dispatch."""
    from . import repository

    # Reuse only the session. Read the committed result in a fresh snapshot
    # and keep the schema check independent of the active chat pointer.
    with _history_snapshot(saved_outcome=True) as conn:
        saved = repository.get_turn_by_world_key(conn, world, idempotency_key)
        if saved is None:
            return None
        turn = saved[0]
        meta = getattr(turn, "envelope", turn)
        if expected_conversation_id is not None and meta.conversation_id != expected_conversation_id:
            raise ApplicationStateConflictError("The saved turn belongs to another conversation")
        owner = repository.get_conversation(conn, world, meta.conversation_id)
        if owner is None:
            raise ApplicationStateIntegrityError("The saved turn has no matching conversation")
        rows = _project_saved_turns(conn, world, owner, [turn])
    statement_access.protect(rows, statement_access.turn_inputs([turn]), statement_authorizer)
    return rows[0]


def read_saved_turns(world: str, conversation: UUID, *, limit: int = 50, before_sequence: int | None = None,
                     statement_authorizer=None):
    """Read canonical outcomes newest page first, ordered by saved sequence."""
    from . import repository

    _message_selector(limit, before_sequence)
    with _history_snapshot() as conn:
        owner = repository.get_conversation(conn, world, conversation)
        if owner is None:
            raise ApplicationStateNotFoundError("Conversation not found in this World")
        turns, more = repository.list_turn_page(
            conn, world, conversation, limit=limit, before_sequence=before_sequence, lookahead=True,
        )
        rows = _project_saved_turns(conn, world, owner, turns)
    statement_access.protect(rows, statement_access.turn_inputs(turns), statement_authorizer)
    return {
        "schema": "dmb_saved_conversation_turns_v1",
        "world_id": world,
        "conversation_id": str(conversation),
        "turns": rows,
        "next_before_sequence": rows[0]["sequence"] if more else None,
    }


def read_retry_attempts(
    world, conversation, turn_id, *, limit=50, before_sequence=None, statement_authorizer=None
):
    from . import repository as repo
    from .retry import library_contexts

    if not 1 <= limit <= 50 or before_sequence is not None and before_sequence < 1:
        raise ApplicationStateValidationError("Invalid retry history cursor")
    with _history_snapshot() as conn:
        anchor = repo.get_retry_history_anchor(conn, world, conversation, turn_id)
        if anchor is None:
            raise ApplicationStateNotFoundError(
                "Retry history unavailable in this conversation"
            )
        sequence, root = anchor
        before = sequence if before_sequence is None else before_sequence
        if before > sequence:
            raise ApplicationStateValidationError(
                "Retry history cursor follows its selected attempt"
            )
        turns, more = repo.list_retry_attempt_page(
            conn, world, conversation, root, before_sequence=before, limit=limit
        )
        rows = []
        contexts = library_contexts(conn, world, conversation, turns)
        delivery = repo.history_delivery_overrides(conn, world, turns)
        for item, retry_context in zip(turns, contexts, strict=True):
            row = _turn_row(item, world, conversation, delivery)
            row["retry_context"] = retry_context
            rows.append(row)
    statement_access.protect(rows, statement_access.turn_inputs(turns), statement_authorizer)
    return {
        "schema": "dmb_conversation_library_turns_v3",
        "world_id": world,
        "conversation_id": str(conversation),
        "turns": rows,
        "next_before_sequence": rows[0]["sequence"] if more else None,
    }
