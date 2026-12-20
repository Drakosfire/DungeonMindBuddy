"""Retry exact local statblock erasure after verified native World removal."""

from dataclasses import asdict
from pathlib import Path
from uuid import UUID

from psycopg.types.json import Jsonb

from application_state.engine import connect
from application_state.mechanics_revisions.purge import PurgeTarget, world_statblock_manifest
from apps.live_control_server.integrations.dungeonmind_statblocks.client import build_statblock_v1_client
from apps.live_control_server.integrations.dungeonmind_statblocks.errors import StatblockIntegrationError
from application_state.errors import ApplicationStateConflictError
from application_state.world_catalog.purge import WorldBinding, locked_world_review, require_world_reservation
from apps.live_control_server.config import artifact_data_root
from apps.live_control_server.services import (
    statblock_acceptance_reconciliation as acceptance,
    statblock_candidate_cache as cache,
    statblock_generation_reconciliation as generation,
    statblock_revise_reconciliation as revision,
    threat_draft_store as drafts,
)
from apps.live_control_server.services.world_statblock_inventory import (
    WorldStatblockInventory, locked_statblock_review,
)


def statblock_manifest(binding: WorldBinding,
                       review: WorldStatblockInventory,
                       targets: tuple[PurgeTarget, ...] = ()) -> dict:
    """Persist in owner_preview.statblock_files when the confirmed operation is claimed."""
    if review.drafts.world_id != binding.managed_world_id or review.blockers or review.drafts.blockers:
        raise ApplicationStateConflictError("Statblock ownership or jobs remain unresolved.")
    saved = sorted((item.statblock_id, item.draft_id, item.version)
                   for item in review.drafts.files if item.statblock_id)
    if saved != sorted((t.statblock_id, str(t.draft_id), t.draft_version) for t in targets) or any(
        t.world_id != binding.managed_world_id for t in targets
    ):
        raise ApplicationStateConflictError("Saved statblocks require provider cleanup.")

    # Child records go first. Their owning draft must survive until they are gone.
    bases = {
        "acceptance": acceptance.DEFAULT_ACCEPTANCE_REL,
        "generation": generation.DEFAULT_RECONCILIATION_REL,
        "revision": revision.DEFAULT_REVISE_REL,
    }
    files = [[f"{cache.DEFAULT_CACHE_REL}/{item.candidate_id}.json", item.sha256] for item in review.candidates]
    files.extend([f"{bases[job.journal]}/{job.draft_id}/{job.filename}", job.sha256] for job in review.jobs)
    files.extend([f"{drafts.DEFAULT_STORE_REL}/{item.draft_id}.json", item.sha256] for item in review.drafts.files)
    return {
        "binding": asdict(binding), "store_id": review.drafts.store_id, "files": files,
        "indexed": [item.draft_id for item in review.drafts.files if item.indexed],
        "archived": [item.draft_id for item in review.drafts.files if item.archived],
    }


def _check_remaining(root: Path, expected: dict, current: dict) -> None:
    """Only a missing prefix of the reviewed deletion sequence can be a retry."""
    changed = ApplicationStateConflictError("Statblock files changed after confirmation.")
    if not isinstance(expected, dict) or expected.get("binding") != current["binding"]:
        raise changed
    if expected.get("store_id") != current["store_id"]:
        raise changed
    files = expected.get("files")
    if not isinstance(files, list):
        raise changed
    removed = len(files) - len(current["files"])
    if removed < 0 or files[removed:] != current["files"]:
        raise changed
    for key in ("indexed", "archived"):
        if not isinstance(expected.get(key), list):
            raise changed
    if expected["indexed"] and not drafts._index_path(root).is_file():
        raise changed
    if (current["indexed"], current["archived"]) != (expected["indexed"], expected["archived"]):
        if current["indexed"] or current["archived"] or any(
            not name.startswith(drafts.DEFAULT_STORE_REL + "/") for name, _ in current["files"]
        ):
            raise changed
    _verify_absent(root, files[:removed])


def _verify_absent(root: Path, files: list) -> None:
    changed = ApplicationStateConflictError("Expected statblock files to be absent.")
    for item in files:
        if not isinstance(item, list) or len(item) != 2 or not isinstance(item[0], str):
            raise changed
        relative = Path(item[0])
        if relative.is_absolute() or ".." in relative.parts:
            raise changed
        path = root
        for part in relative.parts:
            path /= part
            if path.is_symlink():
                raise changed
        try:
            path.lstat()
        except FileNotFoundError:
            continue
        raise changed


