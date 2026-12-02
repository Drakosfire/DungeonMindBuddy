-- Run as the existing App schema owner against the intended App database.
-- This is an additive, idempotent permission repair; it does not create roles,
-- alter data, grant DELETE, or change any other table's privileges.
\set ON_ERROR_STOP on
BEGIN;
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'dmb_app_runtime') THEN
    RAISE EXCEPTION 'dmb_app_runtime is missing';
  END IF;
  IF pg_catalog.to_regclass('application_state.native_graph_explorer_operations') IS NULL THEN
    RAISE EXCEPTION 'native Graph operation journal is missing';
  END IF;
  IF NOT pg_catalog.has_schema_privilege('dmb_app_runtime', 'application_state', 'USAGE') THEN
    RAISE EXCEPTION 'dmb_app_runtime lacks existing application_state schema usage';
  END IF;
END $$;
GRANT SELECT, INSERT ON TABLE application_state.native_graph_explorer_operations TO dmb_app_runtime;
GRANT UPDATE (status, updated_at, source_admission_id, source_receipt_json,
  source_receipt_sha256, parent_revision_id, prepared_json, prepared_sha256,
  rejected_json, rejected_sha256, committed_json, committed_sha256)
  ON TABLE application_state.native_graph_explorer_operations TO dmb_app_runtime;
COMMIT;
