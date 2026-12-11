export type TrashedPlanCacheBasis = {document_id:string; revision:number; title:string; markdown:string; edit_generation:number};

export function worldPlanLocalDraftKey(worldId: string, accountScope?: string): string {
  return accountScope?.startsWith("account:")
    ? `dmb:world-plan-local-draft:v3:${JSON.stringify([accountScope, worldId])}`
    : `dmb:world-plan-local-draft:v2:${worldId}`;
}

/** Retire only the unchanged clean cache after the server confirms Trash. */
export function clearTrashedPlanRecovery(worldId: string, expected: TrashedPlanCacheBasis, accountScope?: string): boolean {
  const key = worldPlanLocalDraftKey(worldId, accountScope);
  try {
    const raw=localStorage.getItem(key);
    if (!raw) return false;
    const draft=JSON.parse(raw);
    if (draft?.schema_version !== "dmb_plan_promotion_recovery_v2" || draft.scope_mode !== "world" || draft.world_id !== worldId
      || draft.document_id !== expected.document_id || draft.revision !== expected.revision || draft.title !== expected.title
      || draft.markdown !== expected.markdown || (draft.edit_generation ?? 0) !== expected.edit_generation
      || draft.pending_write || draft.create_uncertain || draft.uncertain_create_draft) return false;
    if (localStorage.getItem(key)!==raw) return false;
    if (key === worldPlanLocalDraftKey(worldId)) localStorage.removeItem(key);
    // A scoped empty value prevents reopening a trashed legacy Plan on redirect.
    else localStorage.setItem(key, "null");
    return true;
  } catch { return false; }
}
