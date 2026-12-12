"""Buddy references only. An empty inventory does not authorize native deletion."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
import os

import psycopg

from application_state.combat_encounters.repository import locked_pdf_encounters
from application_state.errors import ApplicationStateUnavailableError, ApplicationStateValidationError
from application_state.mechanics_revisions.service import locked_pdf_operations
from application_state.pdf_statblock_review import locked_review_inventory
from application_state.world_catalog.purge import PurgeBinding, locked_purge_binding
from apps.live_control_server.config import ARTIFACT_DATA_ROOT_ENV, artifact_data_root
from apps.live_control_server.services.statblock_acceptance_reconciliation import (
    acceptance_root,
    locked_pdf_acceptances,
)


@dataclass(frozen=True)
class PdfReferences:
    source_revision_id: str
    reviews: int
    acceptances: int
    revisions: int
    encounters: int


@contextmanager
def locked_pdf_references(
    *, actor_subject: str, world_id: str, source_revision_id: str,
) -> Iterator[tuple[psycopg.Connection, PurgeBinding, PdfReferences]]:
    """Reopen for confirmation. Keep the transaction through the journal claim."""
    if not source_revision_id:
        # None means an entire World to the underlying inventories.
        raise ApplicationStateValidationError("An exact PDF revision is required.")
    with locked_purge_binding(actor_subject=actor_subject, world_id=world_id) as (conn, binding):
        # Never let a missing persistent mount silently select the code checkout.
        if ARTIFACT_DATA_ROOT_ENV not in os.environ:
            raise ApplicationStateUnavailableError("PDF inventory requires configured artifact storage.")
        root = artifact_data_root()
        if acceptance_root(root).parent.is_symlink():
            raise ApplicationStateUnavailableError("Ambiguous acceptance storage.")
        target = dict(world_id=binding.managed_world_id, source_revision_id=source_revision_id)
        references = PdfReferences(
            source_revision_id=source_revision_id,
            reviews=len(locked_review_inventory(conn, **target)),
            acceptances=len(locked_pdf_acceptances(conn, root, **target)),
            revisions=len(locked_pdf_operations(conn, **target)),
            encounters=len(locked_pdf_encounters(conn, **target)),
        )
        yield conn, binding, references