def erase_world_statblock_files(*, actor_subject: str, world_id: str, operation_id: UUID,
                                verified_receipt: dict) -> None:
    """The coordinator verifies the native receipt before this step and retires APP afterward."""
    root = artifact_data_root()
    with locked_world_review(actor_subject=actor_subject, world_id=world_id) as (conn, binding):
        row = conn.execute("""
            SELECT owner_preview->'statblock_files', request FROM workspace.purge_operation
            WHERE operation_id=%s AND owner_subject=%s AND world_id=%s AND space_id=%s
              AND request->>'target_kind'='world' AND receipt=%s AND cleaned_at IS NULL
            FOR UPDATE NOWAIT
        """, (operation_id, actor_subject, world_id, binding.space_id, Jsonb(verified_receipt))).fetchone()
        if not row:
            raise ApplicationStateConflictError("Expected the current World removal receipt.")
        require_world_reservation(binding, row[1])
        records = conn.execute("""
            SELECT statblock_id,world_id,draft_id,draft_version,expected_revision_id,provider_confirmed
            FROM mechanics_revision.purge WHERE world_operation_id=%s
        """, (operation_id,)).fetchall()
        if any(not record[5] for record in records):
            raise ApplicationStateConflictError("Statblock provider cleanup remains.")
        if not isinstance(row[0], dict) or not isinstance(row[0].get("indexed"), list):
            raise ApplicationStateConflictError("Expected confirmed statblock files.")
        removed_index = frozenset(str(r[2]) for r in records).intersection(row[0]["indexed"])
        with locked_statblock_review(root, world_id, removed_index=removed_index) as review:
            # A retry may already have removed a prefix of the draft files.
            remaining = {item.draft_id for item in review.drafts.files}
            reserved = tuple(PurgeTarget(*r[:5]) for r in records if str(r[2]) in remaining)
            current = statblock_manifest(binding, review, reserved)
            _check_remaining(root, row[0], current)
            targets = remaining.union(removed_index)
            children = len(review.candidates) + len(review.jobs)
            # Paths come only from the current locked inventory, never the stored JSON.
            for relative, _ in current["files"][:children]:
                (root / relative).unlink()
            if current["indexed"]:
                index = drafts._load_index(root)
                index.draft_ids = [key for key in index.draft_ids if key not in targets]
                index.archived_draft_ids = [key for key in index.archived_draft_ids if key not in targets]
                drafts._save_index(root, index)
            for relative, _ in current["files"][children:]:
                (root / relative).unlink()
            _verify_absent(root, row[0]["files"])
            after = drafts._load_index(root)
            if targets.intersection(after.draft_ids) or targets.intersection(after.archived_draft_ids):
                raise ApplicationStateConflictError("Draft index still contains removed statblocks.")
            if records:
                conn.execute("SELECT workspace.ack_world_statblock_files(%s,%s,%s,%s,%s)",
                             (operation_id, actor_subject, world_id, Jsonb(verified_receipt), Jsonb(row[0])))


def erase_world_provider_statblocks(*, actor_subject: str, world_id: str, operation_id: UUID,
                                    verified_receipt: dict) -> bool:
    """Retry only unresolved exact revisions. Keep catalog and file locks out of HTTP."""
    root = artifact_data_root()
    with connect() as session:
        session.autocommit = True
        if not session.execute("SELECT pg_try_advisory_lock(hashtextextended(%s,0))",
                               ("world-statblock-erasure:" + world_id,)).fetchone()[0]:
            return False
        with locked_world_review(actor_subject=actor_subject, world_id=world_id) as (conn, binding):
            row = conn.execute("""
                SELECT owner_preview, request FROM workspace.purge_operation
                WHERE operation_id=%s AND owner_subject=%s AND world_id=%s AND space_id=%s
                  AND request->>'target_kind'='world' AND receipt=%s AND cleaned_at IS NULL
            """, (operation_id, actor_subject, world_id, binding.space_id, Jsonb(verified_receipt))).fetchone()
            if not row:
                raise ApplicationStateConflictError("Expected the current World removal receipt.")
            require_world_reservation(binding, row[1])
            records = conn.execute("""
                SELECT statblock_id,world_id,draft_id,draft_version,expected_revision_id,provider_confirmed
                FROM mechanics_revision.purge WHERE world_operation_id=%s ORDER BY draft_id
            """, (operation_id,)).fetchall()
            targets = tuple(PurgeTarget(*r[:5]) for r in records)
            if world_statblock_manifest(world_id, targets) != row[0].get("statblock_targets", []):
                raise ApplicationStateConflictError("Statblock reservations changed.")
            pending = [target for target, record in zip(targets, records) if not record[5]]
            if not pending:
                return True
            with locked_statblock_review(root, world_id) as review:
                if statblock_manifest(binding, review, targets) != row[0].get("statblock_files"):
                    raise ApplicationStateConflictError("Statblock files changed after confirmation.")

        client = build_statblock_v1_client()
        complete = True
        try:
            for target in pending:
                try:
                    client.purge_statblock_revisions(target.statblock_id, target.expected_revision_id)
                except StatblockIntegrationError:
                    complete = False
                    continue
                session.execute("SELECT workspace.ack_world_statblock(%s,%s,%s,%s,%s,%s)",
                                (operation_id, actor_subject, world_id, Jsonb(verified_receipt),
                                 target.statblock_id, target.expected_revision_id))
        finally:
            client.close()
        return complete
