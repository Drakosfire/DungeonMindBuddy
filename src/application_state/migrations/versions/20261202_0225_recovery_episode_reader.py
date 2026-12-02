"""Add a reader floor for future host-owned recovery accounting."""

from alembic import op

revision = "20261202_0225"
down_revision = "20261201_0224"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE agent.recovery_episode (
            episode_id UUID PRIMARY KEY,
            world_id TEXT NOT NULL,
            conversation_id UUID NOT NULL,
            root_turn_id UUID NOT NULL,
            format_version SMALLINT NOT NULL,
            original_fingerprint TEXT NOT NULL CHECK (original_fingerprint ~ '^[0-9a-f]{64}$'),
            attempt_limit INTEGER NOT NULL CHECK (attempt_limit > 0),
            created_at TIMESTAMPTZ NOT NULL,
            deadline TIMESTAMPTZ NOT NULL CHECK (deadline > created_at),
            UNIQUE (world_id, conversation_id, root_turn_id),
            FOREIGN KEY (root_turn_id, world_id, conversation_id)
                REFERENCES agent.turn (turn_id, world_id, conversation_id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE TABLE agent.recovery_attempt (
            attempt_id UUID PRIMARY KEY,
            episode_id UUID NOT NULL REFERENCES agent.recovery_episode(episode_id) ON DELETE CASCADE,
            ordinal INTEGER NOT NULL CHECK (ordinal > 0),
            reserved_at TIMESTAMPTZ NOT NULL,
            UNIQUE (episode_id, ordinal)
        )
    """)


    op.execute("""
        CREATE FUNCTION agent.guard_recovery_episode_change() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            IF TG_OP = 'UPDATE' OR EXISTS (
                SELECT 1 FROM agent.turn WHERE turn_id = OLD.root_turn_id
                    AND world_id = OLD.world_id AND conversation_id = OLD.conversation_id
            ) OR NOT (
                EXISTS (
                    SELECT 1 FROM agent.conversation WHERE world_id = OLD.world_id
                        AND conversation_id = OLD.conversation_id AND status = 'trashed'
                ) OR EXISTS (
                    SELECT 1 FROM application_state.index_graph_sessions s
                    JOIN workspace.managed_world w ON w.world_id = OLD.world_id
                    WHERE OLD.world_id = 'guest-' || replace(s.session_id::text, '-', '')
                      AND w.owner_subject = 'guest-session:' || s.session_id::text
                      AND s.expires_at <= clock_timestamp()
                      AND NOT EXISTS (SELECT 1 FROM agent.world_state ws WHERE ws.world_id = OLD.world_id)
                )
            ) THEN
                RAISE EXCEPTION 'Recovery episode is immutable';
            END IF;
            RETURN OLD;
        END $$;
        CREATE TRIGGER recovery_episode_immutable BEFORE UPDATE OR DELETE ON agent.recovery_episode
            FOR EACH ROW EXECUTE FUNCTION agent.guard_recovery_episode_change();
        CREATE FUNCTION agent.guard_recovery_attempt_change() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            IF TG_OP = 'UPDATE' OR EXISTS (
                SELECT 1 FROM agent.recovery_episode WHERE episode_id = OLD.episode_id
            ) THEN
                RAISE EXCEPTION 'Recovery attempt is immutable';
            END IF;
            RETURN OLD;
        END $$;
        CREATE TRIGGER recovery_attempt_immutable BEFORE UPDATE OR DELETE ON agent.recovery_attempt
            FOR EACH ROW EXECUTE FUNCTION agent.guard_recovery_attempt_change();
        CREATE FUNCTION agent.reject_recovery_truncate() RETURNS trigger
        LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Recovery accounting is immutable'; END $$;
        CREATE TRIGGER recovery_episode_no_truncate BEFORE TRUNCATE ON agent.recovery_episode
            FOR EACH STATEMENT EXECUTE FUNCTION agent.reject_recovery_truncate();
        CREATE TRIGGER recovery_attempt_no_truncate BEFORE TRUNCATE ON agent.recovery_attempt
            FOR EACH STATEMENT EXECUTE FUNCTION agent.reject_recovery_truncate();
    """)


def downgrade():
    op.execute("LOCK TABLE agent.recovery_episode, agent.recovery_attempt IN ACCESS EXCLUSIVE MODE")
    if op.get_bind().exec_driver_sql(
        "SELECT EXISTS (SELECT 1 FROM agent.recovery_episode) OR EXISTS (SELECT 1 FROM agent.recovery_attempt)"
    ).scalar_one():
        raise RuntimeError("Retained recovery accounting requires a compatible forward reader")
    op.execute("DROP TABLE agent.recovery_attempt")
    op.execute("DROP TABLE agent.recovery_episode")
    op.execute("DROP FUNCTION agent.reject_recovery_truncate()")
    op.execute("DROP FUNCTION agent.guard_recovery_attempt_change()")
    op.execute("DROP FUNCTION agent.guard_recovery_episode_change()")
