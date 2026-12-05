import { buildSurfaceInteractionIdentity } from "../surfaceInteraction/surfaceIdentity";
import { validateSurfaceInteractionPublication } from "../surfaceInteraction/publication";
import type {
  SurfaceInteractionAgentContextContribution,
  SurfaceInteractionCanvasContribution,
  SurfaceInteractionPlacement,
  SurfaceInteractionPublication,
  SurfaceInteractionToolContribution,
} from "../surfaceInteraction/types";
import type {
  ProjectionSurfacePublication,
  ValidatedProjectionSurface,
} from "./projectionSurfacePublication";

const LEGACY_CONTEXT_UNAVAILABLE = "Required legacy projection context is unavailable.";
function enabledAvailability() {
  return { status: "enabled" as const };
}

function disabledAvailability(reason: string) {
  return { status: "disabled" as const, disabledReason: reason };
}

function boundedAmbientSummary(label: string, headerLabel?: string): string {
  const parts = [label, headerLabel].filter((entry): entry is string => Boolean(entry && entry.trim()));
  const combined = parts.join(" · ");
  return combined.length > 500 ? combined.slice(0, 500) : combined;
}

function buildAgentContextFromLegacy(
  publication: ProjectionSurfacePublication,
): SurfaceInteractionAgentContextContribution | null {
  const { identity, config } = publication;
  const context = config.context;
  if (!context) return null;
  const documentId =
    config.canvas.documentId != null && config.canvas.documentId !== ""
      ? config.canvas.documentId
      : null;
  const sessionNumber =
    identity.surfaceId === "ingest" ? context.ingestSession : context.liveSession;
  return {
    label: context.headerLabel,
    campaignId: context.campaignId,
    documentId,
    sessionNumber,
    ambientSummary: boundedAmbientSummary(config.label, context.headerLabel),
    pointers: [],
  };
}

function resolveLegacyCanvasWorkObject(
  publication: ProjectionSurfacePublication,
): SurfaceInteractionCanvasContribution["workObject"] | null {
  const explicit = publication.config.canvas.workObject;
  if (explicit != null && explicit.kind.trim() !== "" && explicit.id.trim() !== "") {
    return explicit;
  }
  const documentId = publication.config.canvas.documentId;
  if (documentId == null || documentId === "") return null;
  return { kind: "document", id: documentId };
}

function buildCanvasFromLegacy(
  publication: ProjectionSurfacePublication,
): SurfaceInteractionCanvasContribution | null {
  const workObject = resolveLegacyCanvasWorkObject(publication);
  if (workObject == null) return null;
  return {
    canvasId: "markdown-canvas",
    workObject,
  };
}

export function adaptProjectionSurfaceToNeutralBase(
  validated: ValidatedProjectionSurface,
): SurfaceInteractionPublication {
  const { identity, config } = validated.publication;
  const hasContext = config.context != null;
  const tools: SurfaceInteractionToolContribution[] = config.tools.map((tool, index) => ({
    id: tool.id,
    label: tool.label,
    placement: {
      groupId: null,
      groupLabel: null,
      groupOrder: 0,
      itemOrder: index,
    } satisfies SurfaceInteractionPlacement,
    availability: hasContext ? enabledAvailability() : disabledAvailability(LEGACY_CONTEXT_UNAVAILABLE),
    activation: hasContext
      ? { kind: "projection", projectionId: tool.id }
      : { kind: "command", invoke: () => undefined },
  }));

  return {
    surfaceId: config.id,
    label: config.label,
    identity: {
      surfaceId: identity.surfaceId,
      instanceKey: identity.instanceKey,
    },
    canvas: buildCanvasFromLegacy(validated.publication),
    agentContext: buildAgentContextFromLegacy(validated.publication),
    tools,
    editCommands: [],
    projections: [
      ...config.tools.map((tool) => ({
        id: tool.id,
        kind: "tool" as const,
        preferredSize: tool.size,
        bindingIds: [],
      })),
    ],
    projectionBindings: [],
  };
}

export function buildIndexRouteCompatibilityPublication(): SurfaceInteractionPublication {
  return {
    surfaceId: "index",
    label: "Command Board",
    identity: buildSurfaceInteractionIdentity({ surfaceId: "index", instanceParts: ["index"] }),
    canvas: null,
    agentContext: null,
    tools: [],
    editCommands: [],
    projections: [],
    projectionBindings: [],
  };
}

export function buildSurfaceRouteCompatibilityPublication(): SurfaceInteractionPublication {
  return {
    surfaceId: "surface",
    label: "Live Control",
    identity: buildSurfaceInteractionIdentity({
      surfaceId: "surface",
      instanceParts: ["surface", "live-control"],
    }),
    canvas: null,
    agentContext: null,
    tools: [],
    editCommands: [],
    projections: [],
    projectionBindings: [],
  };
}

export function assertValidRouteCompatibilityPublication(publication: SurfaceInteractionPublication): void {
  const result = validateSurfaceInteractionPublication(publication);
  if (!result.valid) {
    throw new Error(
      `Route compatibility publication failed validation: ${result.issues.map((issue) => issue.code).join(", ")}`,
    );
  }
}

export const ROUTE_COMPATIBILITY_PUBLICATIONS = {
  index: buildIndexRouteCompatibilityPublication(),
  surface: buildSurfaceRouteCompatibilityPublication(),
} as const;

assertValidRouteCompatibilityPublication(ROUTE_COMPATIBILITY_PUBLICATIONS.index);
assertValidRouteCompatibilityPublication(ROUTE_COMPATIBILITY_PUBLICATIONS.surface);

export { LEGACY_CONTEXT_UNAVAILABLE };
