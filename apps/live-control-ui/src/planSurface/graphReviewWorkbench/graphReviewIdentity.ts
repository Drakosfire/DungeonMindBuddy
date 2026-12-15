export const IDENTITY_PARAMS = ["extractionRunId", "sourceArtifactId", "documentId", "revision"] as const;

export function hasGraphReviewHandoff(params: URLSearchParams) {
  return IDENTITY_PARAMS.some(name => params.has(name));
}
