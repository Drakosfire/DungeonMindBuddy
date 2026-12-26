GRANT USAGE ON SCHEMA public,application_state,workspace,agent,content,combat,play,plan_action,media TO dmb_guest_retention;
GRANT SELECT ON workspace.hosted_world_admission,workspace.world_access_grant,workspace.purge_operation,
    workspace.guest_release,workspace.guest_release_publication_receipt,
    application_state.native_graph_explorer_operations,media.map_publication,media.graph_depiction,
    public.character_decision,public.character_draft,public.player_sheet_revision,
    public.player_sheet_source,public.player_sheet_save,agent.turn,agent.capability_claim,
    agent.objective_transition,agent.lore_page_confirmation,content.connected_page_operation
    TO dmb_guest_retention;
GRANT EXECUTE ON FUNCTION application_state.guest_graph_id(text,text) TO dmb_guest_retention;
GRANT INSERT ON application_state.index_graph_bindings TO dmb_guest_retention;
GRANT SELECT,DELETE ON agent.turn_context_trace,agent.turn_rules_execution,agent.turn_reviewed_action,
    agent.composer_draft,agent.build_proposal_review,agent.build_proposal,agent.turn TO dmb_guest_retention;
GRANT SELECT ON ingest.document_revision_work TO dmb_guest_retention;
GRANT UPDATE(object_revision) ON content.work_object TO dmb_guest_retention;
GRANT UPDATE(revision_n) ON content.work_revision TO dmb_guest_retention;
GRANT UPDATE(last_seen_at) ON application_state.index_graph_sessions TO dmb_guest_retention;
GRANT UPDATE(value) ON application_state.index_graph_bindings TO dmb_guest_retention;
GRANT UPDATE(revision) ON workspace.managed_world TO dmb_guest_retention;
GRANT UPDATE(binding_version) ON workspace.world_native_binding TO dmb_guest_retention;
GRANT SELECT,DELETE ON
    application_state.index_graph_sessions,application_state.index_graph_bindings,
    application_state.index_graph_operations,application_state.index_graph_reservations,
    workspace.managed_world,workspace.world_native_binding,
    content.page_layout_writer_profile,content.working_copy,content.page_metadata,
    content.work_revision,content.work_object,content.page_presentation,
    agent.conversation,agent.command_resolution,agent.command_receipt,agent.import_receipt,
    agent.world_state,plan_action.action,
    combat.run_scene_encounter,combat.run_scene_cancellation,combat.mechanics_adoption,
    combat.scene_template_cancellation,combat.scene_roster_receipt,combat.scene_template_version,
    combat.scene_template,combat.encounter,
    play.active_run,play.prepared_table_receipt,play.session_review_revision,
    play.run_edition_revision,play.run_manifest,play.scene_edit_proposal,play.session_preparation,
    play.session_creation_cancellation,play.run_edition,play.run TO dmb_guest_retention;
GRANT EXECUTE ON FUNCTION workspace.check_world_write(text,boolean) TO dmb_guest_retention;
GRANT USAGE ON SCHEMA ingest TO dmb_guest_retention;
GRANT EXECUTE ON FUNCTION ingest.queue_document_support_work(text,uuid,uuid,text,text) TO dmb_guest_retention;
GRANT SELECT,INSERT,UPDATE(generation,revision_id,status,visibility,completed_at) ON ingest.document_support_work TO dmb_guest_retention;
