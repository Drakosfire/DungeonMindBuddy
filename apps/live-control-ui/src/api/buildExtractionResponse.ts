import { authenticatedApiFetch, LiveApiError } from "./liveApi";
import type { ExtractionRunStatusResponse } from "./types";

class ExtractionError extends LiveApiError {}

function unavailable(status: number, headers?: Headers) {
  const id = headers?.get("x-request-id") ?? headers?.get("x-correlation-id");
  const reference = id && /^[a-f0-9]{8,64}(?:-[a-f0-9]{4}){0,3}(?:-[a-f0-9]{12})?$/i.test(id)
    ? " Reference " + id + "." : "";
  const action = status === 401 ? "Sign in again, then check the saved request."
    : status === 403 ? "Check your access to this World."
    : "Check the saved request before retrying.";
  const reason = status ? "Extraction status unavailable (HTTP " + status + ")."
    : "Connection lost. Extraction status unavailable.";
  return new ExtractionError(reason + reference + " " + action, status);
}

export function extractionReadError(error: unknown) {
  return error instanceof ExtractionError ? error.message
    : error instanceof LiveApiError ? unavailable(error.status).message
    : "Extraction status unavailable. Check the connection and try again.";
}

export async function readExtraction<T>(path: string, init: RequestInit, valid: (data: T) => boolean): Promise<T> {
  let response: Response;
  try {
    ({response} = await authenticatedApiFetch(path, {...init, cache:"no-store"}));
  } catch (error) {
    if (error instanceof LiveApiError && !error.status && error.message.includes("loopback")) {
      throw new ExtractionError("This local session requires a loopback connection.", 0);
    }
    throw unavailable(error instanceof LiveApiError ? error.status : 0);
  }
  const {status, headers} = response;
  const type = headers.get("content-type")?.split(";")[0].trim();
  if (!response.ok || !/^application\/(?:[\w.-]+\+)?json$/i.test(type ?? "")) {
    throw unavailable(status, headers);
  }
  try {
    const data = await response.json();
    if (valid(data)) return data;
  } catch {
    // Never surface response text, parser details, or transport diagnostics.
  }
  throw unavailable(status, headers);
}

export function readRun(path: string, init?: RequestInit) {
  return readExtraction<ExtractionRunStatusResponse>(path, {...init, headers: {"Content-Type":"application/json"}},
    data => {
      const handoff = data?.graph_review_handoff;
      return typeof data?.run?.run_id === "string" && typeof data.run.status === "string"
        && typeof data.source_content_sha256 === "string" && !!data.source_content_sha256.trim()
        && typeof handoff?.href === "string" && !!handoff.href.trim();
    });
}
