-- Apply as table owner after APP 0268, in one transaction.
DO $$
BEGIN
  IF NOT pg_catalog.has_schema_privilege('dmb_app_runtime', 'combat', 'USAGE') THEN
    RAISE EXCEPTION 'dmb_app_runtime lacks existing combat schema usage';
  END IF;
  IF EXISTS (SELECT FROM pg_roles WHERE rolname='dmb_app_runtime' AND (rolsuper OR rolbypassrls))
     OR pg_has_role('dmb_app_runtime', (SELECT relowner FROM pg_class
                                       WHERE oid='combat.scene_roster_receipt'::regclass), 'USAGE')
     OR has_table_privilege('dmb_app_runtime', 'combat.scene_roster_receipt', 'TRUNCATE, TRIGGER, REFERENCES')
     OR has_any_column_privilege('dmb_app_runtime', 'combat.scene_roster_receipt', 'UPDATE, REFERENCES') THEN
    RAISE EXCEPTION 'Expected read and append access outside verified World cleanup';
  END IF;

  -- Keep policies independent of cluster roles so --no-privileges restores
  -- work before logins exist. Table grants still control each operation.
  -- Preserve ordinary read and append grants. The restrictive policy also
  -- applies if a future permissive policy admits additional DELETE rows.
  ALTER TABLE combat.scene_roster_receipt ENABLE ROW LEVEL SECURITY;
  DROP POLICY IF EXISTS roster_read ON combat.scene_roster_receipt;
  DROP POLICY IF EXISTS roster_append ON combat.scene_roster_receipt;
  DROP POLICY IF EXISTS roster_remove ON combat.scene_roster_receipt;
  DROP POLICY IF EXISTS roster_cleanup_only ON combat.scene_roster_receipt;
  CREATE POLICY roster_read ON combat.scene_roster_receipt FOR SELECT USING (true);
  CREATE POLICY roster_append ON combat.scene_roster_receipt FOR INSERT WITH CHECK (true);
  CREATE POLICY roster_remove ON combat.scene_roster_receipt FOR DELETE USING (true);
  CREATE POLICY roster_cleanup_only ON combat.scene_roster_receipt AS RESTRICTIVE
    FOR DELETE USING (EXISTS (
      SELECT FROM combat.scene_template t
      JOIN workspace.purge_operation p ON p.world_id=t.world_id
      WHERE t.encounter_id=scene_roster_receipt.encounter_id
        AND p.request->>'target_kind'='world' AND p.receipt IS NOT NULL
        AND p.cleaned_at IS NOT NULL AND p.phase_xid=pg_current_xact_id_if_assigned()
    ));
  GRANT SELECT, INSERT, DELETE ON combat.scene_roster_receipt TO dmb_app_runtime;
END $$;
