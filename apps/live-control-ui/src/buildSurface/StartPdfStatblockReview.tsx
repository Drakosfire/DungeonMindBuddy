import {useOperationTrace,OperationDiagnostics} from "../planSurface/components/TraceExplorer";
import {getNativeGraphAccessGeneration} from "../api/liveTransport";
import {passReviewTrace} from "./pdfReviewDiagnostics";
import { useEffect, useRef, useState } from "react";
import { authenticatedApiFetch } from "../api/liveApi";
import { pdfRegionKey, type PdfLocator } from "../api/retainedPdfRegions";
import { SurfaceNavbarIconButton } from "../surfaceInteraction/contextHost/SurfaceNavbarIconButton";

function regionPosition({ left, top, right, bottom }: PdfLocator) {
  const row = bottom <= 0.5 ? "top" : top >= 0.5 ? "bottom" : "";
  const column = right <= 0.5 ? "left" : left >= 0.5 ? "right" : "";
  return [row, column].filter(Boolean).join(" ") || (right - left === 1 && bottom - top === 1 ? "whole page" : "center");
}

export function StartPdfStatblockReview({
  worldId, regions, onRemoveRegion, prepareRegions, prepareWholePdf,
}: {
  worldId: string;
  regions: PdfLocator[];
  prepareWholePdf?: () => Promise<PdfLocator[]>;
  prepareRegions?: () => Promise<PdfLocator[]>;
  onRemoveRegion: (region: PdfLocator) => void;
}) {
  const mounted = useRef(false);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  const [id] = useState(() => crypto.randomUUID());
  const [trace, inspect] = useOperationTrace(worldId);
  const [pending, setPending] = useState(false);
  const [saved, setSaved] = useState(false);
  const [conflict, setConflict] = useState(false);
  const [error, setError] = useState("");
  const [edition, setEdition] = useState("");
  const [instruction, setInstruction] = useState("");

  function describeFailure(detail: unknown): string {
    const record = detail && typeof detail === "object" ? detail as Record<string, unknown> : {};
    const code = typeof record.code === "string" && /^[a-z0-9][a-z0-9_-]{0,79}$/.test(record.code)
      ? record.code
      : null;
    const suffix = code ? ` (${code})` : "";
    if (code === "pdf_statblock_extraction_incomplete") {
      const missing = Array.isArray(record.missing_details)
        ? record.missing_details.filter((item): item is string => typeof item === "string" && item.trim().length > 0)
        : [];
      return missing.length
        ? `The selected regions do not support a complete statblock yet: ${missing.join("; ")}.${suffix}`
        : `The selected regions do not support a complete statblock yet.${suffix}`;
    }
    if (code === "pdf_statblock_output_invalid") {
      return `Buddy’s response did not match the statblock format.${suffix}`;
    }
    if (code === "pdf_statblock_ocr_unavailable") {
      return `Buddy could not read the selected regions with OCR. Try again later or adjust the regions.${suffix}`;
    }
    if (code === "pdf_statblock_generation_unavailable") {
      return `Buddy could not generate a structured statblock from the selected regions. Try again later.${suffix}`;
    }
    if (code === "invalid_pdf_statblock_extraction_request") {
      return `The selected regions could not be used for this review. Re-select them and try again.${suffix}`;
    }
    return `Buddy could not create a statblock review from these regions${suffix}.`;
  }

  async function start(prepare = prepareRegions, wholePdf = false) {
    if ((!regions.length && !prepare) || pending) return;
    inspect(undefined);
    const epoch = getNativeGraphAccessGeneration();
    const startUrl = window.location.href;
    setPending(true);
    setError("");
    try {
      const selected = prepare ? await prepare() : regions;
      const source = `/api/live/agent/worlds/${encodeURIComponent(worldId)}/build-pdf-sources/statblock-reviews/${id}/from-regions`;
      const { response } = await authenticatedApiFetch(source, {
        method: "POST",
        body: JSON.stringify({ regions: selected, instruction, trace: true, ...(wholePdf ? { whole_pdf: true } : {}), ...(edition ? { edition } : {}) }),
      });
      const result = await response.json().catch(() => null);
      if (!mounted.current || epoch !== getNativeGraphAccessGeneration()) return;
      const record = result?.trace;
      const matches = record?.schema === "buddy_operation_trace_v1" && record.world_id === worldId
        && record.operation === "Statblock extraction · "+id;
      if (matches) inspect(record);
      if (response.status === 409) {
        setConflict(true);
        return;
      }
      if (!response.ok) {
        throw new Error(describeFailure(result?.detail));
      }
      if (prepare && mounted.current && window.location.href === startUrl) {
        const location = new URL(startUrl);
        location.searchParams.set("world", worldId);
        location.searchParams.set("pdfReview", id);
        window.history.pushState(window.history.state, "", location);
        const event = new PopStateEvent("popstate");
        if (matches) passReviewTrace(record,epoch,event);
        window.dispatchEvent(event);
      }
      setSaved(true);
    } catch (failure) {
      setError(failure instanceof Error && failure.message ? failure.message : "Buddy could not create a statblock review.");
    } finally {
      setPending(false);
    }
  }

  if (!regions.length && !prepareRegions && !prepareWholePdf && !pending && !saved && !conflict && !error) return null;

  return <section aria-label="Statblock review source regions">
    {regions.length > 0 && <ul className="pdf-selected-regions" aria-label="Selected statblock regions">
      {regions.map((region, index) => <li key={pdfRegionKey(region)}>
        <svg aria-hidden="true" width="18" height="24" viewBox="0 0 18 24">
          <rect x="1" y="1" width="16" height="22" rx="1" fill="none" stroke="currentColor" />
          <rect x={1 + region.left * 16} y={1 + region.top * 22}
            width={(region.right - region.left) * 16} height={(region.bottom - region.top) * 22}
            fill="currentColor" stroke="currentColor" />
        </svg>
        Region {index + 1} · Page {region.page}
        <SurfaceNavbarIconButton icon="remove" disabled={pending || saved}
          label={`Remove region ${index + 1} from page ${region.page}, ${regionPosition(region)}`}
          onClick={event => {
            const item = event.currentTarget.closest("li");
            const neighbor = item?.nextElementSibling ?? item?.previousElementSibling;
            (neighbor?.querySelector("button") ?? item?.closest("section")?.querySelector<HTMLElement>("summary, a"))?.focus();
            onRemoveRegion(region);
          }} />
      </li>)}
    </ul>}
    {trace?.world_id===worldId && <OperationDiagnostics trace={trace}/>}
    {saved || conflict ? <>
      <a target="_blank" rel="noopener" href={`/build?${new URLSearchParams({ world: worldId, pdfReview: id }).toString()}`}>
        {conflict ? "Open existing statblock review" : "Open statblock review"}
      </a>
    </> : <>
      <details>
        <summary>Extraction options</summary>
      <label>D&D edition (optional)
        <select value={edition} onChange={event => setEdition(event.target.value)} disabled={pending}>
          <option value="">Use source edition</option>
          <option value="2014">2014</option>
          <option value="2024">2024</option>
        </select>
      </label>
      <label>Guidance for Buddy (optional)
        <textarea rows={2} value={instruction} onChange={event => setInstruction(event.target.value)} disabled={pending} />
      </label>
      </details>
      {prepareWholePdf && <button type="button" disabled={pending} onClick={() => void start(prepareWholePdf, true)}>
        Extract whole PDF
      </button>}
      {(regions.length > 0 || prepareRegions) && <button type="button" onClick={() => void start()} disabled={(!regions.length && !prepareRegions) || pending}>
        {pending ? "Preparing statblock…" : prepareRegions ? "Extract statblock" : "Create statblock review"}
      </button>}
    </>}
    {pending && <p role="status">Reading selected regions and preparing the review…</p>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
