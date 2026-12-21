"""Small, optional review links. Only opening review reads the full proposal."""
import logging

from psycopg import Error
from psycopg.rows import tuple_row

from application_state.agent_conversation import types as t


def read_references(conn, world, conversation, candidates):
    """Use one indexed read per page. Neither origins nor attached keys grant review authority."""
    if not candidates:
        return {}
    from .world_suggestion import optional_proposal

    try:
        with optional_proposal(conn), conn.cursor(row_factory=tuple_row) as cursor:
            cursor.execute(
                """SELECT action_id, payload #>> '{reservation,origin,durable_turn_id}',
                       payload #>> '{reservation,origin,turn_attempt}', payload #>> '{authorization,provider_attempt_id}',
                       payload #>> '{reservation,basis,document_id}', payload #> '{reservation,basis,registry_revision}',
                       payload #>> '{reservation,basis,content_sha256}'
                   FROM agent.build_proposal
                   WHERE world_id=%s AND conversation_id=%s AND action_id=ANY(%s)
                     AND action_id=idempotency_key AND payload->>'state'='proposed'
                     AND payload->>'schema_version' IN ('dmb_build_document_proposal_v1','dmb_build_document_proposal_v3')""",
                (world, conversation, list(candidates)))
            rows = cursor.fetchall()
    except Error as exc:
        logging.getLogger(__name__).warning("Build review references unavailable (%s, %s)",
            type(exc).__name__, exc.sqlstate)
        return {}
    references = {}
    for key, saved, attempt, writer, document, revision, sha in rows:
        turn_id, number, provider = candidates[key]
        if ((saved, attempt, writer) != (str(turn_id), str(number), str(provider))
                or type(revision) is not int or not isinstance(document, str) or not document.strip()):
            continue
        try:
            basis = t.SubmittedPrimaryWorkIntentV1(kind="build", object_id=document, expected_revision=revision,
                                                 expected_content_sha256=sha)
        except ValueError:
            continue
        references[turn_id] = dict(build_suggestion_id=str(key),
            build_suggestion_basis=basis.model_dump(mode="json", exclude_none=True))
    return references


def message_links(conn, world, conversation, rows):
    candidates = {}
    for row in rows:
        raw = row["completion"]
        if (row["status"] == "completed" and row["surface_id"] == "build"
                and row["answer_composition_kind"] == "base" and isinstance(raw, dict)
                and raw.get("schema") == "dmb_surface_native_completion_v1"
                and isinstance(raw.get("answer_segments"), list)
                and any(isinstance(item, dict) and item.get("kind") == "proposal"
                        and item.get("label") == "invented_idea" for item in raw["answer_segments"])):
            candidates[row["idempotency_key"]] = row["turn_id"], row["attempt"], raw.get("producing_provider_attempt_id")
    return read_references(conn, world, conversation, candidates)


def saved_links(conn, world, conversation, turns):
    from .world_suggestion import _writer

    candidates = {turn.idempotency_key: (turn.turn_id, turn.attempt, writer.provider_attempt_id)
                  for turn in turns if (writer := _writer(turn)) is not None}
    return read_references(conn, world, conversation, candidates)
