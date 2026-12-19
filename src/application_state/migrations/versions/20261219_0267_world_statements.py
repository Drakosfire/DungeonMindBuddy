"""Prevent late private source proposals after a World claim."""

from alembic import op

revision = "20261219_0267"
down_revision = "20261219_0266"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON ingest.statement_proposal_operation
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
    """)


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove proposal protection after a World claim';
            END IF;
        END $$;
        DROP TRIGGER fence_world_write ON ingest.statement_proposal_operation;
    """)
