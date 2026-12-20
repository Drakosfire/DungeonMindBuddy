"""Keep operation receipts and generated actor fingerprints, without source prose."""

from alembic import op

revision = "20261219_0259"
down_revision = "20261219_0258"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE combat.scene_roster_receipt (
            operation_id uuid PRIMARY KEY,
            request_digest text NOT NULL CHECK (request_digest ~ '^sha256:[0-9a-f]{64}$'),
            encounter_id uuid NOT NULL,
            revision integer NOT NULL,
            roster_count integer NOT NULL CHECK (roster_count BETWEEN 1 AND 100),
            outcome text NOT NULL CHECK (outcome IN ('created','updated','reused')),
            actors jsonb NOT NULL CHECK (jsonb_typeof(actors)='object'),
            FOREIGN KEY (encounter_id, revision)
              REFERENCES combat.scene_template_version(encounter_id, revision)
        )
    """)
    op.execute(
        "CREATE INDEX scene_roster_history ON combat.scene_roster_receipt(encounter_id,revision DESC)"
    )


def downgrade():
    op.execute("LOCK TABLE combat.scene_roster_receipt IN ACCESS EXCLUSIVE MODE")
    if (
        op.get_bind()
        .exec_driver_sql("SELECT EXISTS(SELECT 1 FROM combat.scene_roster_receipt)")
        .scalar_one()
    ):
        raise RuntimeError("Cannot discard retained roster receipts")
    op.drop_table("scene_roster_receipt", schema="combat")
