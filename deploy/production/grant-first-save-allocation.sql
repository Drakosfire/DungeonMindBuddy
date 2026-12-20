-- Run as the App table owner. Retries need only insert and read.
DO $$
BEGIN
  IF NOT pg_catalog.has_schema_privilege('dmb_app_runtime', 'content', 'USAGE') THEN
    RAISE EXCEPTION 'dmb_app_runtime lacks existing content schema usage';
  END IF;
  GRANT SELECT, INSERT ON TABLE content.first_save_allocation TO dmb_app_runtime;
END $$;
