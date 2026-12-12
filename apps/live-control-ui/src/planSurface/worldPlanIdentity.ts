import type { SurfaceInteractionIdentity, SurfaceInteractionWorkObjectIdentity } from "../surfaceInteraction/types";
import { buildSurfaceInteractionIdentity } from "../surfaceInteraction/surfaceIdentity";

let localDraftSequence = 0;

export function createWorldPlanLocalDraftId(worldId: string): string {
  const opaque = typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
    ? crypto.randomUUID()
    : `draft-${Date.now()}`;
  return `local-plan:${worldId}:${opaque}:${++localDraftSequence}`;
}

export function worldPlanWorkObject(input: {
  worldId: string;
  documentId: string | null;
  localDraftId: string | null;
}): SurfaceInteractionWorkObjectIdentity {
  if (input.documentId) return { kind: "document", id: input.documentId };
  if (!input.localDraftId || !input.localDraftId.startsWith(`local-plan:${input.worldId}:`)) {
    throw new Error("World Plan local draft identity is unavailable or belongs to another World.");
  }
  return { kind: "plan-local-draft", id: input.localDraftId };
}

export function buildWorldPlanSurfaceIdentity(input: {
  worldId: string;
  documentId: string | null;
  localDraftId: string | null;
}): SurfaceInteractionIdentity {
  const workObject = worldPlanWorkObject(input);
  return buildSurfaceInteractionIdentity({
    surfaceId: "plan",
    instanceParts: ["world-plan", input.worldId, workObject.kind, workObject.id],
  });
}
