import { authenticatedApiFetch } from "./liveApi";

export type CampaignListing = {
  binding: string;
  campaign_ids: string[];
  can_create: boolean;
};

export async function listBuildCampaigns(documentId: string, worldId: string, signal?: AbortSignal): Promise<CampaignListing | "denied"> {
  const { response } = await authenticatedApiFetch(
    `/api/live/workspace-documents/${encodeURIComponent(documentId)}/recap-campaigns`,
    { cache: "no-store", signal },
  );
  if (response.status === 403 || response.status === 401) return "denied";
  if (!response.ok) throw new Error("Campaign listing unavailable.");
  const data = await response.json();
  if (data?.world_id !== worldId || typeof data.can_create !== "boolean" ||
    typeof data.binding !== "string" || !/^[a-f0-9]{64}$/.test(data.binding) ||
    !Array.isArray(data.campaign_ids) ||
    !data.campaign_ids.every((id: unknown) => typeof id === "string" && /^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(id))) {
    throw new Error("Unexpected campaign listing.");
  }
  return data;
}
