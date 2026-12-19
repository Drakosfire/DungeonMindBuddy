"""Serialize document processing and publication journals with World claims."""

from alembic import op

revision = "20261219_0266"
down_revision = "20261219_0265"
branch_labels = None
depends_on = None

_JOURNALS = (
    "document_publication_assessment", "document_publication_candidate",
    "processing_operation", "processing_request",
)


def upgrade():
    op.execute("""
        CREATE FUNCTION ingest.fence_document_journal() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        DECLARE target text;
        BEGIN
            -- A cascading delete may already have removed the parent.
            -- Its direct write trigger guards the entire cascade in that case.
            FOR target IN SELECT DISTINCT world_id FROM ingest.document_revision_work
                          WHERE work_id IN (OLD.work_id, NEW.work_id)
            LOOP
                PERFORM workspace.check_world_write(target, TG_OP='DELETE');
            END LOOP;
            RETURN NULL;
        END $$;
    """)
    for table in _JOURNALS:
        op.execute(f"""CREATE TRIGGER fence_document_journal AFTER INSERT OR UPDATE OR DELETE
            ON ingest.{table} FOR EACH ROW EXECUTE FUNCTION ingest.fence_document_journal()""")


def downgrade():
    op.execute("""
        LOCK TABLE workspace.purge_operation IN SHARE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspace.purge_operation WHERE request->>'target_kind'='world') THEN
                RAISE EXCEPTION 'Cannot remove publication protection after a World claim';
            END IF;
        END $$;
    """)
    for table in _JOURNALS:
        op.execute(f"DROP TRIGGER fence_document_journal ON ingest.{table}")
    op.execute("DROP FUNCTION ingest.fence_document_journal()")
