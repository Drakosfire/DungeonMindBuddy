import type { JSONContent } from "@tiptap/core";

/** Build-local intents; they confer no document or Graph write authority. */
export const BUILD_STUDIO_ACTION = "dmb:build-studio-action";
export interface BuildStarterDraft {
  title: string;
  content: JSONContent;
  storageKey: string;
  generation?: number;
  allocation?: { id: string; title: string; enrolled?: true };
}
export type BuildStudioAction = "image"
  | { kind: "save-draft"; draft: BuildStarterDraft; worldId: string | null };
export function requestBuildStudioAction(action: BuildStudioAction) {
  window.dispatchEvent(new CustomEvent(BUILD_STUDIO_ACTION, { detail: action }));
}
export const buildUnsavedStarterPrefix = "dmb.build.unsaved.";
export const buildDraftScope = (status: string, subject: string | null, worldId: string | null) =>
  JSON.stringify([status, subject, worldId]);
export const buildStarterTransferKey = (documentId: string, scope: string) =>
  `dmb.build.starter-transfer.${JSON.stringify([documentId, scope])}`;

// Keep edits through in-tab navigation if browser storage rejects a write.
const volatileDrafts = new Map<string, string>();
export const isVolatileBuildDraft = (key: string) => volatileDrafts.has(key);
export const readBuildDraft = (key: string) => volatileDrafts.get(key) ?? sessionStorage.getItem(key);
export function retainBuildDraft(draft: BuildStarterDraft): boolean {
  const raw = JSON.stringify(draft);
  try {
    sessionStorage.setItem(draft.storageKey, raw);
    volatileDrafts.delete(draft.storageKey);
    return true;
  } catch {
    volatileDrafts.set(draft.storageKey, raw);
    return false;
  }
}
export function deleteBuildDraft(key: string) {
  sessionStorage.removeItem(key);
  volatileDrafts.delete(key);
}

export function readStoredBuildStarter(raw: string | null): BuildStarterDraft | null {
  if (!raw) return null;
  try {
    const draft: BuildStarterDraft = JSON.parse(raw);
    return draft?.content?.type === "doc" && typeof draft.title === "string"
      && (draft.generation === undefined || (Number.isSafeInteger(draft.generation) && draft.generation >= 0))
      && typeof draft.storageKey === "string" && draft.storageKey.startsWith(buildUnsavedStarterPrefix)
      ? draft : null;
  } catch {
    return null;
  }
}

export function buildDraftKey(status: string, subject: string | null, world: string | null, id: string | null) {
  const scope = buildDraftScope(status, subject, world);
  return id ? JSON.stringify([scope, id]) : scope;
}

export function belongsToBuildScope(key: string, scope: string) {
  if (!key.startsWith(buildUnsavedStarterPrefix)) return false;
  const suffix = key.slice(buildUnsavedStarterPrefix.length);
  if (suffix === scope) return true;
  try {
    const value = JSON.parse(suffix);
    return Array.isArray(value) && value.length === 2 && value[0] === scope
      && typeof value[1] === "string" && !!value[1];
  } catch { return false; }
}

/** Namespace the entire saved editor, including layout, recovery and conflict copies. */
export function buildPageStorage(scope: string): Pick<Storage, "getItem" | "setItem" | "removeItem"> {
  const prefix = "dmb.build.page." + scope + ".";
  return {
    getItem: key => localStorage.getItem(prefix + key),
    setItem: (key, value) => localStorage.setItem(prefix + key, value),
    removeItem: key => localStorage.removeItem(prefix + key),
  };
}
