"""GM decisions depend on the survival of every originating turn."""

from alembic import op

revision = "20270102_0309"
down_revision = "20270101_0308"
branch_labels = depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE agent.creative_origin (
            turn_id uuid PRIMARY KEY,
            conversation_id uuid NOT NULL,
            UNIQUE (turn_id,world_id),
            FOREIGN KEY (turn_id,world_id,conversation_id)
                REFERENCES agent.turn (turn_id,world_id,conversation_id) ON DELETE CASCADE,
            world_id text NOT NULL,
            scope_sha256 text NOT NULL CHECK (scope_sha256 ~ '^[0-9a-f]{64}$')
        );
        CREATE TABLE agent.creative_revision (
            turn_id uuid PRIMARY KEY,
            FOREIGN KEY (turn_id,world_id) REFERENCES agent.creative_origin (turn_id,world_id) ON DELETE CASCADE,
            world_id text NOT NULL,
            offer_id uuid NOT NULL,
            FOREIGN KEY (offer_id,world_id) REFERENCES agent.creative_origin (turn_id,world_id) ON DELETE CASCADE,
            adoption_id uuid NOT NULL,
            FOREIGN KEY (adoption_id,world_id) REFERENCES agent.creative_origin (turn_id,world_id) ON DELETE CASCADE,
            previous_id uuid UNIQUE,
            FOREIGN KEY (previous_id,world_id) REFERENCES agent.creative_revision (turn_id,world_id) ON DELETE CASCADE,
            UNIQUE (turn_id,world_id),
            superseded boolean NOT NULL DEFAULT false,
            payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
            recorded_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CHECK ((previous_id IS NULL) = (turn_id = adoption_id))
        );
        CREATE INDEX creative_offer ON agent.creative_revision (offer_id);
        CREATE INDEX creative_lineage ON agent.creative_revision (adoption_id);
        CREATE UNIQUE INDEX creative_current ON agent.creative_revision (adoption_id)
            WHERE NOT superseded;
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON agent.creative_origin
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        CREATE TRIGGER fence_world_write AFTER INSERT OR UPDATE OR DELETE ON agent.creative_revision
            FOR EACH ROW EXECUTE FUNCTION content.fence_world_write('direct');
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime') THEN
                GRANT SELECT, INSERT ON agent.creative_origin, agent.creative_revision TO dmb_app_runtime;
                GRANT UPDATE (superseded) ON agent.creative_revision TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Downgrade would discard GM creative decisions")
