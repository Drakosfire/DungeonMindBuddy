"""Adventure and Combat ownership checks shared by confirmation and final cleanup."""


# Composite FKs already enforce ownership of the remaining encounter and session links.
_LINKS = (
    ("play.run", "playable_work_object_id", "content.work_object", "work_object_id"),
    ("play.run", "playable_work_revision_id", "content.work_revision", "work_revision_id"),
    ("play.run_edition", "run_id", "play.run", "run_id"),
    ("play.run_edition", "origin_artifact_id", "content.work_object", "work_object_id"),
    ("play.run_edition", "origin_work_revision_id", "content.work_revision", "work_revision_id"),
    ("combat.scene_template", "document_id", "content.work_object", "work_object_id"),
    ("combat.mechanics_adoption", "encounter_id", "combat.encounter", "encounter_id"),
    ("combat.run_scene_encounter", "template_encounter_id", "combat.scene_template", "encounter_id"),
)

SESSION_CONFLICT = " UNION ALL ".join(
    f"""SELECT 1 FROM {child} c JOIN {parent} p ON c.{ref}=p.{key}
        WHERE %(world)s IN (c.world_id,p.world_id) AND c.world_id IS DISTINCT FROM p.world_id"""
    for child, ref, parent, key in _LINKS
) + """
    UNION ALL SELECT 1 FROM play.active_run a JOIN play.run r USING (run_id)
        WHERE (a.scope_key='world:' || %(world)s OR r.world_id=%(world)s)
          AND a.scope_key IS DISTINCT FROM 'world:' || r.world_id
    UNION ALL SELECT 1 FROM play.run_manifest m JOIN play.run r USING (run_id)
        JOIN content.work_object w ON w.work_object_id=m.playable_work_object_id
        WHERE %(world)s IN (r.world_id,w.world_id) AND r.world_id IS DISTINCT FROM w.world_id
    UNION ALL SELECT 1 FROM play.run_manifest m JOIN play.run r USING (run_id)
        JOIN content.work_revision w ON w.work_revision_id=m.playable_work_revision_id
        WHERE %(world)s IN (r.world_id,w.world_id) AND r.world_id IS DISTINCT FROM w.world_id
"""
