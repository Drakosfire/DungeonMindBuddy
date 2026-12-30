"""Private GM snapshots. Only call after owner and graph binding verification."""

from contextlib import contextmanager
from datetime import datetime
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID

from psycopg.errors import LockNotAvailable, ObjectNotInPrerequisiteState
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field

from .cli import assert_connection_at_head
from .engine import connect
from .errors import (
    ApplicationStateConflictError,
    ApplicationStateIntegrityError,
    ApplicationStateValidationError,
)
from .unit_of_work import checked_unit_of_work

Text = Annotated[str, Field(max_length=256)]
Name = Annotated[str, Field(min_length=1, max_length=256)]
Number = Annotated[int, Field(strict=True, ge=-99999, le=99999)]
Count = Annotated[int, Field(strict=True, ge=0, le=999999)]
Ability = Literal["str", "dex", "con", "int", "wis", "cha"]


class Record(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


class StartingScores(Record):
    """Private observations tied to one assignment program and sheet revision."""

    program: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    method: Literal["array", "budget", "roll"]
    domain: Name
    base: dict[Name, Count] = Field(min_length=1, max_length=40)
    delta: dict[Name, Count] = Field(min_length=1, max_length=40)
    rolls: list[Annotated[list[Count], Field(min_length=1, max_length=100)]] | None = Field(
        default=None, min_length=1, max_length=40, exclude_if=lambda v: v is None
    )


class TrainingAward(Record):
    source: Name
    rank: Count
    witness: Text
    selected: list[Name] = Field(min_length=1, max_length=80)


class TrainingGrants(Record):
    program: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    awards: list[TrainingAward] = Field(max_length=80)


class StartingSkills(Record):
    """Selected keys only. The admitted worker derives contributions per revision."""

    program: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    owner: Name
    domain: Name
    selected: list[Name] = Field(min_length=1, max_length=40)
    grants: TrainingGrants | None = Field(default=None, exclude_if=lambda v: v is None)


class ElectivePick(Record):
    source: Name
    rank: Count
    choice: Name
    variant: Name | None = Field(default=None, exclude_if=lambda v: v is None)
    increase: dict[Ability, Count] | None = Field(default=None, min_length=1, exclude_if=lambda v: v is None)
    # Only observations made at this award can establish its prerequisites.
    scores: dict[Ability, Count] = Field(default_factory=dict, exclude_if=lambda v: not v)


class ElectiveChoices(Record):
    # In acquisition order after the initial level. Never store derived totals.
    gains: list[Literal["fixed"] | Annotated[int, Field(strict=True, gt=0, le=65535)]] | None = Field(
        default=None, min_length=1, max_length=19, exclude_if=lambda v: v is None
    )
    advances: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")] | None = Field(default=None, exclude_if=lambda v: v is None)
    program: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    owner: Name
    domain: Name
    species: Name
    choices: list[ElectivePick] = Field(max_length=80)


class EntryObservation(Record):
    rank: Annotated[int, Field(strict=True, ge=2, le=20)]
    scores: dict[Ability, Count] = Field(min_length=1)


class ClassPath(Record):
    """Order by total level. Only directly reported facts belong here."""

    order: list[Name] = Field(min_length=2, max_length=20)
    observations: list[EntryObservation] = Field(default_factory=list, max_length=19)


class SpellRoster(Record):
    """Positive observations from one class at a single local level."""

    program: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    rank: Annotated[int, Field(strict=True, ge=1, le=20)]
    cantrips: list[Name] = Field(max_length=32)
    prepared: list[Name] = Field(min_length=1, max_length=64)
    collection: list[Name] | None = Field(
        default=None, min_length=1, max_length=512, exclude_if=lambda v: v is None
    )


class FeatureChoices(Record):
    """Positive observations only. Eligibility and effects are never stored here."""

    model_config = ConfigDict(str_strip_whitespace=False)
    program: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    picks: dict[Name, Annotated[list[Name], Field(min_length=1, max_length=64)]] = Field(
        min_length=1, max_length=128
    )


class Sheet(Record):
    equipment_choices: FeatureChoices | None = Field(default=None, exclude_if=lambda v: v is None)
    feature_choices: FeatureChoices | None = Field(default=None, exclude_if=lambda v: v is None)
    spell_rosters: dict[Name, SpellRoster] = Field(default_factory=dict, max_length=20, exclude_if=lambda v: not v)
    class_path: ClassPath | None = Field(default=None, exclude_if=lambda v: v is None)
    name: Name
    player: Text = ""
    classes: Text = ""
    # Omitted observations must preserve pre-existing serialized retries.
    elective_choices: ElectiveChoices | None = Field(default=None, exclude_if=lambda v: v is None)
    starting_skills: StartingSkills | None = Field(default=None, exclude_if=lambda v: v is None)
    starting_scores: StartingScores | None = Field(default=None, exclude_if=lambda v: v is None)
    starting_class: Name | None = Field(default=None, exclude_if=lambda v: v is None)
    subclasses: dict[Name, Name] = Field(default_factory=dict, max_length=20, exclude_if=lambda v: not v)
    level: Annotated[int, Field(strict=True, ge=1, le=20)] | None
    species: Text = ""
    background: Text = ""
    ac: Count | None = None
    max_hp: Count | None = None
    current_hp: Count | None = None
    initiative: Number | None = None
    speed: Text = ""
    proficiency: Number | None = None
    abilities: dict[Ability, Count | None] = Field(default_factory=dict)
    saves: dict[Ability, Number | None] = Field(default_factory=dict)
    skills: dict[Name, Number | None] = Field(default_factory=dict, max_length=40)
    senses: dict[Name, Count | None] = Field(default_factory=dict, max_length=10)
    attacks: str = Field(default="", max_length=8000)
    spellcasting: str = Field(default="", max_length=16000)
    inventory: str = Field(default="", max_length=8000)
    gold: Count | None = None
    extraction: Literal["widgets", "luna", "manual"]


class Scope(Record):
    world_id: Name
    native_world_id: Name

    def params(self):
        return self.world_id, self.native_world_id


class Snapshot(Record):
    pc_id: Name
    revision: int
    operation_id: UUID
    digest: str
    sheet: Sheet
    created_at: datetime


_COLUMNS = "pc_id, revision, operation_id, digest, sheet, created_at"
_SCOPE = "world_id = %s AND native_world_id = %s"


def _snapshot(row):
    return Snapshot(**dict(zip(_COLUMNS.split(", "), row, strict=True)))


def history(scope: Scope, pc_id: str | None = None) -> list[Snapshot]:
    """Latest per PC for roster reads, otherwise all revisions of one PC."""
    with checked_unit_of_work() as conn:
        if pc_id is None:
            rows = conn.execute(
                f"SELECT DISTINCT ON (pc_id) {_COLUMNS} FROM public.player_sheet_revision "
                f"WHERE {_SCOPE} ORDER BY pc_id, revision DESC",
                scope.params(),
            )
        else:
            rows = conn.execute(
                f"SELECT {_COLUMNS} FROM public.player_sheet_revision "
                f"WHERE {_SCOPE} AND pc_id = %s ORDER BY revision DESC",
                (*scope.params(), pc_id),
            )
        return [_snapshot(row) for row in rows]


def source(scope: Scope, pc_id: str, revision: int) -> bytes | None:
    with checked_unit_of_work() as conn:
        row = conn.execute(
            "SELECT digest, pdf FROM public.player_sheet_revision "
            "JOIN public.player_sheet_source USING (world_id, native_world_id, digest) "
            f"WHERE {_SCOPE} AND pc_id = %s AND revision = %s",
            (*scope.params(), pc_id, revision),
        ).fetchone()
    if not row:
        return None
    if sha256(row[1]).hexdigest() != row[0]:
        raise ApplicationStateIntegrityError("Player PDF digest mismatch")
    return row[1]


def append(
    scope: Scope,
    *,
    pc_id: str,
    expected: int,
    operation_id: UUID,
    sheet: Sheet,
    pdf: bytes,
) -> Snapshot:
    """Serialize short writes per World. Revision N always supersedes N-1."""
    if not pdf.startswith(b"%PDF-") or len(pdf) > 20 * 1024 * 1024:
        raise ApplicationStateValidationError("Expected a PDF of at most 20 MiB")
    digest = sha256(pdf).hexdigest()
    values = (*scope.params(), pc_id, expected + 1, operation_id, digest)
    if (
        not pc_id.strip()
        or pc_id.strip() != pc_id
        or len(pc_id) > 256
        or not 0 <= expected < 2147483647
    ):
        raise ApplicationStateValidationError("Invalid player identity or revision")
    with checked_unit_of_work() as conn:
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            ("players:" + scope.world_id,),
        )
        prior = conn.execute(
            f"SELECT {_COLUMNS} FROM public.player_sheet_revision WHERE {_SCOPE} AND operation_id = %s",
            (*scope.params(), operation_id),
        ).fetchone()
        if prior:
            saved = _snapshot(prior)
            if (saved.pc_id, saved.revision, saved.digest, saved.sheet) != (
                pc_id,
                expected + 1,
                digest,
                sheet,
            ):
                raise ApplicationStateConflictError(
                    "This save ID was used for a different sheet"
                )
            return saved
        current = conn.execute(
            f"SELECT max(revision) FROM public.player_sheet_revision WHERE {_SCOPE} AND pc_id = %s",
            (*scope.params(), pc_id),
        ).fetchone()[0]
        if (current or 0) != expected:
            raise ApplicationStateConflictError(
                "Sheet changed. Reload the current revision before saving."
            )
        conn.execute(
            "INSERT INTO public.player_sheet_source (world_id, native_world_id, digest, pdf) "
            "VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
            (*scope.params(), digest, pdf),
        )
        row = conn.execute(
            "INSERT INTO public.player_sheet_revision "
            "(world_id,native_world_id,pc_id,revision,operation_id,digest,sheet) "
            f"VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING {_COLUMNS}",
            (*values, Jsonb(sheet.model_dump(mode="json"))),
        ).fetchone()
        return _snapshot(row)


