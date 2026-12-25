-- Run as the APP owner after 0294, including after an ACL-free restore.
DO $$
BEGIN
    IF NOT pg_catalog.has_schema_privilege('dmb_app_runtime', 'workspace', 'USAGE') THEN
        RAISE EXCEPTION 'Expected existing workspace schema usage';
    END IF;
    REVOKE EXECUTE ON FUNCTION workspace.new_graph_support() FROM PUBLIC;
    REVOKE EXECUTE ON FUNCTION workspace.invalidate_graph_support() FROM PUBLIC;
    GRANT SELECT ON workspace.graph_support_generation TO dmb_app_runtime;
    IF pg_catalog.has_table_privilege('dmb_app_runtime', 'workspace.graph_support_generation',
                                      'DELETE, TRUNCATE, TRIGGER')
       OR pg_catalog.has_any_column_privilege('dmb_app_runtime', 'workspace.graph_support_generation',
                                               'INSERT, UPDATE, REFERENCES')
       OR pg_catalog.has_function_privilege('dmb_app_runtime','workspace.new_graph_support()','EXECUTE')
       OR pg_catalog.has_function_privilege('dmb_app_runtime','workspace.invalidate_graph_support()','EXECUTE') THEN
        RAISE EXCEPTION 'Expected read-only access to graph support generations';
    END IF;
END $$;
