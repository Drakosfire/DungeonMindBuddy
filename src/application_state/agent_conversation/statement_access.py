"""Minimal authority inputs for display of previously saved statement answers."""

from pydantic import BaseModel, ConfigDict, ValidationError

from .native_statement_input import NativeStatementContextReceiptV1


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    source_artifact_id: str
    source_revision_id: str
    source_body_sha256: str
    logical_source: dict[str, str]


class StatementAccess(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    managed_world_id: str
    native_world_id: str
    binding_version: int
    role: str
    supports: list[Source]

    @classmethod
    def from_frame(cls, frame):
        return cls(
            managed_world_id=frame.managed_world_id, native_world_id=frame.native_world_id,
            binding_version=frame.binding_version, role=frame.role,
            supports=[
                Source(source_artifact_id=s.source_artifact_id, source_revision_id=s.source_revision_id,
                       source_body_sha256=s.source_body_sha256, logical_source=s.payload["clause"]["logical_source"])
                for s in frame.supports
            ],
        )


# Message reads must never load the receipt, execution, passages or answer
# context into the application. Project only the keys of native answers.
MESSAGE_ACCESS = """CASE WHEN t.completion->>'schema' = 'dmb_native_statement_completion_v1'
    THEN (SELECT jsonb_build_object(
        'managed_world_id', f->'managed_world_id', 'native_world_id', f->'native_world_id',
        'binding_version', f->'binding_version', 'role', f->'role',
        'supports', CASE WHEN jsonb_typeof(f->'supports')='array' THEN
            (SELECT COALESCE(jsonb_agg(jsonb_build_object(
                'source_artifact_id', s->'source_artifact_id',
                'source_revision_id', s->'source_revision_id',
                'source_body_sha256', s->'source_body_sha256',
                'logical_source', s#>'{payload,clause,logical_source}'
            )), '[]'::jsonb) FROM jsonb_array_elements(f->'supports') s) END
    ) FROM (SELECT t.graph_context_receipt->'frame' AS f) selected)
    END AS statement_access"""


def message_inputs(page):
    inputs = {}
    for row in page:
        if row["statement_access"] is not None:
            try:
                access = StatementAccess.model_validate(row["statement_access"])
            except ValidationError:
                access = None
            inputs[str(row["turn_id"])] = access
    return inputs


def turn_inputs(turns):
    inputs = {}
    for turn in turns:
        base = getattr(getattr(turn, "base_projection", None), "turn", turn)
        receipt = getattr(base, "graph_context_receipt", None)
        if isinstance(receipt, NativeStatementContextReceiptV1):
            inputs[str(base.turn_id)] = StatementAccess.from_frame(receipt.frame)
    return inputs


def protect(rows, inputs, authorize):
    """Filter only display rows, outside the history snapshot. Missing access denies."""
    if not inputs:
        return
    valid = {key: access for key, access in inputs.items() if access is not None}
    allowed = authorize(valid) if authorize and valid else set()
    for row in rows:
        key = row["turn_id"]
        if key in inputs and key not in allowed:
            row["assistant_text"] = (
                "This answer is unavailable because its sources could not be verified."
                if row["status"] == "completed" else None
            )
            row.pop("citation_preview", None)
            if "attachments" in row:
                row["attachments"] = []


class DialogueAccess:
    """Collect identifiers during projection. Recheck access after closing APP storage."""

    def __init__(self):
        self.inputs = {}

    def collect(self, turn):
        self.inputs.update(turn_inputs([turn]))

    def visible_pairs(self, pairs, authorize):
        if not self.inputs:
            return pairs
        allowed = authorize(self.inputs) if authorize else set()
        denied = self.inputs.keys() - allowed
        return [pair for pair in pairs if pair.get("turn_id") not in denied]