@contextmanager
def reserve(scope: Scope, operation_id: UUID, request_hash: str):
    """Commit before graph I/O so even an interrupted save pins its inputs."""
    key = (*scope.params(), operation_id)
    with connect() as conn:
        assert_connection_at_head(conn)
        # ON CONFLICT replay must also stop before graph dispatch.
        try:
            conn.execute(
                "INSERT INTO public.player_sheet_save (world_id, native_world_id, operation_id, request_hash) "
                "SELECT %s,%s,%s,%s FROM workspace.check_world_write(%s, false) ON CONFLICT DO NOTHING",
                (*key, request_hash, scope.world_id),
            )
        except (LockNotAvailable, ObjectNotInPrerequisiteState) as exc:
            raise ApplicationStateConflictError("World is being removed.") from exc
        row = conn.execute(
            # Extend the shared transaction lock into a session lock before
            # commit. Closing this dedicated connection releases it on all exits.
            f"SELECT request_hash, pg_try_advisory_lock_shared(hashtextextended('buddy-world:' || world_id, 0)) "
            f"FROM public.player_sheet_save WHERE {_SCOPE} AND operation_id = %s",
            key,
        ).fetchone()
        if not row or row[0] != request_hash:
            raise ApplicationStateConflictError(
                "This save ID already belongs to another request."
            )
        if not row[1]:
            raise ApplicationStateConflictError("World is being removed.")
        conn.commit()
        yield
