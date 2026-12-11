-- Run as the App table owner. Only the review state and revision can change.
DO $$
BEGIN
  IF NOT pg_catalog.has_schema_privilege('dmb_app_runtime', 'agent', 'USAGE') THEN
    RAISE EXCEPTION 'dmb_app_runtime lacks existing agent schema usage';
  END IF;
  GRANT SELECT, INSERT ON TABLE agent.build_image_move_review TO dmb_app_runtime;
  GRANT UPDATE (revision, payload) ON TABLE agent.build_image_move_review TO dmb_app_runtime;
END $$;
