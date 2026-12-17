import {authenticatedApiFetch, getNativeGraphAccessGeneration, LiveApiError} from "./liveTransport";
import type {Basis} from "../buildSurface/documentProgress";

export type FindingScope = Basis & {operation: string; run: string; source: string; session: number};
export type Finding = {
  key: string; label: string; kind: "node" | "edge" | "source_observation";
  disposition: "provisional" | "published" | "held" | "rejected" | "unknown";
  quote: string | null; start_byte: number | null; end_byte: number | null;
};
export type Mention = {session: number; quote: string; href: string};

function confirm(ok: unknown): asserts ok {
  if (!ok) throw new Error("Unconfirmed recap evidence");
}

async function read(scope: FindingScope, signal: AbortSignal, key?: string) {
  const params = new URLSearchParams({
    managed_world_id: scope.worldId, document_id: scope.documentId, operation_id: scope.operation,
    revision: String(scope.revision), run_id: scope.run, ...(key ? {finding_key:key} : {}),
  });
  const {response,requestEpoch} = await authenticatedApiFetch(
    `/api/live/graph-preview/document-findings?${params}`, {signal, cache:"no-store"},
  );
  if (!response.ok) throw new LiveApiError("Recap unavailable",response.status);
  const data = await response.json();
  signal.throwIfAborted();
  confirm(requestEpoch === getNativeGraphAccessGeneration());
  confirm(data?.version === 1 && data.operation_id === scope.operation && data.revision === scope.revision
    && data.run_id === scope.run && data.source_artifact_id === scope.source
    && data.content_sha256 === scope.digest && data.finding_key === key);
  return data;
}

export async function readFindings(scope: FindingScope, source: string, signal: AbortSignal): Promise<Finding[]> {
  const {findings} = await read(scope, signal);
  confirm(Array.isArray(findings));
  const bytes = new TextEncoder().encode(source);
  const decoder = new TextDecoder("utf-8", {fatal:true, ignoreBOM:true});
  const keys = new Set<string>();
  for (const f of findings) {
    confirm(typeof f?.key === "string" && /^[a-f0-9]{64}$/.test(f.key) && !keys.has(f.key)
      && typeof f.label === "string" && f.label.trim() && ["node","edge","source_observation"].includes(f.kind)
      && ["provisional","published","held","rejected","unknown"].includes(f.disposition));
    keys.add(f.key);
    const {quote, start_byte:start, end_byte:end} = f;
    if (quote === null && start === null && end === null) continue;
    confirm(typeof quote === "string" && quote.trim() && Number.isSafeInteger(start) && Number.isSafeInteger(end)
      && start >= 0 && end > start && end <= bytes.length && decoder.decode(bytes.subarray(start,end)) === quote);
  }
  return findings;
}

export async function readMentions(scope: FindingScope, key: string, signal: AbortSignal): Promise<Mention[]> {
  const {history} = await read(scope,signal,key);
  confirm(Array.isArray(history));
  return history.map(item => {
    confirm(Number.isSafeInteger(item?.session) && item.session > 0 && item.session < scope.session
      && typeof item.quote === "string" && item.quote.trim() && typeof item.href === "string" && item.href.startsWith("/build?"));
    const query = new URLSearchParams(item.href.slice(7));
    const doc = query.get("documentId");
    confirm(query.get("world") === scope.worldId && query.get("campaign") === scope.worldId
      && doc && doc !== scope.documentId && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(doc));
    return {session:item.session, quote:item.quote, href:"/build?" + new URLSearchParams({
      world:scope.worldId, documentId:doc, campaign:scope.worldId,
    })};
  });
}
