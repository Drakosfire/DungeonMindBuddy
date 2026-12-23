# Recap Page transfer

Use the production deployment runbook for data changes. Validate the matching restored databases and files before running this operation. Keep manifests private.

For Graph-backed Pages reserve pages.imported_recap_id(world_id, source_revision_id) as the Page ID. Stop if this conflicts with existing lineage. Prepare one RecapPage per unique reviewed body. Record the intended World, stable Page UUID, original source IDs and SHA-256, title, verified campaign and session. Compare against the current source inventory and resolve existing Pages before proceeding. Supply the campaign set from the verified World binding. Stop on inventory drift.

Call application_state.content.import_recaps.import_recaps once per World. It creates World-owned Pages in a single transaction. The metadata records the campaign and session. Processing requires an explicit request. A retry preserves later edits. The operation retains historical evidence and does not delete original sources.

Check Page revision hashes, processing counts, graph links and saved citations before retiring legacy reads. On failure before commit the database transaction rolls back. After commit preserve edits and reconcile by Page UUID against the reviewed manifest. Do not delete Pages or restore an earlier snapshot over new writes.

## Historical links

A Graph or conversation read must first verify the saved source. Only the World owner can resolve its original digest to an active Recap Page. The reader checks revision one and the highlighted byte range on every open. If the source ID does not match or the saved excerpt is ambiguous without offsets, keep the original citation in place. Retain the original evidence and citation services until their independent verification responsibilities are replaced.
