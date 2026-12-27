SET search_path TO dungeonmind;
GRANT USAGE ON SCHEMA dungeonmind TO dmb_guest_retention;
GRANT SELECT ON worlds,world_identity_claim,knowledge_operator_source_preparations,
    knowledge_operator_source_artifacts,knowledge_graph_storage TO dmb_guest_retention;
GRANT SELECT,INSERT(operation_id,purge_id,cancellation,fingerprint) ON deletion_decision TO dmb_guest_retention;
GRANT SELECT,INSERT ON knowledge_deletion_receipts TO dmb_guest_retention;
GRANT SELECT,UPDATE(epoch) ON knowledge_native_source_authority TO dmb_guest_retention;
GRANT SELECT,DELETE ON selective_read_records,selective_read_buckets,
    selective_read_proofs,selective_read_activations,knowledge_native_read_artifacts,
    knowledge_native_span_terms,knowledge_native_source_spans,knowledge_native_source_withdrawals,
    knowledge_native_pdf_sources,knowledge_prospective_publication_results,
    knowledge_head_events,knowledge_heads TO dmb_guest_retention;
GRANT SELECT,DELETE,UPDATE(space_id) ON knowledge_spaces,knowledge_revisions,
    knowledge_space_provisioning_receipts,knowledge_publication_receipts,
    knowledge_native_source_admissions,knowledge_native_source_extensions,
    knowledge_native_source_publications,knowledge_record_versions TO dmb_guest_retention;
GRANT EXECUTE ON FUNCTION dungeonmind.release_record_world(text) TO dmb_guest_retention;
