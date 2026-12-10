"""Retain the original World send identity alongside its scoped UUID key."""
from alembic import op

revision = "20261210_0228"
down_revision = "20261205_0227"
branch_labels = None
depends_on = None


def upgrade():
    # Keep historical turn rows byte-identical for protected-domain recovery.
    op.execute("""
        CREATE TABLE agent.turn_client_identity (
            turn_id uuid PRIMARY KEY REFERENCES agent.turn(turn_id) ON DELETE CASCADE,
            client_turn_id varchar(128) NOT NULL CHECK (length(client_turn_id) > 0),
            conversation_baseline_sha256 text CHECK (conversation_baseline_sha256 ~ '^[0-9a-f]{64}$')
        )
    """)


def downgrade():
    raise RuntimeError("Downgrade would discard saved client turn identities")
