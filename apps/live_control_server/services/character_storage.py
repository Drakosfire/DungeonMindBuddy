"""Private character drafts and decision log. Call only after owner authorization."""

from datetime import datetime, timezone
import json
from typing import Callable, Annotated
from uuid import UUID

from psycopg.types.json import Jsonb
from pydantic import Field

from application_state.errors import (
    ApplicationStateConflictError as Conflict,
    ApplicationStateIntegrityError as Corrupt,
    ApplicationStateNotFoundError as Missing,
    ApplicationStateValidationError as Invalid,
)
from application_state.unit_of_work import checked_unit_of_work
from contracts.character_interpretation import CharacterReading, Name, Record
from .character_review import Acceptance, Correction, History, Original, accept, replay


class Pin(Record):
    world_id: Name
    native_world_id: Name
    pc_id: Name
    revision: Annotated[int, Field(gt=0, le=2147483647)]
    owner_id: Name

    def params(self):
        return (
            self.world_id,
            self.native_world_id,
            self.pc_id,
            self.revision,
            self.owner_id,
        )


_SCOPE = (
    "world_id=%s AND native_world_id=%s AND pc_id=%s AND revision=%s AND owner_id=%s"
)


def _load(cls, value):
    try:
        return cls.model_validate_json(json.dumps(value))
    except ValueError:
        raise Corrupt("Character history is unreadable") from None


def _source(conn, pin):
    row = conn.execute(
        "SELECT digest FROM public.player_sheet_revision WHERE world_id=%s AND native_world_id=%s AND pc_id=%s AND revision=%s",
        pin.params()[:4],
    ).fetchone()
    if not row:
        raise Missing("Unknown player revision")
    return row[0]


def _validate(pin, digest, original):
    source = original.reading.evidence.source
    if (
        source.managed_world,
        source.native_world,
        source.pc,
        source.revision,
        source.sha256,
    ) != (*pin.params()[:4], digest):
        raise Conflict("Sheet source changed. Reopen Players.")


def _has_null(value):
    if isinstance(value, dict):
        return any(_has_null(k) or _has_null(v) for k, v in value.items())
    if isinstance(value, list):
        return any(map(_has_null, value))
    return isinstance(value, str) and "\0" in value


def _json(record):
    data = record.model_dump(mode="json", by_alias=True)
    if _has_null(data):
        raise Invalid("Invalid null character in reading")
    return Jsonb(data)


def stage(pin: Pin, original: Original, *, recheck: Callable[[], None]) -> str:
    """Cache a server-generated preview. No automatic acceptance."""
    base = original.base
    with checked_unit_of_work() as conn:
        _validate(pin, _source(conn, pin), original)
        conn.execute(
            "INSERT INTO public.character_draft "
            "(world_id,native_world_id,pc_id,revision,owner_id,base,original) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
            (*pin.params(), base, _json(original)),
        )
        recheck()
    return base


def _history(conn, pin, *, base=None, version=None, preview=False):
    rows = conn.execute(
        f"SELECT base,version,decision FROM public.character_decision WHERE {_SCOPE} ORDER BY sequence",
        pin.params(),
    ).fetchall()
    if version is not None:
        end = next((i + 1 for i, row in enumerate(rows) if row[1] == version), None)
        if end is None:
            raise Missing("Unknown reading version")
        rows = rows[:end]
    if (
        preview
        and base is not None
        and rows
        and rows[-1][0] != base
        and version is None
    ):
        rows = []
    if rows:
        if base is not None and base != rows[-1][0]:
            raise Conflict("Draft changed. Review the earlier corrections.")
        base = rows[-1][0]
    if base is None:
        return None
    row = conn.execute(
        f"SELECT original FROM public.character_draft WHERE {_SCOPE} AND base=%s",
        (*pin.params(), base),
    ).fetchone()
    if not row:
        raise Missing("Unknown reading draft")
    original = _load(Original, row[0])
    _validate(pin, _source(conn, pin), original)
    if original.base != base:
        raise Corrupt("Reading draft mismatch")
    decisions = tuple(_load(Acceptance, r[2]) for r in rows)
    for i, decision in enumerate(decisions):
        if (
            decision.author != pin.owner_id
            or rows[i][0] != base
            or decision.previous != (rows[i - 1][1] if i else None)
        ):
            raise Corrupt("Reading lineage mismatch")
    history = History(original=original, decisions=decisions)
    try:
        reading = replay(history)
    except ValueError:
        raise Corrupt("Cannot replay the stored reading") from None
    if rows and reading.interpretation.version != rows[-1][1]:
        raise Corrupt("Accepted version mismatch")
    return history, reading


