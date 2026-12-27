import { authenticatedApiFetch, getBuildSourceNavigation } from "../api/liveApi";
import type { BuildSourceNavigationResponse } from "../api/types";
import { buildDocumentSelectionSearch } from "../buildSurface/buildDocumentNavigation";

export type BuildSourceNavigationQuery = {
  sourceArtifactId: string;
  sourceSpanRefId: string;
};

/** Server-derived Build href with A/S locators for hard-reload re-resolution. */
export function buildBuildSourceNavigationHref(
  result: BuildSourceNavigationResponse,
  currentSearch?: string | null,
): string {
  const base = buildDocumentSelectionSearch(
    currentSearch ?? "",
    result.documentId,
    result.campaignId,
  );
  const params = new URLSearchParams(base.startsWith("?") ? base.slice(1) : base);
  params.set("sourceArtifactId", result.sourceArtifactId);
  params.set("sourceSpanRefId", result.sourceSpanRefId);
  const query = params.toString();
  return query ? `/build?${query}` : "/build";
}

export function parseBuildSourceNavigationQuery(
  search: string | null | undefined,
): BuildSourceNavigationQuery | null {
  const params = new URLSearchParams(search ?? "");
  const sourceArtifactId = params.get("sourceArtifactId")?.trim();
  const sourceSpanRefId = params.get("sourceSpanRefId")?.trim();
  if (!sourceArtifactId || !sourceSpanRefId) {
    return null;
  }
  return { sourceArtifactId, sourceSpanRefId };
}

export async function resolveAndNavigateToBuildSource(args: {
  sourceArtifactId: string;
  sourceSpanRefId: string;
  navigate: (href: string) => void;
  currentSearch?: string | null;
}): Promise<void> {
  const result = await getBuildSourceNavigation({
    sourceArtifactId: args.sourceArtifactId,
    sourceSpanRefId: args.sourceSpanRefId,
  });
  args.navigate(buildBuildSourceNavigationHref(result, args.currentSearch));
}

/** The URL names a turn. Only its verified receipt can supply the saved lines. */
export async function resolveSavedPassage(
  world: string, turn: string, document: string, digest: string, signal: AbortSignal,
): Promise<import("../buildSurface/BuildSourceReader").BuildSourceNavigationTarget> {
  if (!/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(turn)) {
    throw new Error("Invalid saved passage.");
  }
  const path = "/api/live/agent/worlds/" + encodeURIComponent(world)
    + "/conversation/turns/" + encodeURIComponent(turn) + "/saved-passage";
  const {response} = await authenticatedApiFetch(path, {signal});
  const stale = {status: "stale" as const, message: "Buddy couldn’t locate this change in the saved page. No passage is highlighted."};
  if (response.status === 409) return stale;
  if (!response.ok) throw new Error("Saved passage unavailable.");
  const location = await response.json();
  if (location?.turn_id !== turn || location.document_id !== document
      || !Number.isSafeInteger(location.start_line) || !Number.isSafeInteger(location.end_line)
      || location.start_line < 1 || location.end_line < location.start_line) {
    throw new Error("Saved passage could not be verified.");
  }
  if (location.content_sha256 !== digest) return stale;
  return {status: "exact", targetKey: turn, startLine: location.start_line, endLine: location.end_line};
}
