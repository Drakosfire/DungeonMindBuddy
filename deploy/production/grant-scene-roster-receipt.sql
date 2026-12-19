-- Run as the App table owner after 0259. Receipts are append-only.
DO $$
BEGIN
  IF NOT pg_catalog.has_schema_privilege('dmb_app_runtime', 'combat', 'USAGE') THEN
    RAISE EXCEPTION 'dmb_app_runtime lacks existing combat schema usage';
  END IF;
  GRANT SELECT, INSERT ON TABLE combat.scene_roster_receipt TO dmb_app_runtime;
  IF NOT pg_catalog.has_table_privilege('dmb_app_runtime', 'combat.scene_roster_receipt', 'SELECT')
     OR NOT pg_catalog.has_table_privilege('dmb_app_runtime', 'combat.scene_roster_receipt', 'INSERT')
     OR pg_catalog.has_table_privilege('dmb_app_runtime', 'combat.scene_roster_receipt', 'DELETE, TRUNCATE, TRIGGER, REFERENCES')
     OR pg_catalog.has_any_column_privilege('dmb_app_runtime', 'combat.scene_roster_receipt', 'UPDATE, REFERENCES') THEN
    RAISE EXCEPTION 'Expected read and append access only on combat.scene_roster_receipt';
  END IF;
END $$;
