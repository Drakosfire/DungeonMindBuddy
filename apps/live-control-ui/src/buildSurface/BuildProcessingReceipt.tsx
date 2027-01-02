import {useEffect, useState, type ReactNode} from "react";
import {SurfaceContextPopover} from "../surfaceInteraction/contextHost";
import {createPortal} from "react-dom";
import type {ProcessingState, Receipt} from "../api/documentReceipts";
import {useMarkdownCanvasSession} from "../markdownCanvas/MarkdownCanvasSession";
import {useDocumentReceipts} from "./useDocumentReceipts";
import {documentProgress} from "./documentProgress";
import {BuildMemory,progressTitle} from "./BuildMemory";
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
  if (item.source === "requested" && item.state === "partial" && item.attempt_state === "finished"
      && item.refresh_pending === false && item.extraction === "reviewable") return "Processed";
  if (item.state === "reconciling" && item.extraction !== "reviewable") {
    return "Checking processing status…";
  }
  return labels[item.state];
}

function Details({item, worldId, reading}: {item: Receipt; worldId: string; reading?:boolean}) {
  if (item.extraction !== "reviewable" && item.publication === "unknown") return null;
  const c = item.counts;
  const counts = c && [
    c.created && `${c.created} new`, c.changed && `${c.changed} other changes`,
    c.unchanged && `${c.unchanged} unchanged`, c.held && `${c.held} held for review`,
    c.rejected && `${c.rejected} rejected`, c.unknown && `${c.unknown} unconfirmed`,
  ].filter(Boolean).join(" · ");
  return <>
    <span>{!reading && item.extraction === "reviewable" && "Extraction complete. "}
      {item.publication === "no_change" ? "No Graph changes." : item.publication === "failed"
        ? "Publication failed." : item.publication === "unknown" && !["queued","processing","failed","reconciling"].includes(item.state) ? "Publication unconfirmed." : ""}
    </span>
    {!reading && item.source === "requested" && item.state === "partial" && item.extraction === "reviewable" && (
      item.refresh_pending === true ? <span>Waiting for processing to finish.</span> :
      item.refresh_pending === false && item.attempt_state === "finished" && <span>Processing finished.</span>
    )}
    {counts && <span>{counts}</span>}
    {item.support === "supported" && <span>Confirmed in the current Graph.</span>}
    {item.support === "partial" && <span>Only some changes are visible in the current Graph.</span>}
    {item.support === "not_visible" && <span>These changes aren’t visible in the current Graph.</span>}
    {item.support === "unknown" && c && c.changed + c.created > 0 && <span>
      {"graph_check_pending" in item && item.graph_check_pending === true ? "Checking current Graph…" : "Current Graph support unconfirmed."}
    </span>}
    {item.support === "unsupported" && <span>This page no longer supports those changes.</span>}
    {item.support === "source_eligible" && <span>This source is still eligible to support the Graph.</span>}
    {(!reading || !item.refresh_pending) && item.extraction === "reviewable" && (item.session || item.campaign_id === worldId) && item.run_id && item.source_artifact_id &&
      <a target="_blank" rel="noopener noreferrer" href={`/ingest?${new URLSearchParams({
        world: worldId, extractionRunId: item.run_id, sourceArtifactId: item.source_artifact_id,
      })}`}>Review evidence (new tab)</a>}
  </>;
}

export function ProcessingReceipt({worldId, documentId, revision, digest, dirty}: {
  worldId: string; documentId: string; revision: number; digest: string; dirty: boolean;
}) {
  const result = useDocumentReceipts(worldId, documentId, revision, digest);
  return <ReceiptDetails {...{result,worldId,revision,digest,dirty}} />;
}

export type ReceiptResult = ReturnType<typeof useDocumentReceipts>;

