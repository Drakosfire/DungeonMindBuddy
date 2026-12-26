"""Prepared participant prose in the caller's authorized command transaction."""
from hashlib import sha256
import json
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from application_state.errors import ApplicationStateConflictError as Conflict
from . import repository
from .access import guard
from .service import _now, _require_integrity


class CombatNote(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    world_id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,62}$")
    encounter_id: UUID
    participant_id: str = Field(min_length=1, max_length=128)
    field: Literal["notes"]

    def read(self, conn):
        return _version(self, _load(conn, self))


class NoteVersion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    address: CombatNote
    revision: int = Field(strict=True, gt=0)
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    text_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    def equivalent(self, other):
        """Compare restored content across the revisions of a verified Undo chain."""
        return self.model_copy(update={"revision": other.revision}) == other


def _load(conn, address):
    keys = dict(world_id=address.world_id, encounter_id=address.encounter_id)
    record = repository.get_encounter(conn, **keys)
    if record is None:
        raise Conflict("The prepared encounter is unavailable")
    guard(conn, **keys, for_mutation=True)
    _require_integrity(record)
    return record


def _version(address, record):
    row = next((item for item in record.draft.entities if item.id == address.participant_id), None)
    if row is None:
        raise Conflict("The selected participant is unavailable")
    payload = record.model_dump(mode="json", by_alias=True, exclude={"revision", "updated_at"})
    # Hash the target text separately so adjacent receipts can prove that every
    # other field, including row order and sibling notes, stayed unchanged.
    next(item for item in payload["draft"]["entities"] if item["id"] == row.id).pop("notes")
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return NoteVersion(address=address, revision=record.revision,
                       content_sha256=sha256(encoded).hexdigest(),
                       text_sha256=sha256(row.notes.encode()).hexdigest()), row.notes


def replace_note(conn, expected: NoteVersion, *, text: str):
    """The caller owns journal and rollback. The existing CAS also versions scene templates."""
    address = expected.address
    record = _load(conn, address)
    current, old = _version(address, record)
    if current != expected:
        raise Conflict("The encounter changed after selection")
    if not isinstance(text, str) or text == old or "\x00" in text:
        raise Conflict("Expected a distinct participant note")
    draft = record.draft.model_dump(mode="json", by_alias=True)
    next(item for item in draft["entities"] if item["id"] == address.participant_id)["notes"] = text
    type(record.draft).model_validate(draft)
    saved = repository.cas_replace_draft(
        conn, world_id=address.world_id, encounter_id=address.encounter_id,
        expected_revision=current.revision, draft=draft, updated_at=_now())
    if saved is None:
        raise Conflict("The encounter changed before the notes could be saved")
    _require_integrity(saved)
    return _version(address, saved)
