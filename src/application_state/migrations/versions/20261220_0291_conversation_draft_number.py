"""Keep distinct drafts from one answer on the existing turn revision ledger."""
from alembic import op

revision = "20261220_0291"
down_revision = "20261220_0290"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE agent.conversation_draft_revision
        ADD COLUMN draft_number integer NOT NULL DEFAULT 1
        CHECK (draft_number BETWEEN 1 AND revision)
    """)


def downgrade():
    conn = op.get_bind()
    conn.exec_driver_sql("LOCK TABLE agent.conversation_draft_revision IN ACCESS EXCLUSIVE MODE")
    if conn.exec_driver_sql("""
        SELECT EXISTS (SELECT FROM agent.conversation_draft_revision WHERE draft_number > 1)
    """).scalar_one():
        raise RuntimeError("Downgrade would combine independent conversation drafts")
    op.drop_column("conversation_draft_revision", "draft_number", schema="agent")
