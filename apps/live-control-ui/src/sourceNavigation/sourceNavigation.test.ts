import { afterEach, describe, expect, it, vi } from "vitest";

import {
  buildBuildSourceNavigationHref,
  parseBuildSourceNavigationQuery,
  resolveAndNavigateToBuildSource,
  resolveSavedPassage,
} from "./sourceNavigation";
import type { BuildSourceNavigationResponse } from "../api/types";

vi.mock("../api/liveApi", async () => {
  const actual = await vi.importActual<typeof import("../api/liveApi")>("../api/liveApi");
  return {
    ...actual,
    getBuildSourceNavigation: vi.fn(),
    authenticatedApiFetch: vi.fn(),
  };
});

import { authenticatedApiFetch, getBuildSourceNavigation } from "../api/liveApi";

const DOC_ID = "11111111-1111-4111-8111-111111111111";
const ARTIFACT_ID = "artifact-glass-hesta";
const SPAN_ID = "span-hesta-second-paragraph";

const exactResult: BuildSourceNavigationResponse = {
  schema: "dmb_build_source_navigation_v1",
  status: "exact",
  sourceArtifactId: ARTIFACT_ID,
  sourceSpanRefId: SPAN_ID,
  documentId: DOC_ID,
  worldId: "the-glass-orchard",
  campaignId: "the-glass-orchard",
  artifactDocumentRevision: 2,
  currentDocumentRevision: 2,
  artifactContentSha256: "sha256:artifact",
  currentContentSha256: "sha256:artifact",
  startLine: 5,
  endLine: 7,
  canHighlight: true,
  message: "",
  diagnostics: [],
};

describe("buildBuildSourceNavigationHref", () => {
  it("builds governed Build href with document, campaign, and A/S params", () => {
    const href = buildBuildSourceNavigationHref(exactResult, "?dogfood=1&tool=recap");
    const url = new URL(href, "http://localhost");
    expect(url.pathname).toBe("/build");
    expect(url.searchParams.get("documentId")).toBe(DOC_ID);
    expect(url.searchParams.get("campaign")).toBe("the-glass-orchard");
    expect(url.searchParams.get("sourceArtifactId")).toBe(ARTIFACT_ID);
    expect(url.searchParams.get("sourceSpanRefId")).toBe(SPAN_ID);
    expect(url.searchParams.get("dogfood")).toBe("1");
    expect(url.searchParams.get("tool")).toBe("recap");
    expect(url.searchParams.get("startLine")).toBeNull();
    expect(url.searchParams.get("endLine")).toBeNull();
  });
});

describe("parseBuildSourceNavigationQuery", () => {
  it("returns A/S pair when both query params are present", () => {
    expect(
      parseBuildSourceNavigationQuery(
        `?documentId=${DOC_ID}&sourceArtifactId=${ARTIFACT_ID}&sourceSpanRefId=${SPAN_ID}`,
      ),
    ).toEqual({
      sourceArtifactId: ARTIFACT_ID,
      sourceSpanRefId: SPAN_ID,
    });
  });

  it("returns null when either locator is missing", () => {
    expect(parseBuildSourceNavigationQuery(`?sourceArtifactId=${ARTIFACT_ID}`)).toBeNull();
    expect(parseBuildSourceNavigationQuery(`?sourceSpanRefId=${SPAN_ID}`)).toBeNull();
    expect(parseBuildSourceNavigationQuery("")).toBeNull();
  });
});

describe("resolveAndNavigateToBuildSource", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("resolves server authority then navigates to derived href", async () => {
    vi.mocked(getBuildSourceNavigation).mockResolvedValue(exactResult);
    const navigate = vi.fn();

    await resolveAndNavigateToBuildSource({
      sourceArtifactId: ARTIFACT_ID,
      sourceSpanRefId: SPAN_ID,
      navigate,
      currentSearch: "?dogfood=1",
    });

    expect(getBuildSourceNavigation).toHaveBeenCalledWith({
      sourceArtifactId: ARTIFACT_ID,
      sourceSpanRefId: SPAN_ID,
    });
    expect(navigate).toHaveBeenCalledOnce();
    const href = String(navigate.mock.calls[0][0]);
    expect(href).toContain("/build?");
    expect(href).toContain(`documentId=${DOC_ID}`);
    expect(href).toContain(`sourceArtifactId=${ARTIFACT_ID}`);
    expect(href).toContain(`sourceSpanRefId=${SPAN_ID}`);
  });

  it("propagates resolver failures without inventing a document href", async () => {
    vi.mocked(getBuildSourceNavigation).mockRejectedValue(new Error("Source span not found."));
    const navigate = vi.fn();

    await expect(
      resolveAndNavigateToBuildSource({
        sourceArtifactId: ARTIFACT_ID,
        sourceSpanRefId: "missing-span",
        navigate,
      }),
    ).rejects.toThrow("Source span not found.");
    expect(navigate).not.toHaveBeenCalled();
  });
});

describe("saved chat passage", () => {
  const signal = new AbortController().signal;
  const turn = "22222222-2222-4222-8222-222222222222";
  const digest = "a".repeat(64);
  const exact = {turn_id: turn, document_id: DOC_ID, content_sha256: digest, start_line: 3, end_line: 4};
  function read(data: unknown, status = 200) {
    vi.mocked(authenticatedApiFetch).mockResolvedValueOnce({
      response: new Response(JSON.stringify(data), {status}),
    } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
    return resolveSavedPassage("my world", turn, DOC_ID, digest, signal);
  }
  it("opens only a verified range for the accepted document and turn", async () => {
    await expect(read(exact)).resolves.toEqual({status:"exact", targetKey:turn, startLine:3, endLine:4});
    expect(authenticatedApiFetch).toHaveBeenCalledWith(
      `/api/live/agent/worlds/my%20world/conversation/turns/${turn}/saved-passage`, {signal});
    for (const mismatch of [{document_id: turn}, {turn_id: DOC_ID}, {start_line: 0}, {end_line: 1}]) {
      await expect(read({...exact, ...mismatch})).rejects.toThrow();
    }
    await expect(read(null, 403)).rejects.toThrow();
  });
  it("does not highlight the current snapshot after either revision changes", async () => {
    await expect(read({...exact, content_sha256: "b".repeat(64)})).resolves.toMatchObject({status:"stale"});
    await expect(read(null, 409)).resolves.toMatchObject({status:"stale"});
  });
});