def load(
    pin: Pin, *, version: str | None = None, base: str | None = None
) -> tuple[History, CharacterReading] | None:
    """Default to the latest accepted version. A draft must be requested explicitly."""
    with checked_unit_of_work() as conn:
        return _history(conn, pin, base=base, version=version, preview=True)


def publish(
    pin: Pin,
    *,
    base: str,
    expected: str | None,
    operation_id: UUID,
    changes: tuple[Correction, ...],
    recheck: Callable[[], None],
) -> CharacterReading:
    with checked_unit_of_work() as conn:
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
            ("players:" + pin.world_id,),
        )
        prior = conn.execute(
            "SELECT pc_id,revision,version,decision FROM public.character_decision "
            "WHERE world_id=%s AND native_world_id=%s AND owner_id=%s AND operation_id=%s",
            (pin.world_id, pin.native_world_id, pin.owner_id, operation_id),
        ).fetchone()
        if prior:
            old = _load(Acceptance, prior[3])
            if (prior[0], prior[1], old.base, old.previous, old.changes) != (
                pin.pc_id,
                pin.revision,
                base,
                expected,
                changes,
            ):
                raise Conflict("This review operation already has a different result")
            _, reading = _history(conn, pin, version=prior[2])
        else:
            history, current = _history(conn, pin, base=base)
            if not any(span.text.strip() for span in current.evidence.spans):
                raise Invalid("Review visible source text before accepting this reading.")
            if expected != (
                current.interpretation.version if history.decisions else None
            ):
                raise Conflict("Review changed. Reload the latest reading.")
            if history.decisions and not changes:
                raise Invalid("This reading is already accepted. Supply a correction.")
            else:
                try:
                    updated, reading = accept(
                        history,
                        author=pin.owner_id,
                        when=datetime.now(timezone.utc),
                        expected=expected,
                        base=base,
                        changes=changes,
                    )
                except ValueError:
                    raise Invalid(
                        "Check correction targets and supporting evidence."
                    ) from None
                conn.execute(
                    "INSERT INTO public.character_decision "
                    "(world_id,native_world_id,pc_id,revision,owner_id,base,sequence,version,operation_id,decision) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (
                        *pin.params(),
                        base,
                        len(updated.decisions),
                        reading.interpretation.version,
                        operation_id,
                        _json(updated.decisions[-1]),
                    ),
                )
        recheck()
        return reading


def inventory(scope, owner_id: str):
    """One read snapshot. Never read PDF bytes or materialize a roster of readings."""
    with checked_unit_of_work() as conn:
        rows = conn.execute(
            """
            SELECT s.pc_id, s.revision, s.digest, s.sheet->>'name', s.sheet->>'level',
                   a.version, d.base, jsonb_array_length(d.original->'exceptions'),
                   jsonb_array_length(d.original->'reading'->'interpretation'->'unresolved')
            FROM public.player_sheet_revision s
            LEFT JOIN LATERAL (
                SELECT base, version FROM public.character_decision
                WHERE world_id=s.world_id AND native_world_id=s.native_world_id
                  AND pc_id=s.pc_id AND revision=s.revision AND owner_id=%s
                ORDER BY sequence DESC LIMIT 1
            ) a ON true
            LEFT JOIN LATERAL (
                SELECT base, original FROM public.character_draft
                WHERE world_id=s.world_id AND native_world_id=s.native_world_id
                  AND pc_id=s.pc_id AND revision=s.revision AND owner_id=%s
                  AND (a.base IS NULL OR base=a.base)
                ORDER BY created_at DESC, base LIMIT 1
            ) d ON true
            WHERE s.world_id=%s AND s.native_world_id=%s
            ORDER BY s.pc_id, s.revision DESC
            """,
            (owner_id, owner_id, *scope.params()),
        ).fetchall()
    return [
        dict(pc_id=pc, revision=rev, digest=digest, name=name, level=level,
             version=version, base=base, exceptions=exceptions, unresolved=unresolved)
        for pc, rev, digest, name, level, version, base, exceptions, unresolved in rows
    ]
