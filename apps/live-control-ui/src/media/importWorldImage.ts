import { authenticatedApiFetch } from "../api/liveApi";
import type { MediaRecord } from "./MediaImageWizard";

export async function importWorldImage(worldId: string, file: File, asMap: boolean, signal: AbortSignal): Promise<MediaRecord> {
  if (file.size > 10_000_000) throw new Error("Choose an image up to 10 MB.");
  const world = encodeURIComponent(worldId);
  const { response } = await authenticatedApiFetch(`/api/live/media/images/worlds/${world}/${asMap ? "import-map" : "import"}`, {
    method: "POST", body: file, signal,
  });
  const image = await response.json().catch(() => null);
  if (!response.ok || !image?.asset_id) throw new Error(typeof image?.detail === "string" ? image.detail : "Image could not be imported.");
  return image;
}