export function ReceiptDetails({result,worldId,revision,digest,dirty,phase}: {
  phase?:string; result:ReceiptResult; worldId:string; revision:number; digest:string; dirty:boolean;
}) {
  const {data,stale,denied,conflict,retry,observeGraph} = result;
  useEffect(() => observeGraph?.(), [observeGraph]);
  if (conflict) return <div className="build-processing-receipt">
    <span role="status">Processing status could not be confirmed.</span>
    {retry && <button type="button" className="surface-context-action" onClick={retry}>Check again</button>}
  </div>;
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
      <strong>{dirty || mismatch ? "Saved version · " : ""}{phase ?? (current ? receiptLabel(current) : labels[data.state])}{session ? ` · Session ${session}` : ""}</strong>
      {current && <Details worldId={worldId} item={current} reading={!!phase} />}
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

export function receiptSummary(result:ReceiptResult) {
  if (result.denied) return "Check access";
  if (result.conflict) return "Check status";
  if (result.stale) return "Reconnecting…";
  const data = result.data;
  if (!data) return "Checking…";
  const current = data.current;
  if (!current) return data.history.length ? "Earlier result" : "Page status";
  if (current.publication === "failed") return "Publication failed";
  const progress = documentProgress(data,{worldId:data.world_id,documentId:data.document_id,revision:data.revision,digest:data.content_sha256 ?? ""});
  if (progress && current.session) return progressTitle(progress,current);
  if (current.publication === "no_change") return "No changes";
  // Polling is transport state. Keep the latest known outcome visible.
  if (current.state === "partial") return "Needs review";
  if (current.state === "unknown") return "Unconfirmed";
  if (current.state === "interrupted") return "Interrupted";
  if (current.state === "reconciling") return current.extraction === "reviewable" ? "Confirming changes…" : "Confirming status…";
  if (current.state === "queued") return "Queued";
  if (current.state === "failed") return "Processing failed";
  const c = current.counts;
  if (c && current.state === "completed") {
    const counts = [c.created && c.created+" new", c.changed && c.changed+" changed",
      c.held && c.held+" held", c.rejected && c.rejected+" rejected",
      c.unknown && c.unknown+" unconfirmed"].filter(Boolean).join(" · ");
    if (counts) return counts;
  }
  return receiptLabel(current);
}

export function ReceiptMenu({result, label, children, readingDocumentId:documentId, compactTrigger = false, ...basis}: {worldId:string; readingDocumentId?:string; revision:number; digest:string} &
  {dirty:boolean; result:ReceiptResult; label?:string; compactTrigger?:boolean; children?:ReactNode}) {
  const [open,setOpen] = useState(false);
  const title = label || receiptSummary(result);
  const progress = documentId && !basis.dirty && !label && !result.denied && documentProgress(result.data,{...basis,documentId});
  if (documentId && progress && result.data?.current?.session) {
    return <BuildMemory key={progress.operation} basis={{...basis,documentId}} progress={progress}
      receipt={result.data.current} stale={result.stale}>
      <ReceiptDetails {...basis} result={result} phase={progress.phase === "settled" ? "Processed" : title}/>
    </BuildMemory>;
  }
  return <SurfaceContextPopover title="Processing details" align="end" open={open} onOpenChange={setOpen}
    className={compactTrigger ? "build-receipt-menu build-receipt-menu--compact" : "build-receipt-menu"}
    trigger={<button type="button" className={compactTrigger ? "surface-context-action surface-navbar-icon surface-navbar-icon--labeled" : "surface-context-action"}
      data-testid="build-receipt-button" title={compactTrigger ? "Page changed since processing. Open processing details." : title}
      aria-label={title} aria-haspopup="dialog" aria-expanded={open}
      onClick={()=>setOpen(!open)}>
      {compactTrigger && <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
        strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M3 4v6h6M3.4 10a9 9 0 1 1 1.2 7M12 7v5l3 2" /></svg>}
      <span role="status">{label === "Earlier result" ? <>
        <b className="build-history-short">Past</b><span className="build-history-full">{title}</span>
      </> : title}</span></button>}>
    <ReceiptDetails {...basis} result={result}/>
    {children}
  </SurfaceContextPopover>;
}
