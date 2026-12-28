import { useEffect, useRef, useState } from "react";
import { apiFetch } from "../api/liveApi";
import type { Entry } from "./worldLibrary";

type Coverage = {
  schema: "dmb_document_coverage_v1";
  scope: { managed_world_id: string };
  catalog: {
    catalog_complete: boolean;
    sources: {sha256: string; passage_refs: number; whole_refs: number; uncovered_bytes: number | null}[];
  };
  documents: {
    document_id: string; sha256: string | null; revision: number; current: number[]; historical: number[]; issues: string[];
  }[];
  unlinked: number[];
};

const reasons: Record<string, string> = {
  partial_catalog: "Partial catalog", no_saved_digest: "No saved digest", older_only: "Older source only",
  no_verified_link: "No verified link", duplicate_current: "Duplicate sources",
  digest_mismatch: "Content differs", classification_mismatch: "Source type or authority differs",
  unresolved_refs: "Unresolved references", whole_only: "Whole page only",
  no_passages: "No passage references", partial_coverage: "Check gaps",
};

function validate(report: Coverage, world: string) {
  const {catalog, documents, unlinked} = report;
  const validIndex = (i: number) => Number.isInteger(i) && i >= 0 && i < catalog.sources.length;
  if (report.schema !== "dmb_document_coverage_v1" || report.scope.managed_world_id !== world
      || typeof catalog.catalog_complete !== "boolean" || !Array.isArray(catalog.sources)
      || !catalog.sources.every(s => typeof s.sha256 === "string" && s.sha256
        && Number.isSafeInteger(s.passage_refs) && s.passage_refs >= 0)
      || !Array.isArray(unlinked) || !unlinked.every(validIndex)
      || !Array.isArray(documents) || !documents.every(row => typeof row.document_id === "string"
        && (row.sha256 === null || typeof row.sha256 === "string") && Number.isSafeInteger(row.revision)
        && Array.isArray(row.current) && row.current.every(validIndex)
        && Array.isArray(row.issues) && row.issues.every(issue => typeof issue === "string"))) {
    throw new Error("Unexpected coverage report");
  }
}

function Result({ report, entries }: { report: Coverage; entries: Entry[] }) {
  const names = new Map(entries.map(item => [item.removal?.id, item.name]));
  const { documents, catalog, unlinked } = report;
  const matches = (row: Coverage["documents"][number]) =>
    row.current.map(i => catalog.sources[i]).filter(source => source.sha256 === row.sha256);
  const matched = documents.filter(row => matches(row).length);
  const withPassages = matched.filter(row => matches(row).some(source => source.passage_refs > 0));
  const flagged = documents.filter(row => row.issues.length);
  function download() {
    const href = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], {type:"application/json"}));
    const link = document.createElement("a");
    link.href = href;
    link.download = report.scope.managed_world_id + "-page-coverage.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(href), 1000);
  }
  return <>
    <p role="status">{withPassages.length} of {documents.length} pages have passage references for the saved revision.</p>
    {!catalog.catalog_complete && <p>Core returned a partial catalog. Missing links are uncertain.</p>}
    <p>{matched.length} matching revisions · {unlinked.length} sources without a Page link</p>
    <details>
      <summary>Page details · {flagged.length} flagged</summary>
      <p>Gaps can include whitespace. References alone do not prove a search will find the answer.</p>
      {[...flagged, ...documents.filter(row => !row.issues.length)].map(row => {
        const count = matches(row).reduce((sum, source) => sum + source.passage_refs, 0);
        return <p key={row.document_id}><strong>{names.get(row.document_id) ?? row.document_id}</strong>
          <br />Revision {row.revision} · {count} passage refs
          {row.issues.length > 0 && <><br />{row.issues.map(issue => Object.hasOwn(reasons, issue) ? reasons[issue] : issue).join(" · ")}</>}
        </p>;
      })}
    </details>
    <details>
      <summary>Compare revision hashes</summary>
      <p>Compare SHA-256 values for the same page ID. Matching text can still have gaps in search coverage.</p>
      {documents.map(row => (
        <p key={row.document_id}>
          <strong>{names.get(row.document_id) ?? "Page"} · Revision {row.revision}</strong>
          <br />Page ID <code>{row.document_id}</code>
          <br />Saved <code>{row.sha256 || "Hash unavailable"}</code>
          {row.current.length === 0 && <><br />{catalog.catalog_complete ? "No current Core link" : "No current link in this partial catalog"}</>}
          {row.current.map(i => (
            <span key={i}><br />Core {row.sha256 ? (catalog.sources[i].sha256 === row.sha256 ? "matches" : "differs") : "hash"} <code>{catalog.sources[i].sha256}</code></span>
          ))}
        </p>
      ))}
    </details>
    <button type="button" onClick={download}>Download private report</button>
  </>;
}

export function PageCoverage({ world, entries }: { world: string; entries: Entry[] }) {
  const [state, setState] = useState<Coverage | "loading" | "failed">();
  const pending = useRef<AbortController | null>(null);
  useEffect(() => () => pending.current?.abort(), []);
  async function check() {
    const controller = new AbortController();
    pending.current = controller;
    setState("loading");
    try {
      const report = await apiFetch<Coverage>("/api/live/native-source-inspection/coverage", {
        method: "POST", signal: controller.signal, cache: "no-store",
        body: JSON.stringify({managed_world_id:world, scope_mode:"world", campaign_id:null}),
      });
      validate(report, world);
      if (!controller.signal.aborted) setState(report);
    } catch {
      if (!controller.signal.aborted) setState("failed");
    }
  }
  return <div className="world-library__coverage">
    <button type="button" disabled={state === "loading"} onClick={check}>
      {state === "loading" ? "Checking…" : state ? "Recheck page coverage" : "Check page coverage"}
    </button>
    {state === "failed" && <p role="alert">Page coverage is unavailable. Check World ownership and try again.</p>}
    {typeof state === "object" && <Result report={state} entries={entries} />}
  </div>;
}
