"""Durable, owner-bound Harness image preparations; no provider calls."""

from collections.abc import Callable
from contextlib import nullcontext
from datetime import datetime, timezone
from uuid import UUID
from psycopg import sql
from psycopg.types.json import Jsonb

from application_state import media
from application_state.agent_conversation.service import _lock_pointer, _ready_dsn
from application_state.build_proposal.service import _require_origin_claim
from application_state.build_proposal.types import (
    BuildImagePreparation,
    BuildProposalBasis,
    BuildProposalReservation,
)
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateNotFoundError,
)
from application_state.unit_of_work import unit_of_work


class BuildImageService:
    def prepare(
        self, reservation: BuildProposalReservation, owner: str, prompt: str, alt: str, *, writer_proof=None, purpose=None
    ) -> BuildImagePreparation:
        world = reservation.basis.world_id
        with unit_of_work(_ready_dsn()) as conn:
            pointer = _lock_pointer(conn, world)
            _require_origin_claim(conn, reservation)
            if (
                pointer.active_conversation_id != reservation.conversation_id
                or pointer.revision != reservation.expected_pointer_revision
            ):
                raise ApplicationStateConflictError("The World conversation changed")
            row = conn.execute(
                "SELECT payload FROM agent.build_proposal WHERE world_id=%s AND action_id=%s FOR UPDATE",
                (world, reservation.idempotency_key),
            ).fetchone()
            if row:
                previous = BuildImagePreparation.model_validate(row[0])
                if (
                    previous.reservation.model_dump(
                        exclude={"origin": {"broker_operation_id"}}
                    )
                    != reservation.model_dump(
                        exclude={"origin": {"broker_operation_id"}}
                    )
                    or previous.owner_id != owner
                    or previous.prompt != prompt
                    or previous.alt != alt
                    or previous.purpose != purpose
                    or previous.writer_proof != writer_proof
                ):
                    raise ApplicationStateConflictError(
                        "Image preparation key has a different request"
                    )
                return previous
            sequence = conn.execute(
                "SELECT next_turn_sequence FROM agent.conversation WHERE world_id=%s AND conversation_id=%s",
                (world, reservation.conversation_id),
            ).fetchone()
            if not sequence:
                raise ApplicationStateNotFoundError("World conversation unavailable")
            now = datetime.now(timezone.utc)
            result = BuildImagePreparation(
                action_id=reservation.idempotency_key,
                reservation=reservation,
                request_fingerprint=reservation.fingerprint,
                owner_id=owner,
                revision=1,
                after_turn_sequence=sequence[0] - 1,
                created_at=now,
                updated_at=now,
                prompt=prompt,
                alt=alt,
                purpose=purpose,
                writer_proof=writer_proof,
            )
            conn.execute(
                "INSERT INTO agent.build_proposal(action_id,world_id,conversation_id,idempotency_key,revision,payload) VALUES(%s,%s,%s,%s,1,%s)",
                (
                    result.action_id,
                    world,
                    reservation.conversation_id,
                    reservation.idempotency_key,
                    Jsonb(result.model_dump(mode="json")),
                ),
            )
            return result

    def get(self, action_id: UUID, owner: str) -> BuildImagePreparation:
        with unit_of_work(_ready_dsn()) as conn:
            row = conn.execute(
                "SELECT payload FROM agent.build_proposal WHERE action_id=%s AND payload->>'schema_version'='dmb_build_image_preparation_v2' AND payload->>'owner_id'=%s",
                (action_id, owner),
            ).fetchone()
        if row is None:
            raise ApplicationStateNotFoundError("Image preparation unavailable")
        return BuildImagePreparation.model_validate(row[0])

    def list(
        self, world: str, conversation_id: UUID, owner: str
    ) -> list[BuildImagePreparation]:
        with unit_of_work(_ready_dsn()) as conn:
            rows = conn.execute(
                "SELECT payload FROM agent.build_proposal WHERE world_id=%s AND conversation_id=%s AND payload->>'schema_version'='dmb_build_image_preparation_v2' AND payload->>'owner_id'=%s ORDER BY payload->>'created_at',action_id",
                (world, conversation_id, owner),
            ).fetchall()
        return [BuildImagePreparation.model_validate(row[0]) for row in rows]

    def resolve_conversation_image(
        self,
        owner: str,
        *,
        asset_owner: str,
        conversation_id: UUID,
        before_sequence: int,
        basis: BuildProposalBasis,
        conn=None,
    ) -> tuple[UUID, str] | None:
        """Resolve the last completed direction before this turn, with no older fallback."""
        latest_direction = sql.SQL("""
            SELECT p.action_id
            FROM agent.turn t
            JOIN agent.build_proposal p
              ON p.world_id = t.world_id AND p.conversation_id = t.conversation_id
             AND p.action_id::text = t.completion->>'action_id'
             AND p.payload #>> '{reservation,origin,durable_turn_id}' = t.turn_id::text
            WHERE t.world_id = %s AND t.conversation_id = %s AND t.sequence < %s
              AND t.status = 'completed' AND t.surface_id = 'build'
              AND t.completion->>'schema' = 'dmb_build_image_preparation_completion_v1'
              AND p.payload->>'schema_version' = 'dmb_build_image_preparation_v2'
              AND p.payload->>'owner_id' = %s
            ORDER BY t.sequence DESC
            LIMIT 1
        """)
        return self._resolve_generated_asset(
            latest_direction, (basis.world_id, conversation_id, before_sequence, owner),
            owner=owner, asset_owner=asset_owner, conversation_id=conversation_id, basis=basis, conn=conn,
        )

    def resolve_generated_asset(
        self,
        action_id: UUID,
        owner: str,
        *,
        asset_owner: str,
        conversation_id: UUID,
        basis: BuildProposalBasis,
    ) -> tuple[UUID, str] | None:
        """Resolve one retained generation and its authored alt text within the live scope."""
        return self._resolve_generated_asset(
            sql.SQL("SELECT %s::uuid AS action_id"), (action_id,),
            owner=owner, asset_owner=asset_owner, conversation_id=conversation_id, basis=basis,
        )

    def _resolve_generated_asset(
        self,
        select_direction: sql.SQL,
        select_params: tuple,
        *,
        owner: str,
        asset_owner: str,
        conversation_id: UUID,
        basis: BuildProposalBasis,
        conn=None,
    ) -> tuple[UUID, str] | None:
        if basis.visibility != "internal":
            return None
        page = Jsonb({
            "world_id": basis.world_id,
            "document_id": basis.document_id,
            "registry_revision": basis.registry_revision,
            "content_sha256": basis.content_sha256,
            "visibility": "internal",
        })
        scope = unit_of_work(_ready_dsn()) if conn is None else nullcontext(conn)
        with scope as connection:
            rows = connection.execute(
                sql.SQL("WITH direction AS (") + select_direction + sql.SQL(""")
                SELECT a.asset_id, p.payload->>'alt'
                FROM direction
                JOIN agent.build_proposal p USING (action_id)
                JOIN agent.world_state w
                  ON w.world_id = p.world_id
                 AND w.active_conversation_id = p.conversation_id
                 AND to_jsonb(w.pointer_revision) = p.payload #> '{reservation,expected_pointer_revision}'
                JOIN media.asset a
                  ON a.provenance #>> '{preparation,action_id}' = p.action_id::text
                 AND a.provenance->>'kind' = 'generation'
                JOIN media.storage s USING (asset_id)
                WHERE p.world_id = %s AND p.conversation_id = %s
                  AND p.payload->>'schema_version' = 'dmb_build_image_preparation_v2'
                  AND p.payload->>'owner_id' = %s
                  AND (p.payload #> '{reservation,basis}') @> %s
                  AND a.owner_id = %s AND s.state IN ('staged', 'ready')
                  AND (p.payload->>'asset_id' IS NULL OR p.payload->>'asset_id' = a.asset_id::text)
                LIMIT 2
                """),
                (*select_params, basis.world_id, conversation_id, owner, page, asset_owner),
            ).fetchall()
        if len(rows) > 1:
            raise ApplicationStateConflictError("Choose which generated image to place.")
        return rows[0] if rows else None

    def associate(
        self, action_id: UUID, asset_id: UUID, owner: str, expected_revision: int,
        *, asset_owner: str | None = None, authorize_world: Callable[[str], None] | None = None,
    ) -> BuildImagePreparation:
        asset = media.get_asset(asset_id, owner if asset_owner is None else asset_owner)
        if asset["state"] not in {"staged", "ready"}:
            raise ApplicationStateConflictError("The retained image is unavailable for placement")
        basis = self.get(action_id, owner)
        with unit_of_work(_ready_dsn()) as conn:
            from application_state.media_deletion import guard_asset

            guard_asset(conn, asset_id)
            pointer = _lock_pointer(conn, basis.reservation.basis.world_id)
            row = conn.execute(
                "SELECT payload FROM agent.build_proposal WHERE action_id=%s AND payload->>'schema_version'='dmb_build_image_preparation_v2' AND payload->>'owner_id'=%s FOR UPDATE",
                (action_id, owner),
            ).fetchone()
            if row is None:
                raise ApplicationStateNotFoundError("Image preparation unavailable")
            previous = BuildImagePreparation.model_validate(row[0])
            if (
                pointer.active_conversation_id != previous.reservation.conversation_id
                or pointer.revision != previous.reservation.expected_pointer_revision
            ):
                raise ApplicationStateConflictError(
                    "The conversation changed; reopen the current page"
                )
            if authorize_world is not None:
                authorize_world(previous.reservation.basis.world_id)
            if previous.asset_id == asset_id:
                return previous
            if previous.revision != expected_revision:
                raise ApplicationStateConflictError("Image selection changed")
            result = BuildImagePreparation.model_validate(
                {
                    **previous.model_dump(mode="python"),
                    "asset_id": asset_id,
                    "revision": previous.revision + 1,
                    "updated_at": datetime.now(timezone.utc),
                }
            )
            conn.execute(
                "UPDATE agent.build_proposal SET revision=%s,payload=%s WHERE action_id=%s",
                (result.revision, Jsonb(result.model_dump(mode="json")), action_id),
            )
            return result
