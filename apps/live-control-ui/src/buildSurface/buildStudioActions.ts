import type { JSONContent } from "@tiptap/core";

/** Build-local intents; they confer no document or Graph write authority. */
export const BUILD_STUDIO_ACTION = "dmb:build-studio-action";
export interface BuildStarterDraft {
  title: string;
  content: JSONContent;
  storageKey: string;
}
export type BuildStudioAction = "new" | "import" | "open" | "image"
  | { kind: "save-draft"; draft: BuildStarterDraft; worldId: string | null };
export function requestBuildStudioAction(action: BuildStudioAction) {
  window.dispatchEvent(new CustomEvent(BUILD_STUDIO_ACTION, { detail: action }));
}
export const buildStarterKey = (documentId: string) => `dmb.build.starter.${documentId}`;
export const buildUnsavedStarterPrefix = "dmb.build.unsaved.";
export const buildDraftScope = (status: string, subject: string | null, worldId: string | null) =>
  JSON.stringify([status, subject, worldId]);
export const buildStarterTransferKey = (documentId: string, scope: string) =>
  `dmb.build.starter-transfer.${JSON.stringify([documentId, scope])}`;

export function readStoredBuildStarter(raw: string | null): BuildStarterDraft | null {
  if (!raw) return null;
  try {
    const draft: BuildStarterDraft = JSON.parse(raw);
    return draft?.content?.type === "doc" && typeof draft.title === "string"
      && typeof draft.storageKey === "string" && draft.storageKey.startsWith(buildUnsavedStarterPrefix)
      ? draft : null;
  } catch {
    return null;
  }
}
export const BUILD_STARTER_CONTENT = [
  { type: "heading", attrs: { level: 1 }, content: [{ type: "text", text: "Start with a spark" }] },
  { type: "paragraph", content: [{ type: "text", text: "A place, a person, a strange rumor. What makes this corner of your world worth exploring?" }] },
  { type: "heading", attrs: { level: 2 }, content: [{ type: "text", text: "The place" }] },
  { type: "paragraph", content: [{ type: "text", text: "What do we see, hear, and feel when we arrive?" }] },
  { type: "heading", attrs: { level: 2 }, content: [{ type: "text", text: "The people" }] },
  { type: "paragraph", content: [{ type: "text", text: "Who belongs here? What do they want, and who stands in their way?" }] },
  { type: "heading", attrs: { level: 2 }, content: [{ type: "text", text: "The unexpected" }] },
  { type: "paragraph", content: [{ type: "text", text: "A secret, a tension, or a choice that could change everything." }] },
];
