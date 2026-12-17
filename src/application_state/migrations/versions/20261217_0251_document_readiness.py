"""Require explicit processing intent for newly enrolled authored pages."""

from alembic import op

revision = "20261217_0251"
down_revision = "20261216_0250"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE content.page_metadata
            ADD COLUMN require_processing_intent boolean NOT NULL DEFAULT false,
            ADD COLUMN ready_object_revision bigint,
            ADD COLUMN ready_context_sha256 text,
            ADD CONSTRAINT valid_document_readiness CHECK (
                (ready_object_revision IS NULL AND ready_context_sha256 IS NULL)
                OR (require_processing_intent AND ready_object_revision IS NOT NULL
                    AND ready_object_revision > 0 AND ready_context_sha256 IS NOT NULL
                    AND ready_context_sha256 ~ '^[0-9a-f]{64}$')
            );

        -- Preserve the existing content, campaign, session and floor digest.
        -- Only the readiness writer needs the unfiltered input. All consumers,
        -- including completion and startup reconciliation, use the gated view.
        ALTER VIEW ingest.current_document_ingest_input RENAME TO saved_document_input;
        CREATE VIEW ingest.document_processing_target AS
        SELECT i.*, b.status AS binding_status,
            encode(sha256(convert_to(jsonb_build_array(
                i.context_sha256, b.native_world_id, b.binding_version
            )::text, 'UTF8')), 'hex') AS target_sha256
        FROM ingest.saved_document_input i
        LEFT JOIN workspace.world_native_binding b ON b.world_id = i.world_id;

        CREATE VIEW ingest.current_document_ingest_input AS
        SELECT i.world_id, i.source_id, i.revision_id, i.campaign_id, i.content_sha256,
            CASE WHEN m.require_processing_intent THEN
                encode(sha256(convert_to(jsonb_build_array(
                    i.target_sha256, m.ready_object_revision
                )::text, 'UTF8')), 'hex')
            ELSE i.context_sha256 END AS context_sha256,
            i.reader_version, m.require_processing_intent
        FROM ingest.document_processing_target i
        JOIN content.page_metadata m ON m.work_object_id = i.source_id
        JOIN content.work_object w ON w.work_object_id = i.source_id
        WHERE NOT m.require_processing_intent OR (
            m.ready_object_revision = w.object_revision
            AND m.ready_context_sha256 = i.target_sha256
            AND (m.recap_session IS NULL OR i.binding_status = 'active')
        );

        -- Reconciliation must also restore the authored reader marker if a
        -- ready job is missing. Legacy import and author markers remain opt-in.
        CREATE OR REPLACE FUNCTION ingest.schedule_document_revision(source uuid) RETURNS bigint
        LANGUAGE sql VOLATILE SET search_path = pg_catalog AS $$
            WITH added AS (
                INSERT INTO ingest.document_revision_work (
                    world_id, source_id, revision_id, campaign_id,
                    content_sha256, context_sha256, reader_version, authored_markdown
                )
                SELECT world_id, source_id, revision_id, campaign_id,
                    content_sha256, context_sha256, reader_version, require_processing_intent
                FROM ingest.current_document_ingest_input input
                WHERE source IS NULL OR input.source_id = source
                ORDER BY input.source_id
                ON CONFLICT (world_id, source_id, revision_id, context_sha256, reader_version)
                    DO NOTHING
                RETURNING work_id
            ) SELECT count(*) FROM added
        $$;

        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dmb_app_runtime') THEN
                GRANT SELECT ON ingest.current_document_ingest_input, ingest.document_processing_target TO dmb_app_runtime;
                GRANT SELECT (require_processing_intent),
                    INSERT (require_processing_intent),
                    UPDATE (ready_object_revision, ready_context_sha256)
                    ON content.page_metadata TO dmb_app_runtime;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Keep document readiness fences in place and recover forward")
