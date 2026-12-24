"""One APP transaction per authorized preparation. No Run or turn mutation."""

from collections.abc import Callable
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from threading import get_ident
from uuid import uuid4

from psycopg import Connection
from psycopg.pq import TransactionStatus
from psycopg.types.json import Jsonb
from pydantic import ValidationError

from application_state.errors import (
    ApplicationStateConflictError as Conflict,
    ApplicationStateIntegrityError,
)
from application_state.mechanics_revisions.purge import require_available_statblocks
from application_state.unit_of_work import checked_unit_of_work
from . import adoption, repository as repo, scene_templates as templates
from .access import guard
from .rulesets import DND5E_MANUAL_V1, ruleset_digest
from .scene_roster import EditedActorRemovalConflict, PrepareSceneRosterRequest, ResolvedRow
from .scene_template_types import CreateSceneTemplateRequest, SceneTemplateBinding
from .service import _require_integrity
from .types import (
    CombatEncounterDraft,
    CombatEncounterRecord,
    CombatEntity,
    SavedCombatMechanicsSnapshot,
)


def _fingerprint(actor):
    return templates.digest(actor.model_dump(mode="json"))


def _assemble(draft, rows, fingerprints):
    # Only previously generated actors belong to this operation. Keep manual rows
    # and surviving actors intact, including their current order and edited stats.
    grouped = {}
    by_id = {actor.id: actor for actor in draft.entities}
    if not fingerprints and by_id:
        raise Conflict("This card already has a manually prepared roster")
    for actor_id in fingerprints:
        actor = by_id.get(actor_id)
        if not actor or not isinstance(
            actor.mechanics_snapshot, SavedCombatMechanicsSnapshot
        ):
            raise Conflict(
                "A prepared actor was removed or unlinked. Review the roster"
            )
        key = actor.mechanics_snapshot.locator.statblock_id
        grouped.setdefault(key, []).append(actor)

    counts = {row.snapshot.locator.statblock_id: row.count for row in rows}
    remove = set()
    for key, actors in grouped.items():
        # Actor IDs are unordered JSON keys. Prefer keeping edited actors.
        actors.sort(key=lambda a: (_fingerprint(a) == fingerprints[a.id], a.order))
        for actor in actors[counts.get(key, 0) :]:
            if _fingerprint(actor) != fingerprints[actor.id]:
                raise EditedActorRemovalConflict(
                    "Reducing this roster would remove a manually edited actor"
                )
            remove.add(actor.id)
    if remove & {i for group in draft.groups for i in group.member_ids}:
        raise Conflict("Removing a grouped actor needs manual review")
    keep = [a for a in draft.entities if a.id not in remove]
    managed = {k: v for k, v in fingerprints.items() if k not in remove}
    names = {a.name for a in keep}
    order = max((a.order for a in keep), default=0)
    try:
        for row in rows:
            existing = grouped.get(row.snapshot.locator.statblock_id, [])
            if any(
                a.mechanics_snapshot.locator != row.snapshot.locator
                or a.mechanics_snapshot.draft_id != row.snapshot.draft_id
                for a in existing
            ):
                raise Conflict(
                    "Changing a saved mechanics revision needs manual review"
                )
            number = 0
            for _ in range(row.count - len(existing)):
                number += 1
                while f"{row.name} {number}" in names:
                    number += 1
                names.add(f"{row.name} {number}")
                order += 1
                actor = CombatEntity(
                    id=str(uuid4()),
                    name=f"{row.name} {number}",
                    order=order,
                    ac=row.ac,
                    hp=row.hp,
                    max_hp=row.hp,
                    mechanics_snapshot=row.snapshot,
                )
                keep.append(actor)
                managed[actor.id] = _fingerprint(actor)
        result = CombatEncounterDraft.model_validate(
            {**draft.model_dump(), "entities": keep}
        )
    except ValidationError as exc:
        raise Conflict(
            "Prepared roster exceeds encounter limits or conflicts with the current turn"
        ) from exc
    return result, managed


