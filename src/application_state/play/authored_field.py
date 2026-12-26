"""One Play prose field within the caller's authorized transaction.

The caller binds the original Send and owns the command journal. No pointer,
session lifecycle or Adventure operation is available through this interface.
"""
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from application_state.errors import ApplicationStateConflictError as Conflict
from . import repository, session_review
from .edition_service import _content, _coordinates, _locked_state
from .service import _admit_progress_payload


class PlayField(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    world_id: str
    run_id: UUID
    field: Literal["scene_note", "closing_reflections"]
    scene_id: str | None

    @model_validator(mode="after")
    def check_scene(self):
        if self.field == "scene_note":
            if not self.scene_id or not self.scene_id.startswith("scene:"):
                raise ValueError("A scene note requires a scene")
        elif self.scene_id is not None:
            raise ValueError("Closing reflections belong to the review")
        return self

    def read(self, conn):
        state = _locked_state(conn, *_coordinates(self.run_id, self.world_id))
        return _read(conn, state, self)


class FieldVersion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    address: PlayField
    run_revision: int = Field(strict=True, gt=0)
    review_revision: int = Field(strict=True, ge=0)
    edition_revision: int = Field(strict=True, ge=0)
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    text_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    present: bool = Field(strict=True)

    @property
    def counter(self):
        return "run_revision" if self.address.field == "scene_note" else "review_revision"

    def equivalent(self, other):
        """Only this field's owning revision can advance during an undo chain."""
        return self.model_copy(update={self.counter: getattr(other, self.counter)}) == other


def _read(conn, state, address):
    run, manifest = state[:2]
    content = _content(state, address.world_id)
    head = session_review._head(conn, run.run_id)
    status = head["status"] if head else "playing"
    if address.field == "scene_note":
        if status != "playing" or address.scene_id not in {s.scene_id for s in manifest.scenes}:
            raise Conflict("Expected a scene in an open Play session")
        value = run.progress["notes_by_element_id"].get(address.scene_id)
    else:
        if status != "ended":
            raise Conflict("Expected an ended session for closing reflections")
        value = head.get("final_thoughts", "")
    text = value if value is not None else ""
    return FieldVersion(address=address, run_revision=run.run_revision,
                        review_revision=head["revision"] if head else 0,
                        edition_revision=content.edition_revision, content_sha256=content.content_sha256,
                        text_sha256=sha256(text.encode()).hexdigest(), present=value is not None), text


def replace_field(conn, expected: FieldVersion, *, text: str | None, command_id: UUID):
    """Change only the addressed field. None restores an absent notes entry."""
    address = expected.address
    state = _locked_state(conn, *_coordinates(address.run_id, address.world_id))
    current, old = _read(conn, state, address)
    if current != expected:
        raise Conflict("The Play field changed after selection")
    if (not isinstance(command_id, UUID) or (text is not None and not isinstance(text, str))
            or text == (old if current.present else None)):
        raise Conflict("Expected a distinct Play field change")
    run, manifest = state[:2]
    if address.field == "scene_note":
        notes = run.progress["notes_by_element_id"].copy()
        if text is None:
            notes.pop(address.scene_id)
        else:
            notes[address.scene_id] = text
        progress = dict(run.progress, notes_by_element_id=notes)
        if _admit_progress_payload(progress, manifest, status_code=422, existing_progress=run.progress) != progress:
            raise Conflict("The edit would change other Play progress")
        updated = repository.cas_replace_progress(conn, run_id=run.run_id,
            expected_run_revision=current.run_revision, progress=progress, updated_at=repository.now_utc())
        if not updated:
            raise Conflict("Play progress changed")
        state = (updated, *state[1:])
    else:
        if text is None:
            raise Conflict("Closing reflections require text")
        command = session_review.ReviewCommand(action="save", expected_revision=current.review_revision,
            expected_run_revision=current.run_revision, expected_content_sha256=current.content_sha256,
            final_thoughts=text)
        session_review._commit_locked(conn, state, address.world_id, command_id, command, None)
    after, saved = _read(conn, state, address)
    if saved != (text or "") or after.present != (text is not None):
        raise Conflict("Unexpected Play field result")
    return after
