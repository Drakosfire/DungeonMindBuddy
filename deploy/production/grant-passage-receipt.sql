-- Run as the App table owner after 0292. Receipts are append-only.
DO $$
BEGIN
  IF NOT pg_catalog.has_schema_privilege('dmb_app_runtime', 'agent', 'USAGE') THEN
    RAISE EXCEPTION 'dmb_app_runtime lacks existing agent schema usage';
  END IF;
  GRANT SELECT, INSERT ON TABLE agent.passage_receipt TO dmb_app_runtime;
  IF NOT pg_catalog.has_table_privilege('dmb_app_runtime', 'agent.passage_receipt', 'SELECT')
     OR NOT pg_catalog.has_table_privilege('dmb_app_runtime', 'agent.passage_receipt', 'INSERT')
     OR pg_catalog.has_table_privilege('dmb_app_runtime', 'agent.passage_receipt', 'DELETE, TRUNCATE, TRIGGER, REFERENCES')
     OR pg_catalog.has_any_column_privilege('dmb_app_runtime', 'agent.passage_receipt', 'UPDATE, REFERENCES') THEN
    RAISE EXCEPTION 'Expected read and append access only on agent.passage_receipt';
  END IF;
END $$;
