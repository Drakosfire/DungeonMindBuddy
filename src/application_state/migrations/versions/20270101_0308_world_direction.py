"""Keep a single revisioned creative preference separate from searchable pages."""

from alembic import op

revision = "20270101_0308"
down_revision = "20261230_0307"
branch_labels = depends_on = None


def upgrade():
    op.execute("ALTER TABLE content.work_object DROP CONSTRAINT work_object_kind_check")
    op.execute("""ALTER TABLE content.work_object ADD CONSTRAINT work_object_kind_check
        CHECK (kind IN ('plan','runbook','worldbuilding_source','creative_direction'))""")
    op.execute(
        "ALTER TABLE content.work_object DROP CONSTRAINT work_object_scope_check"
    )
    op.execute("""ALTER TABLE content.work_object ADD CONSTRAINT work_object_scope_check CHECK (
        (kind IN ('plan','runbook') AND campaign_id IS NOT NULL
            AND btrim(campaign_id) <> '' AND world_id IS NULL)
        OR (kind IN ('plan','runbook') AND campaign_id IS NULL
            AND world_id IS NOT NULL AND btrim(world_id) <> '' AND target_session IS NULL)
        OR (kind='creative_direction' AND world_id IS NOT NULL AND btrim(world_id) <> ''
            AND campaign_id IS NULL AND target_session IS NULL AND target_relpath IS NULL
            AND title='Creative Direction' AND status='active')
        OR (kind='worldbuilding_source' AND world_id IS NOT NULL AND btrim(world_id) <> ''
            AND target_session IS NULL AND (campaign_id IS NULL
                OR (campaign_id <> '' AND campaign_id=btrim(campaign_id)))))""")
    op.execute("""ALTER TABLE content.work_object
        ADD COLUMN direction_enabled boolean NOT NULL DEFAULT false
        CHECK (NOT direction_enabled OR kind='creative_direction')""")
    op.execute("""CREATE UNIQUE INDEX world_creative_direction
        ON content.work_object (world_id) WHERE kind='creative_direction'""")


def downgrade():
    raise RuntimeError("Creative Direction documents require forward recovery")
