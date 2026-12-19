"""Allow an owner-bound digest of private conversation records without granting row access."""

from alembic import op

revision = "20261219_0261"
down_revision = "20261219_0260"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE FUNCTION workspace.private_conversation_stamp(actor text, target text, space_key text)
        RETURNS bytea LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog AS $$
        BEGIN
            -- A --no-privileges restore loses the explicit PUBLIC revocation.
            IF has_function_privilege('public', 'workspace.private_conversation_stamp(text,text,text)', 'EXECUTE') THEN
                RAISE EXCEPTION 'Private stamp permissions require restoration' USING ERRCODE = '42501';
            END IF;
            IF NOT EXISTS (
                SELECT FROM workspace.managed_world w JOIN workspace.world_native_binding b USING (world_id)
                WHERE w.world_id=target AND w.owner_subject=actor AND b.native_world_id=space_key
                  AND b.status='active'
            ) THEN
                RETURN NULL;
            END IF;
            RETURN (
                SELECT sha256(coalesce(string_agg(h, ''::bytea ORDER BY h), ''::bytea))
                FROM (
                    SELECT sha256('1'::bytea || record_send(r.*)) h
                      FROM agent.conversation_identity r WHERE world_id=target
                    UNION ALL SELECT sha256('2'::bytea || record_send(r.*))
                      FROM agent.conversation_evidence_file r WHERE world_id=target
                    UNION ALL SELECT sha256('3'::bytea || record_send(r.*))
                      FROM agent.build_graph_reference_review r WHERE world_id=target
                    UNION ALL SELECT sha256('4'::bytea || record_send(r.*))
                      FROM agent.recovery_episode r WHERE world_id=target
                    UNION ALL SELECT sha256('5'::bytea || record_send(r.*))
                      FROM agent.recovery_attempt r JOIN agent.recovery_episode USING (episode_id)
                      WHERE world_id=target
                    UNION ALL SELECT sha256('6'::bytea || record_send(r.*))
                      FROM agent.conversation_erasure_file r JOIN agent.conversation_identity USING (conversation_id)
                      WHERE world_id=target
                ) private_rows
            );
        END $$;
        REVOKE EXECUTE ON FUNCTION workspace.private_conversation_stamp(text,text,text) FROM PUBLIC;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT EXECUTE ON FUNCTION workspace.private_conversation_stamp(text,text,text) TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    op.execute("DROP FUNCTION workspace.private_conversation_stamp(text,text,text)")
