export type TrashedPlanCacheBasis = {document_id:string; revision:number; title:string; markdown:string; edit_generation:number};

export function worldPlanLocalDraftKey(worldId: string, accountScope?: string): string {
  return accountScope?.startsWith("account:")
    ? `dmb:world-plan-local-draft:v3:${JSON.stringify([accountScope, worldId])}`
    : `dmb:world-plan-local-draft:v2:${worldId}`;
}

export function planDocumentDraftKey(worldKey: string, id: string) {
  return `dmb:plan-document-draft:${JSON.stringify([worldKey, id])}`;
}

export function readSelectedPlanDraft(worldKey: string) {
  const value = localStorage.getItem(worldKey);
  return value?.startsWith("plan:") ? localStorage.getItem(planDocumentDraftKey(worldKey, value.slice(5))) : value;
}

/** Retire only the unchanged clean cache after the server confirms Trash. */
export function clearTrashedPlanRecovery(worldId: string, expected: TrashedPlanCacheBasis, accountScope?: string): boolean {
  const key = worldPlanLocalDraftKey(worldId, accountScope);
  try {
    const documentKey = planDocumentDraftKey(key, expected.document_id);
    const saved = localStorage.getItem(documentKey);
    const raw = saved ?? localStorage.getItem(key);
    if (!raw) return false;
    const draft=JSON.parse(raw);
    if (draft?.schema_version !== "dmb_plan_promotion_recovery_v2" || draft.scope_mode !== "world" || draft.world_id !== worldId
      || draft.document_id !== expected.document_id || draft.revision !== expected.revision || draft.title !== expected.title
      || draft.markdown !== expected.markdown || (draft.edit_generation ?? 0) !== expected.edit_generation
      || draft.pending_write || draft.create_uncertain || draft.uncertain_create_draft) return false;
    if (saved !== null) {
      if (localStorage.getItem(documentKey) !== raw) return false;
      localStorage.removeItem(documentKey);
      if (localStorage.getItem(key) !== `plan:${expected.document_id}`) return true;
    } else if (localStorage.getItem(key)!==raw) return false;
    if (key === worldPlanLocalDraftKey(worldId)) localStorage.removeItem(key);
    // A scoped empty value prevents reopening a trashed legacy Plan on redirect.
    else localStorage.setItem(key, "null");
    return true;
  } catch { return false; }
}

/** Re-read at confirmation and after success so a newer draft is never discarded. */
export function adventureCache(worldId: string, id: string, scope: string) {
  const key = worldPlanLocalDraftKey(worldId, scope);
  const documentKey = planDocumentDraftKey(key, id);
  try {
    const selected = localStorage.getItem(key);
    const cached = localStorage.getItem(documentKey);
    const legacy = worldPlanLocalDraftKey(worldId);
    const raw = cached ?? selected ?? localStorage.getItem(legacy);
    const pointer = "plan:" + id;
    if (raw && !raw.startsWith("plan:")) {
      const draft = JSON.parse(raw);
      if (cached === null && draft?.document_id !== id) return {blocked:false};
      if (draft?.clean !== true || draft.document_id !== id || draft.world_id !== worldId ||
          draft.schema_version !== "dmb_plan_promotion_recovery_v2" || draft.scope_mode !== "world" ||
          (draft.history_scope && draft.history_scope !== scope) ||
          draft.pending_write || draft.create_uncertain || draft.uncertain_create_draft) return {blocked:true};
    } else if (cached !== null) return {blocked:true};
    else if (raw !== pointer) return {blocked:false};
    return {blocked:false, retire() {
      try {
        if (localStorage.getItem(documentKey) !== cached) return;
        if (cached !== null) {
          localStorage.removeItem(documentKey);
          if (selected !== pointer) return;
        }
        if (localStorage.getItem(key) === selected) localStorage.setItem(key, "null");
      } catch { /* Browser storage is optional. */ }
    }};
  } catch { return {blocked:true}; }
}
