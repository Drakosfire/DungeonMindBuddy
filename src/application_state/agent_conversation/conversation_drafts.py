"""Persist editable assistant drafts without rewriting their producing turns."""

from typing import Annotated
from uuid import UUID

from pydantic import Field
from psycopg.rows import dict_row

from application_state.content.document_outline import DocumentOutline
from application_state.content.types import sha256_utf8
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateNotFoundError,
)

from .collaboration import Closed

# Legacy initial drafts copied assistant_text verbatim. Later reviewed
# corrections are written from their validated mechanics as new revisions.
CANONICAL_REVIEWED_DRAFT = """
EXISTS (
    SELECT 1 FROM agent.conversation_draft_revision d
    JOIN agent.conversation_variant_review r
        ON r.turn_id = d.turn_id AND r.revision = d.revision
    WHERE d.turn_id = t.turn_id AND d.world_id = t.world_id
      AND d.conversation_id = t.conversation_id AND d.draft_number = 1
      AND (d.revision > 1 OR d.markdown IS DISTINCT FROM t.assistant_text)
      AND NOT EXISTS (
          SELECT 1 FROM agent.conversation_draft_revision later
          WHERE later.turn_id = d.turn_id AND later.draft_number = d.draft_number
            AND later.revision > d.revision
      )
)
"""


def editable_chat_requested(execution):
    """Use the verified World opening only, never infer draft intent from prose."""
    from .native_execution import NativeWorldActionV1
    from .native_retrieval import NativeRetrievalSelectedV1
    from .surface_action_catalog import EDITABLE_CHAT

    action = getattr(getattr(execution, "policy", None), "action", None)
    if type(action) is not NativeWorldActionV1:
        return False
    opening = next((event for event in execution.events if type(event) is NativeRetrievalSelectedV1), None)
    return opening is not None and opening.world_action == EDITABLE_CHAT


def verified_passages(execution, completion):
    from .types import PlanWorldGraphProposalSegmentV1

    if not editable_chat_requested(execution):
        return ()
    return tuple(segment.text for segment in completion.answer_segments
                 if type(segment) is PlanWorldGraphProposalSegmentV1 and segment.label == "invented_idea"
                 and segment.text.strip())


def open_draft(conn, *, world_id, conversation_id, turn_id, draft_number=1):
    with conn.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute(
            """
            SELECT draft.revision, draft.markdown, (
                SELECT array_agg(review.review_id ORDER BY review.review_id)
                FROM agent.conversation_variant_review AS review
                WHERE review.turn_id = draft.turn_id AND review.revision = draft.revision
            ) AS variant_review_ids
            FROM agent.conversation_draft_revision AS draft
            WHERE draft.world_id = %s AND draft.conversation_id = %s AND draft.turn_id = %s
              AND draft.draft_number = %s
            ORDER BY draft.revision DESC LIMIT 1
            """,
            (world_id, conversation_id, turn_id, draft_number),
        ).fetchone()
    if row is None:
        raise ApplicationStateNotFoundError("Conversation draft not found")
    if row["variant_review_ids"] is None:
        del row["variant_review_ids"]
    return row


def create_draft(conn, *, world_id, conversation_id, turn_id, markdown):
    """Called by turn completion only for an explicitly requested chat draft."""
    return create_drafts(conn, world_id=world_id, conversation_id=conversation_id,
                         turn_id=turn_id, passages=(markdown,))[0]


def create_drafts(conn, *, world_id, conversation_id, turn_id, passages):
    """Seed all alternatives atomically, preserving the producing answer and its order."""
    if (not isinstance(passages, (tuple, list)) or not passages
            or any(not isinstance(text, str) or not text.strip() for text in passages)):
        raise ValueError("Expected nonempty conversation drafts")
    with conn.cursor(row_factory=dict_row) as cursor:
        return cursor.execute(
            """
            WITH drafts AS (
                INSERT INTO agent.conversation_draft_revision
                    (world_id, conversation_id, turn_id, draft_number, revision, markdown)
                SELECT %s, %s, %s, ordinal, ordinal, body
                FROM unnest(%s::text[]) WITH ORDINALITY AS item(body, ordinal)
                RETURNING revision, markdown
            )
            SELECT revision, markdown FROM drafts ORDER BY revision
            """,
            (world_id, conversation_id, turn_id, list(passages)),
        ).fetchall()


