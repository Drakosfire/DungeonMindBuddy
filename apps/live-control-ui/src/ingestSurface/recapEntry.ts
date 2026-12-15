import { hasGraphReviewHandoff } from "../planSurface/graphReviewWorkbench/graphReviewIdentity";
import { deferredComponent } from "../ui/deferredComponent";

export const IngestionModule = deferredComponent(
  () => import("../modules/IngestionModule").then(module => ({ default: module.IngestionModule })),
  "recap ingestion", { reloadAfterLoadFailure: true },
);

export function isRecapEntry(worldId: string | null, params: URLSearchParams) {
  if (worldId !== "elderwyld" || hasGraphReviewHandoff(params)) return false;
  const campaign = params.get("campaign")?.trim();
  return !campaign || campaign === worldId || campaign === "longmont-c1" || campaign === "longmont-c2";
}
