"""Recheck previously acknowledged recaps for finer Core passages once."""

from alembic import op

revision = "20261228_0305"
down_revision = "20261228_0304"
branch_labels = None
depends_on = None


def upgrade():
    # Older installations coming through 0304 already have NULL checkpoints.
    # Only invalidate an exact current acknowledgement. The ordinary worker
    # rechecks access and source identity under its existing write fence.
    op.execute("""
        UPDATE ingest.document_support_work AS work
           SET indexed_generation = NULL, indexed_object_revision = NULL,
               indexed_native_world_id = NULL, indexed_binding_version = NULL
          FROM content.work_object AS page
          JOIN content.page_metadata AS meta ON meta.work_object_id = page.work_object_id
          JOIN workspace.world_native_binding AS binding ON binding.world_id = page.world_id
         WHERE work.world_id = page.world_id AND work.source_id = page.work_object_id
           AND work.revision_id = page.current_revision_id AND work.visibility = meta.visibility_state
           AND work.status = 'active' AND page.status = 'active' AND page.kind = 'worldbuilding_source'
           AND binding.status IN ('active', 'provisioning')
           AND meta.recap_session IS NOT NULL AND meta.recap_campaign_id IS NOT NULL
           AND (work.indexed_generation, work.indexed_object_revision,
                work.indexed_native_world_id, work.indexed_binding_version)
             = (work.generation, page.object_revision, binding.native_world_id, binding.binding_version)
           AND NOT EXISTS (
               SELECT FROM workspace.purge_operation p
                WHERE p.world_id = page.world_id AND p.request->>'target_kind' = 'world'
           )
    """)


def downgrade():
    raise RuntimeError("Recap passage acknowledgements require forward recovery")