def edit_draft(conn, *, world_id, conversation_id, turn_id, expected_revision, markdown, draft_number=1):
    """Serialize draft edits on the producing turn inside the caller's transaction."""
    scope = (world_id, conversation_id, turn_id)
    _lock_producer(conn, scope)
    current = open_draft(
        conn, world_id=world_id, conversation_id=conversation_id, turn_id=turn_id, draft_number=draft_number,
    )
    if current["revision"] != expected_revision:
        raise ApplicationStateConflictError("Conversation draft changed. Reopen it before editing.")
    if current["markdown"] == markdown:
        return current

    with conn.cursor(row_factory=dict_row) as cursor:
        return cursor.execute(
            """
            INSERT INTO agent.conversation_draft_revision
                (world_id, conversation_id, turn_id, draft_number, revision, markdown, created_at)
            -- Turn-wide revision IDs keep variant references unique. Compare only this draft above.
            SELECT %s, %s, %s, %s, max(revision) + 1, %s, clock_timestamp()
            FROM agent.conversation_draft_revision WHERE turn_id = %s
            RETURNING revision, markdown
            """,
            (*scope, draft_number, markdown, turn_id),
        ).fetchone()


def _lock_producer(conn, scope):
    turn = conn.execute(
        """
        SELECT turn_id FROM agent.turn
        WHERE world_id = %s AND conversation_id = %s AND turn_id = %s
        FOR UPDATE
        """,
        scope,
    ).fetchone()
    if turn is None:
        raise ApplicationStateNotFoundError("Conversation draft not found")


class DraftAddress(Closed):
    """Server-scoped address. Never use a model-supplied turn or World ID."""
    world_id: str = Field(min_length=1)
    conversation_id: UUID
    turn_id: UUID
    draft_number: Annotated[int, Field(strict=True, gt=0, le=2147483647)]

    def read(self, conn):
        row = open_draft(conn, **self.model_dump())
        if row.get("variant_review_ids"):
            raise ApplicationStateConflictError("Reviewed variants require their own editor")
        text = row["markdown"]
        version = DraftVersion(address=self, revision=row["revision"], content_sha256=sha256_utf8(text))
        return version, text


class DraftVersion(Closed):
    """Identity for one authorized edit. The caller owns access and Send scope."""
    address: DraftAddress
    revision: int = Field(strict=True, gt=0)
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    def equivalent(self, other):
        return (isinstance(other, DraftVersion) and self.address == other.address
                and self.content_sha256 == other.content_sha256)

    def outline(self, markdown):
        if sha256_utf8(markdown) != self.content_sha256:
            raise ApplicationStateConflictError("Draft text differs from the selected revision")
        # The database allocates revision IDs across the entire producing turn.
        return DocumentOutline.capture(self.address.turn_id, self.revision, markdown)

    def historical_text(self, conn):
        """Read an exact journal revision without claiming it is still current."""
        address = self.address
        with conn.cursor(row_factory=dict_row) as cursor:
            row = cursor.execute(
                """SELECT markdown FROM agent.conversation_draft_revision
                   WHERE world_id=%s AND conversation_id=%s AND turn_id=%s
                     AND draft_number=%s AND revision=%s""",
                (address.world_id, address.conversation_id, address.turn_id,
                 address.draft_number, self.revision),
            ).fetchone()
        if row is None or sha256_utf8(row["markdown"]) != self.content_sha256:
            raise ApplicationStateConflictError("Draft revision does not match its receipt")
        return row["markdown"]

    def locked_text(self, conn):
        address = self.address
        _lock_producer(conn, (address.world_id, address.conversation_id, address.turn_id))
        current, text = address.read(conn)
        if current != self:
            raise ApplicationStateConflictError("Draft changed after selection")
        return text