def _replay(conn, world_id, request, digest):
    from .scene_roster import PrepareSceneRosterResult

    prior = templates._row(
        conn,
        "SELECT * FROM combat.scene_roster_receipt WHERE operation_id=%s",
        (request.operation_id,),
    )
    if not prior:
        return None
    if prior["request_digest"] != digest:
        raise Conflict("Roster operation already has a different request")
    binding = templates._binding(
        templates._row(
            conn,
            "SELECT * FROM combat.scene_template WHERE encounter_id=%s",
            (prior["encounter_id"],),
        )
    )
    if (binding.world_id, binding.origin.document_id, binding.origin.scene_id) != (
        world_id,
        request.pin.document_id,
        request.pin.scene_id,
    ):
        raise ApplicationStateIntegrityError("Roster receipt belongs to another card")
    return PrepareSceneRosterResult(
        binding=binding,
        **{
            k: prior[k] for k in ("encounter_id", "revision", "roster_count", "outcome")
        },
    )


def _insert(conn, world_id, request, draft, now):
    intent = CreateSceneTemplateRequest(
        operation_id=request.operation_id,
        pin=request.pin,
        encounter={"title": request.title, "ruleset_id": DND5E_MANUAL_V1.config_id},
    )
    body = intent.model_dump(mode="json")
    pin = request.pin
    record = CombatEncounterRecord(
        encounter_id=uuid4(),
        world_id=world_id,
        revision=1,
        ruleset=DND5E_MANUAL_V1,
        ruleset_digest=ruleset_digest(DND5E_MANUAL_V1),
        draft=draft,
        created_at=now,
        updated_at=now,
    )
    binding = SceneTemplateBinding(
        world_id=world_id,
        encounter_id=record.encounter_id,
        origin=pin,
        operation_id=request.operation_id,
        request_digest=templates.digest({"world_id": world_id, "request": body}),
        created_at=now,
    )
    repo.insert_encounter(conn, record)
    conn.execute(
        """INSERT INTO combat.scene_template
        (encounter_id,world_id,document_id,scene_id,operation_id,request_digest,request,payload)
        VALUES(%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            record.encounter_id,
            world_id,
            pin.document_id,
            pin.scene_id,
            binding.operation_id,
            binding.request_digest,
            Jsonb(body),
            Jsonb(binding.model_dump(mode="json")),
        ),
    )
    templates.append_version(conn, record)
    return binding, record


def _receipt(conn, request, digest, result, actors):
    conn.execute(
        """INSERT INTO combat.scene_roster_receipt
        (operation_id,request_digest,encounter_id,revision,roster_count,outcome,actors)
        VALUES (%s,%s,%s,%s,%s,%s,%s)""",
        (
            request.operation_id,
            digest,
            result.encounter_id,
            result.revision,
            result.roster_count,
            result.outcome,
            Jsonb(actors),
        ),
    )


@dataclass
class _Guard:
    thread: int
    world_id: str
    request: PrepareSceneRosterRequest
    rows: tuple[ResolvedRow, ...]
    authorize: Callable[[], None]
    connection: Connection | None = None
    active: bool = True


_guarded: ContextVar[_Guard | None] = ContextVar("scene_roster_sources", default=None)


@contextmanager
def guarded_roster(*, world_id, request, authorize):
    """Acquire mechanics before the turn transaction and retain their guard through commit."""
    from .scene_roster import verified_sources

    request = PrepareSceneRosterRequest.model_validate(request.model_dump(mode="python"))
    with verified_sources(world_id=world_id, request=request, authorize=authorize) as rows:
        state = _Guard(get_ident(), world_id, request, rows, authorize)
        token = _guarded.set(state)
        try:
            yield request
        finally:
            state.active = False  # Invalidate copied contexts too.
            _guarded.reset(token)
            conn = state.connection
            if conn is not None and not conn.closed and conn.info.transaction_status != TransactionStatus.IDLE:
                # The caller inverted the scopes. Never release the source lock
                # with a still-committable write, even if it catches our error.
                conn.close()
                raise Conflict("The roster transaction must finish under the mechanics guard")


def prepare_in_transaction(conn, *, world_id, request, allow_replay=True):
    """Use only the exact source selection held by the enclosing owner."""
    from .scene_roster import PrepareSceneRosterResult, verify_card

    active = _guarded.get()
    if (not active or not active.active or active.thread != get_ident()
            or active.world_id != world_id or active.request != request
            or active.connection is not None or conn.info.transaction_status != TransactionStatus.INTRANS):
        raise Conflict("A guarded roster and active transaction are required")
    request, rows, authorize = active.request, active.rows, active.authorize

    digest = templates.digest(
        dict(world_id=world_id, request=request.model_dump(mode="json"))
    )
    authorize()
    active.connection = conn
    with conn.transaction():
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
            ("scene-template:" + str(request.operation_id),),
        )
        prior = _replay(conn, world_id, request, digest)
        if prior:
            if not allow_replay:
                raise Conflict("Another transaction already prepared this operation")
            return prior
        if conn.execute(
            """SELECT 1 FROM combat.scene_template WHERE operation_id=%s
            UNION ALL SELECT 1 FROM combat.scene_template_cancellation WHERE operation_id=%s""",
            (request.operation_id, request.operation_id),
        ).fetchone():
            raise Conflict(
                "This operation already identifies another encounter request"
            )
        verify_card(conn, world_id, request)
        require_available_statblocks(
            conn, (r.snapshot.locator.statblock_id for r in rows), wait=False
        )
        for row in rows:
            adoption._source_proof(conn, world_id, row.snapshot, row.origin)
        pin = request.pin
        owner = templates._row(
            conn,
            """SELECT * FROM combat.scene_template
            WHERE world_id=%s AND document_id=%s AND scene_id=%s""",
            (world_id, pin.document_id, pin.scene_id),
        )
        now = datetime.now(UTC)
        expected = request.expected
        if owner is None:
            if expected:
                raise Conflict("Expected a bound encounter on this card")
            draft, actors = _assemble(
                CombatEncounterDraft(title=request.title), rows, {}
            )
            authorize()
            binding, record = _insert(conn, world_id, request, draft, now)
            outcome = "created"
        else:
            binding = templates._binding(owner)
            if not expected or expected.encounter_id != binding.encounter_id:
                raise Conflict("Card encounter changed. Reopen the card")
            guard(
                conn,
                world_id=world_id,
                encounter_id=binding.encounter_id,
                scope=None,
                for_mutation=True,
            )
            conn.execute(
                "SELECT 1 FROM combat.encounter WHERE encounter_id=%s FOR UPDATE",
                (binding.encounter_id,),
            )
            record = repo.get_encounter(
                conn, world_id=world_id, encounter_id=binding.encounter_id
            )
            if (
                not isinstance(record, CombatEncounterRecord)
                or record.revision != expected.revision
            ):
                raise Conflict("Encounter changed or uses a custom combat profile")
            _require_integrity(record)
            templates._require_available_encounter_mechanics(conn, record, wait=False)
            previous = conn.execute(
                """SELECT actors FROM combat.scene_roster_receipt
                WHERE encounter_id=%s ORDER BY revision DESC LIMIT 1""",
                (record.encounter_id,),
            ).fetchone()
            draft, actors = _assemble(
                record.draft, rows, previous[0] if previous else {}
            )
            authorize()
            outcome = "reused"
            if draft != record.draft:
                record = repo.cas_replace_draft(
                    conn,
                    world_id=world_id,
                    encounter_id=record.encounter_id,
                    expected_revision=record.revision,
                    draft=draft.model_dump(mode="json", by_alias=True),
                    updated_at=now,
                )
                if not record:
                    raise Conflict("Encounter changed during preparation")
                outcome = "updated"
        result = PrepareSceneRosterResult(
            binding=binding,
            encounter_id=record.encounter_id,
            revision=record.revision,
            roster_count=len(record.draft.entities),
            outcome=outcome,
        )
        _receipt(conn, request, digest, result, actors)
        return result


def prepare(world_id, request, authorize):
    # An acknowledged command remains replayable if the card or source later changes.
    digest = templates.digest(
        dict(world_id=world_id, request=request.model_dump(mode="json"))
    )
    authorize()
    with checked_unit_of_work() as conn:
        prior = _replay(conn, world_id, request, digest)
        if prior:
            return prior
    with (
        guarded_roster(world_id=world_id, request=request, authorize=authorize) as checked,
        checked_unit_of_work() as conn,
    ):
        return prepare_in_transaction(conn, world_id=world_id, request=checked)
