import {createPortal} from "react-dom";
import type {ProcessingState, Receipt} from "../api/documentReceipts";
import {useMarkdownCanvasSession} from "../markdownCanvas/MarkdownCanvasSession";
import {useDocumentReceipts} from "./useDocumentReceipts";
import "./buildProcessingReceipt.css";

const labels: Record<ProcessingState, string> = {
  history_only: "See processing history for earlier requests.",
  not_processed: "No processing confirmed", setup: "Waiting for setup", ready: "Ready to process",
  queued: "Queued for processing", processing: "Processing…", reconciling: "Checking publication…",
  interrupted: "Processing was interrupted. Wait for confirmation before trying again.",
  newer: "This page has changed since processing.", completed: "Processed", partial: "Needs review",
  failed: "Processing failed", superseded: "Replaced by a later result", reviewable: "Extraction ready for review",
  unknown: "Buddy couldn’t confirm the outcome. Check the original request before trying again.",
};

function receiptLabel(item: Receipt) {
  if (item.state === "reconciling" && item.extraction !== "reviewable") {
    return "Checking processing status…";
  }
  return labels[item.state];
}

function Details({item, worldId}: {item: Receipt; worldId: string}) {
  if (item.extraction !== "reviewable" && item.publication === "unknown") return null;
  const c = item.counts;
  const counts = c && [
    c.created && `${c.created} new`, c.changed && `${c.changed} other changes`,
    c.unchanged && `${c.unchanged} unchanged`, c.held && `${c.held} held for review`,
    c.rejected && `${c.rejected} rejected`, c.unknown && `${c.unknown} unconfirmed`,
  ].filter(Boolean).join(" · ");
  return <>
    <span>{item.extraction === "reviewable" && "Extraction complete. "}
      {item.publication === "no_change" ? "No Graph changes." : item.publication === "failed"
        ? "Publication failed." : item.publication === "unknown" && !["queued","processing","failed"].includes(item.state) ? "Publication unconfirmed." : ""}
    </span>
    {counts && <span>{counts}</span>}
    {item.support === "supported" && <span>Confirmed in the current Graph.</span>}
    {item.support === "partial" && <span>Only some changes are visible in the current Graph.</span>}
    {item.support === "not_visible" && <span>These changes aren’t visible in the current Graph.</span>}
    {item.support === "unknown" && c && c.changed + c.created > 0 && <span>Current Graph support unconfirmed.</span>}
    {item.support === "unsupported" && <span>This page no longer supports those changes.</span>}
    {item.support === "source_eligible" && <span>This source is still eligible to support the Graph.</span>}
    {item.extraction === "reviewable" && (item.session || item.campaign_id === worldId) && item.run_id && item.source_artifact_id &&
      <a target="_blank" rel="noopener noreferrer" href={`/ingest?${new URLSearchParams({
        world: worldId, extractionRunId: item.run_id, sourceArtifactId: item.source_artifact_id,
      })}`}>Review evidence (new tab)</a>}
  </>;
}

export function ProcessingReceipt({worldId, documentId, revision, digest, dirty}: {
  worldId: string; documentId: string; revision: number; digest: string; dirty: boolean;
}) {
  const {data, stale, denied} = useDocumentReceipts(worldId, documentId, revision, digest);
  if (!data) return <div className="build-processing-receipt" role="status">
    {denied ? "Processing details unavailable. Check access." : stale ? "Waiting to confirm processing…" : "Checking processing…"}
  </div>;
  const {current} = data;
  const mismatch = data.revision !== revision || digest !== data.content_sha256;
  const session = current?.session;
  return <section data-testid="build-processing-receipt" aria-label="Processing" className="build-processing-receipt">
    <div role="status">
      {stale && <strong>Connection interrupted. Last confirmed result</strong>}
      {mismatch ? <span>Saved version differs from this page. Check your changes.</span>
        : dirty ? <span>Recent edits aren’t included in this processing status.</span> : null}
      <strong>{dirty || mismatch ? "Saved version · " : ""}{current ? receiptLabel(current) : labels[data.state]}{session ? ` · Session ${session}` : ""}</strong>
      {current && <Details worldId={worldId} item={current} />}
      {data.state === "setup" && <span>{data.blockers.includes("campaign") ? "Check the campaign and session."
        : data.blockers.includes("access") ? "Check processing access."
        : data.blockers.includes("world") ? "Check the selected World."
        : data.blockers.includes("classification") ? "Choose a document type." : "Add text to this page."}</span>}
    </div>
    {!!data.history.length && <details><summary>Processing history</summary>
      <ol>{data.history.map((item, i) => <li key={i}>
        <strong>{item.source === "manual" ? "Manual" : item.source === "automatic" ? "Automatic" : "Requested"}
          {item.session ? ` · Session ${item.session}` : ""} · {receiptLabel(item)}</strong>
        <time dateTime={item.updated_at}>{new Date(item.updated_at).toLocaleString()}</time>
        <Details worldId={worldId} item={item} />
      </li>)}</ol>
    </details>}
  </section>;
}

export function BuildProcessingReceipt({worldId, documentId, target}: {
  worldId: string; documentId: string; target: HTMLElement;
}) {
  const {record, snapshot, dirty} = useMarkdownCanvasSession();
  if (!snapshot || record?.world_id !== worldId || record.document_id !== documentId
      || record.kind !== "worldbuilding_source" || record.status !== "active") return null;
  return createPortal(<ProcessingReceipt worldId={worldId} documentId={documentId} dirty={dirty}
    revision={snapshot.loaded_revision} digest={snapshot.content_sha256} />, target);
}
