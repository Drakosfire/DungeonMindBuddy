"""Direct GM revisions. No synthetic turns, model calls or changes to original chats."""

import json
from typing import Literal
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb
from pydantic import model_validator

from .creative_decisions import Choice, Decision, Exclusion, Hash, Scope
from .creative_store import Authorize, current
from .native_statement_input import Strict, digest


class Edit(Strict):
    expected: Hash
    operation: Literal["correct", "supersede", "undo", "forget"]
    replacement: Choice | Exclusion | None = None

    @model_validator(mode="after")
    def validate_change(self):
        if (self.operation in ("correct", "supersede")) != (
            self.replacement is not None
        ):
            raise ValueError("Replacement does not match operation")
        return self


def apply(conn, scope: Scope, adoption: UUID, authorize: Authorize, edit: Edit):
    """Serialize with chat changes. Revalidate the whole lineage even for Undo."""
    scope = Scope.model_validate(scope)
    edit = Edit.model_validate(edit)
    with conn.transaction():
        row = conn.execute(
            """
            SELECT r.turn_id,r.payload,r.gm_edits FROM agent.creative_revision r
            JOIN agent.creative_origin o USING (turn_id,world_id)
            WHERE r.world_id=%s AND o.scope_sha256=%s AND r.adoption_id=%s
              AND NOT r.superseded FOR UPDATE OF r
            """,
            (scope.world, digest(scope), adoption),
        ).fetchone()
        old = current(conn, scope, adoption, authorize) if row else None
        if old is None or digest(old) != edit.expected:
            raise ValueError("Unavailable or stale GM decision")

        head, original, history = row
        # Each change records the position that Undo should restore next.
        # Position zero means the chat decision. Undo never toggles a stale edit.
        back = len(history)
        replacement = edit.replacement
        if edit.operation == "undo":
            target = history[-1]["back"] if history else None
            if target is None:
                raise ValueError("No GM edit to undo")
            prior = history[target - 1]["decision"] if target else original
            replacement = Decision.model_validate_json(json.dumps(prior)).choice
            back = history[target - 1]["back"] if target else None
        if edit.operation != "forget" and replacement is None:
            raise ValueError("Cannot restore a forgotten decision")
        new = Decision(sources=old.sources, choice=replacement, edit_id=uuid4())
        entry = dict(
            operation=edit.operation,
            previous=edit.expected,
            back=back,
            decision=new.model_dump(mode="json"),
        )
        result = conn.execute(
            """
            UPDATE agent.creative_revision
               SET gm_edits=gm_edits || jsonb_build_array(%s::jsonb ||
                   jsonb_build_object('at',clock_timestamp()))
             WHERE turn_id=%s AND NOT superseded
               AND COALESCE(gm_edits->-1->'decision',payload)=%s
            """,
            (Jsonb(entry), head, Jsonb(old.model_dump(mode="json"))),
        )
        if result.rowcount != 1:
            raise ValueError("Unavailable or stale GM decision")
        return new
