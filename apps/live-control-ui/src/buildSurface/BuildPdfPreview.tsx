import {OperationDiagnostics, useOperationTrace} from "../planSurface/components/TraceExplorer";
import "./BuildPdfPreview.css";
import { createPortal } from "react-dom";
import { PdfAdventureEventReview } from "./PdfAdventureEventReview";
import { StartPdfStatblockReview } from "./StartPdfStatblockReview";
import { readPdfCrop } from "./completePdfTextLines";
import { PdfStatblockCandidate } from "./PdfStatblockCandidate";
import { PdfTableCandidate } from "./PdfTableCandidate";
import type { PdfRegionTextRun } from "./parsePdfDiceTable";
import { openRetainedPdf, PdfUploadError, uploadPdfSource, pdfRegionKey, readRetainedPdfRegions, retainedPdfKey, type PdfLocator, type PdfReceipt, type RetainedPdf } from "../api/retainedPdfRegions";
import { authenticatedApiFetch, usesLoopbackLiveApi } from "../api/liveApi";
import { useEffect, useId, useRef, useState, type PointerEvent, type ReactNode } from "react";
import type { PDFDocumentProxy, PDFPageProxy, RenderTask } from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";

type PagePoint = { x: number; y: number };
type PageRectangle = { left: number; top: number; width: number; height: number };

function captureLocator(source: PdfReceipt, page: number, selected: PageRectangle): PdfLocator {
  return {
    source_revision_id: source.source_revision_id,
    content_sha256: source.content_sha256,
    page,
    left: selected.left,
    top: selected.top,
    right: Math.min(1, selected.left + selected.width),
    bottom: Math.min(1, selected.top + selected.height),
  };
}


function pagePoint(event: PointerEvent<HTMLCanvasElement>): PagePoint {
  const bounds = event.currentTarget.getBoundingClientRect();
  const clamp = (value: number) => Math.max(0, Math.min(1, value));
  return {
    x: clamp((event.clientX - bounds.left) / bounds.width),
    y: clamp((event.clientY - bounds.top) / bounds.height),
  };
}

export function CropOcr({ worldId, region, hasPdfText }: { worldId: string; region: PdfLocator; hasPdfText: boolean }) {
  const [trace, inspect] = useOperationTrace(worldId);
  const [instruction, setInstruction] = useState("");
  const [review, setReview] = useState(false);
  const [pending, setPending] = useState(false);
  const [text, setText] = useState("");
  const imageOnly = /^(?:\s*<\|ref\|>image<\|\/ref\|><\|det\|>\[\[[\d,\s]+\]\]<\|\/det\|>)+\s*$/.test(text);
  const [error, setError] = useState("");

  async function read(withBuddy: boolean) {
    inspect(undefined);
    setReview(withBuddy);
    setPending(true);
    setError("");
    setText("");
    try {
      const { response } = await authenticatedApiFetch(`/api/live/agent/worlds/${encodeURIComponent(worldId)}/build-pdf-sources/${withBuddy ? "review" : "ocr"}`, {
        method: "POST",
        body: JSON.stringify(withBuddy ? { region, instruction, trace: true } : {...region, trace: true}),
      });
      const result = await response.json();
      const record = result.trace;
      if (!withBuddy && record?.schema === "buddy_operation_trace_v1" && record.world_id === worldId
          && record.operation === "PDF transcription") inspect(record);
      if (withBuddy && record?.schema === "buddy_operation_trace_v1" && record.world_id === worldId
          && Object.entries(region).every(([key, value]) => record.result?.region?.[key] === value)
          && (response.ok ? record.result.text === result.text && Object.entries(region).every(
            ([key, value]) => result.region?.[key] === value) : record.result.text === null)) {
        inspect(record);
      }
      if (!response.ok || typeof result.text !== "string") {
        throw new Error(typeof result.detail === "string" ? result.detail : "Could not read the capture.");
      }
      if (withBuddy && !Object.entries(region).every(([key, value]) => result.region?.[key] === value)) {
        throw new Error("Buddy’s reply did not match the selected PDF region.");
      }
      setText(result.text);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not read the capture.");
    } finally {
      setPending(false);
    }
  }

  return (
    <div>
      <button type="button" disabled={pending} onClick={() => void read(false)}>
        {pending ? "Reading capture…" : hasPdfText ? "Try OCR instead" : "Read capture with OCR"}
      </button>
      <label>Instructions for Buddy (optional)
        <textarea rows={2} value={instruction} onChange={event => setInstruction(event.target.value)} />
      </label>
      <button type="button" disabled={pending} onClick={() => void read(true)}>Ask Buddy about this capture</button>
      {error && <p role="alert">{error}</p>}
      {trace?.world_id === worldId && <OperationDiagnostics trace={trace} />}
      {imageOnly && <p role="status">OCR found an image in this region without transcribing any text.</p>}
      {text && !imageOnly && <label>{review ? `Buddy’s review · Page ${region.page}` : "OCR transcription"}<textarea readOnly rows={8} value={text} /></label>}
      {!review && text && !imageOnly && <PdfAdventureEventReview key={pdfRegionKey(region)} worldId={worldId} locator={region} text={text} />}
      {!review && text && !imageOnly && <PdfStatblockCandidate requireComplete text={text} locator={region} />}
    </div>
  );
}

function CropPreviewImage({ canvas, page }: { canvas: HTMLCanvasElement; page: number }) {
  const [url, setUrl] = useState<string>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    let objectUrl: string | undefined;
    canvas.toBlob(blob => {
      if (!active) return;
      if (!blob) {
        setFailed(true);
        return;
      }
      objectUrl = URL.createObjectURL(blob);
      setUrl(objectUrl);
    });
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [canvas]);
  if (failed) return <p role="alert">Could not generate the crop preview.</p>;
  if (!url) return <p role="status">Preparing crop preview…</p>;
  return <img src={url} alt={`Captured region of page ${page}`} style={{ maxWidth: "100%" }} />;
}

function projectText(
  items: Awaited<ReturnType<PDFPageProxy["getTextContent"]>>["items"],
  viewport: ReturnType<PDFPageProxy["getViewport"]>,
) {
  return items.flatMap(item => {
    if (!("str" in item)) return [];
    const [a, b, c, d, x, y] = item.transform;
    const vertical = item.dir === "ttb";
    const advanceScale = vertical ? Math.hypot(c, d) : Math.hypot(a, b);
    const extent = vertical ? item.height : item.width;
    const advance = advanceScale ? extent / advanceScale : 0;
    const point = (along: number, across: number): [number, number] => {
      const [viewX, viewY] = viewport.convertToViewportPoint(
        vertical ? x + a * across - c * along : x + a * along + c * across,
        vertical ? y + b * across - d * along : y + b * along + d * across,
      );
      return [viewX / viewport.width, viewY / viewport.height];
    };
    const corners = [point(0, 0), point(advance, 0), point(0, 1), point(advance, 1)];
    const xs = corners.map(([nx]) => nx);
    const ys = corners.map(([, ny]) => ny);
    return [{
      text: item.str,
      endOfLine: item.hasEOL,
      center: point(advance / 2, 0.5),
      hasExtent: advance > 0,
      bounds: { left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...ys), bottom: Math.max(...ys) },
    }];
  });
}

function capturePage(source: PDFPageProxy, page: number, isCurrent: () => boolean) {
  const viewport = source.getViewport({ scale: 1 });
  let text: Promise<ReturnType<typeof projectText>> | undefined;
  return {
    page,
    viewport,
    readText: () => text ??= source.getTextContent()
      .then(({ items }) => isCurrent() ? projectText(items, viewport) : [])
      .catch(error => {
        text = undefined;
        throw error;
      }),
  };
}

function restoredSelection(locator?: PdfLocator) {
  return locator && {
    start: { x: locator.left, y: locator.top },
    end: { x: locator.right, y: locator.bottom },
  };
}

export function PdfPages({ file, worldId, restored, initialReceipt, onRetained, readOnly = false, navigationHost, toolbarControls }: {
  file: File; worldId?: string; restored?: PdfLocator; initialReceipt?: PdfReceipt;
  onRetained?: (locator: PdfLocator) => void;
  readOnly?: boolean;
  navigationHost?: HTMLElement | null;
  toolbarControls?: ReactNode;
}) {
  const [admission] = useState(() => ({ id: crypto.randomUUID(), createdAt: new Date().toISOString() }));
  const [receipt, setReceipt] = useState<PdfReceipt | undefined>(restored ?? initialReceipt);
  const [sourcePending, setSourcePending] = useState(false);
  const [sourceNotice, setSourceNotice] = useState<{ id: number; error?: string }>();
  const [statblockRegions, setStatblockRegions] = useState<PdfLocator[]>(() => restored ? [restored] : []);

  async function retainSource(): Promise<PdfReceipt> {
    if (receipt) return receipt;
    const admitted = await uploadPdfSource(worldId!, file, admission);
    setReceipt(admitted);
    return admitted;
  }

  async function retainOrSaveShortcut(button: HTMLButtonElement, id: number, selected: PageRectangle) {
    if (!worldId || sourcePending) return;
    const path = `/api/live/agent/worlds/${encodeURIComponent(worldId)}/build-pdf-sources`;
    setSourcePending(true);
    setSourceNotice(undefined);
    try {
      if (!receipt) {
        const admitted = await retainSource();
        onRetained?.(captureLocator(admitted, page, selected));
        // Without shortcuts the upload button disappears after admission.
        if (!onRetained && button.matches(":focus") && captureSequence.current === id) {
          button.closest("details")?.querySelector("summary")?.focus();
        }
      } else {
        const locator = captureLocator(receipt, page, selected);
        const { response } = await authenticatedApiFetch(`${path}/region:validate`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(locator),
        });
        if (response.status !== 204) throw new Error();
        onRetained?.(locator);
      }
      setSourceNotice({ id });
    } catch (failure) {
      setSourceNotice({ id, error: failure instanceof PdfUploadError ? failure.message :
        receipt ? "Could not validate this retained PDF region." : "Could not retain this PDF." });
    } finally {
      setSourcePending(false);
    }
  }

  const cropTextId = useId();
  const canvas = useRef<HTMLCanvasElement>(null);
  const [document, setDocument] = useState<PDFDocumentProxy>();
  const [zoom, setZoom] = useState(100);
  const [page, setPage] = useState(restored?.page ?? 1);
  const [error, setError] = useState("");
  const [renderedPage, setRenderedPage] = useState<ReturnType<typeof capturePage>>();
  const drag = useRef<{ pointerId: number; start: PagePoint } | undefined>(undefined);
  const [region, setRegion] = useState(() => restoredSelection(restored));
  const [lastSelection, setLastSelection] = useState(restored);
  const [retry, setRetry] = useState(0);
  // The review picker supplies a fresh locator even when jumping back to the same region.
  if (readOnly && restored && restored !== lastSelection) {
    setLastSelection(restored);
    setPage(restored.page);
    setRegion(restoredSelection(restored));
    if (error) {
      setError("");
      setDocument(undefined);
      setRetry(current => current + 1);
    }
  }
  const captureSequence = useRef(0);
  const [capture, setCapture] = useState<{ id: number; canvas: HTMLCanvasElement; region: PageRectangle }>();
  const [capturedText, setCapturedText] = useState<string>();
  const [capturedRuns, setCapturedRuns] = useState<PdfRegionTextRun[]>([]);
  const [completeLines, setCompleteLines] = useState("");
  const [clippedText, setClippedText] = useState(false);
  const [textError, setTextError] = useState(false);
  const rectangle = region && {
    left: Math.min(region.start.x, region.end.x),
    top: Math.min(region.start.y, region.end.y),
    width: Math.abs(region.start.x - region.end.x),
    height: Math.abs(region.start.y - region.end.y),
  };

  function clearSelection() {
    drag.current = undefined;
    setRegion(undefined);
    setCapture(undefined);
  }

  function changePage(next: number) {
    clearSelection();
    setRenderedPage(undefined);
    setPage(next);
  }

  const selectedRegion = rectangle?.width && rectangle.height ? rectangle : undefined;

  const activeRegion = selectedRegion ?? capture?.region;
  const capturedLocator = capture && receipt && captureLocator(receipt, page, capture.region);
  const capturedKey = capturedLocator && pdfRegionKey(capturedLocator);
  const alreadyAdded = !!capturedKey && statblockRegions.some(item => pdfRegionKey(item) === capturedKey);

  function removeRegion(removed: PdfLocator) {
    if (receipt && activeRegion && pdfRegionKey(removed) === pdfRegionKey(captureLocator(receipt, page, activeRegion))) {
      clearSelection();
    }
    setStatblockRegions(current => current.filter(item => item !== removed));
  }

  function captureRegion() {
    const source = canvas.current;
    if (!rectangle || !source || !rectangle.width || !rectangle.height) return;
    const crop = window.document.createElement("canvas");
    crop.width = Math.ceil(rectangle.width * source.width);
    crop.height = Math.ceil(rectangle.height * source.height);
    const context = crop.getContext("2d");
    if (!context) return;
    context.drawImage(source, rectangle.left * source.width, rectangle.top * source.height,
      rectangle.width * source.width, rectangle.height * source.height,
      0, 0, crop.width, crop.height);
    setCapturedText(undefined);
    setCapturedRuns([]);
    setCompleteLines("");
    setClippedText(false);
    setTextError(false);
    setCapture({ id: ++captureSequence.current, canvas: crop, region: rectangle });
  }

  useEffect(() => {
    let cancelled = false;
    let destroy: (() => Promise<void>) | undefined;
    async function load() {
      try {
        if (file.size > 32 * 1024 * 1024) {
          if (!cancelled) setError("Choose a PDF that is 32 MiB or smaller.");
          return;
        }
        const data = new Uint8Array(await file.arrayBuffer());
        if (new TextDecoder().decode(data.subarray(0, 5)) !== "%PDF-") {
          throw new Error("Invalid PDF header");
        }
        const pdf = await import("pdfjs-dist");
        if (cancelled) return;
        pdf.GlobalWorkerOptions.workerSrc = workerUrl;
        const task = pdf.getDocument({ data, enableXfa: false });
        destroy = () => task.destroy();
        const loaded = await task.promise;
        if (!cancelled) setDocument(loaded);
      } catch {
        if (!cancelled) setError("This PDF could not be opened. Check that the file is readable and unlocked.");
      }
    }
    void load();
    return () => {
      cancelled = true;
      void destroy?.().catch(() => {});
    };
  }, [file, retry]);

  useEffect(() => {
    if (!document) return;
    let cancelled = false;
    let render: RenderTask | undefined;
    async function draw(pdf: PDFDocumentProxy) {
      try {
        const source = await pdf.getPage(page);
        const target = canvas.current;
        if (cancelled || !target) return;
        const ready = capturePage(source, page, () => !cancelled);
        const natural = ready.viewport;
        const viewport = source.getViewport({ scale: 1000 / Math.max(natural.width, natural.height) });
        target.width = Math.ceil(viewport.width);
        target.height = Math.ceil(viewport.height);
        render = source.render({ canvas: target, viewport, annotationMode: 0 });
        await render.promise;
        if (!cancelled) setRenderedPage(ready);
      } catch {
        if (!cancelled) setError("This page could not be rendered.");
      }
    }
    void draw(document);
    return () => {
      cancelled = true;
      render?.cancel();
    };
  }, [document, page]);

  useEffect(() => {
    if (!renderedPage || !capture) return;
    let cancelled = false;
    async function readRegion(ready: ReturnType<typeof capturePage>, region: PageRectangle) {
      try {
        const items = await ready.readText();
        if (cancelled) return;
        const crop = readPdfCrop(items, region);
        setCapturedRuns(crop.runs);
        setCapturedText(crop.captured);
        setCompleteLines(crop.lines);
        setClippedText(crop.clipped);
      } catch {
        if (!cancelled) setTextError(true);
      }
    }
    void readRegion(renderedPage, capture.region);
    return () => { cancelled = true; };
  }, [renderedPage, capture]);

  const highlight = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!readOnly || !region || renderedPage?.page !== page) return;
    const marker = highlight.current;
    const pane = marker?.closest<HTMLElement>(".build-source-workspace__pane");
    if (!marker || !pane) return;
    // Move only the source pane. A large selection should start at its top left.
    const bounds = marker.getBoundingClientRect();
    const frame = pane.getBoundingClientRect();
    const offset = (start: number, size: number, available: number) => {
      if (start >= 0 && start + size <= available) return 0;
      return start - Math.max(0, (available - size) / 2);
    };
    pane.scrollLeft += offset(bounds.left - frame.left, bounds.width, pane.clientWidth);
    pane.scrollTop += offset(bounds.top - frame.top, bounds.height, pane.clientHeight);
  }, [readOnly, region, renderedPage, page, zoom]);

  const navigation = document && <>
          <button type="button" disabled={page === 1} onClick={() => changePage(page - 1)} aria-label="Previous page" title="Previous page">{readOnly ? "‹" : "Previous page"}</button>
          <span role="status"> Page {page} of {document.numPages} </span>
          <button type="button" disabled={page === document.numPages} onClick={() => changePage(page + 1)} aria-label="Next page" title="Next page">{readOnly ? "›" : "Next page"}</button>
          {readOnly ? <label>
            <select aria-label="Zoom" title="Zoom" value={zoom} onChange={event => setZoom(Number(event.target.value))}>
              {[75, 100, 125, 150, 200].map(level => <option key={level} value={level}>{level}%</option>)}
            </select>
          </label> : <p>Drag across the page to select a region.</p>}
  </>;

  return (
    <section aria-label="PDF preview">
      {(error || !document) && toolbarControls}
      {error ? <p role="alert">{error}</p> : !document ? <p role="status">Opening PDF…</p> : (
        <>
          <header className={readOnly ? undefined : "pdf-extractor-toolbar"} aria-label={readOnly ? undefined : "PDF extractor controls"}>
          {toolbarControls}
          {!navigationHost && <strong>{file.name}</strong>}
          {navigationHost ? createPortal(navigation, navigationHost) : navigation}
          {!readOnly && <><button type="button" disabled={renderedPage?.page !== page || !rectangle?.width || !rectangle.height} onClick={captureRegion}>
            Capture region
          </button>
          {region && <button type="button" onClick={clearSelection}>
            Clear selection
          </button>}
          {capture && (
            <section aria-label={`Capture from page ${page}`}>
              {worldId && capturedLocator && <button type="button"
                onClick={() => setStatblockRegions(current => [...current, capturedLocator])}
                disabled={alreadyAdded}>
                {alreadyAdded ? "Region added" : "Add another region"}
              </button>}
              <details>
                <summary>Crop tools</summary>
                {worldId && (!receipt || onRetained) && <button type="button" aria-disabled={sourcePending}
                  onClick={event => void retainOrSaveShortcut(event.currentTarget, capture.id, capture.region)}>
                  {sourcePending ? "Saving…" : receipt ? "Save region shortcut" : "Retain PDF source"}
                </button>}
                {sourceNotice?.id === capture.id && (sourceNotice.error
                  ? <p role="alert">{sourceNotice.error}</p>
                  : <p role="status">{onRetained ? "Region shortcut added." : "PDF retained."}</p>)}
                {textError ? <p role="alert">The PDF text layer could not be read.</p>
                  : capturedText === undefined ? <p role="status">Reading the PDF text layer…</p>
                  : capturedText ? (
                    <div className="pdf-crop-text">
                      <label htmlFor={cropTextId}>Text from the PDF layer</label>
                      <span id={`${cropTextId}-hint`}>Check against the image. Partial lines may be missing or extend beyond the crop.</span>
                      <textarea id={cropTextId} aria-describedby={`${cropTextId}-hint`} readOnly value={capturedText} rows={3} />
                    </div>
                  ) : <p role="status">No PDF text runs were selected. The crop may still contain visible text.</p>}
                {clippedText && <p role="status">Some PDF text lines may extend outside the capture. Widen the selection or check the image before using the extracted fields.</p>}
                {capturedLocator && capturedText && <PdfStatblockCandidate
                  key={JSON.stringify([page, capture.region, capturedText])}
                  text={completeLines}
                  locator={capturedLocator}
                />}
                {capturedLocator && capturedText && <PdfTableCandidate
                  key={JSON.stringify([page, capture.region, capturedText, clippedText])}
                  items={capturedRuns}
                  locator={capturedLocator}
                  clipped={clippedText}
                />}
                {worldId && capturedLocator && (textError || capturedText !== undefined) && usesLoopbackLiveApi() && (
                  <CropOcr key={capture.id} worldId={worldId} region={capturedLocator} hasPdfText={Boolean(capturedText)} />
                )}
              </details>
            </section>
          )}</>}
      {worldId && <StartPdfStatblockReview
        worldId={worldId}
        regions={statblockRegions}
        prepareWholePdf={document ? async () => {
          if (sourcePending) throw new Error("Wait for the PDF source to finish opening.");
          const source = await retainSource();
          const fullPage = { left: 0, top: 0, width: 1, height: 1 };
          return Array.from({ length: document.numPages }, (_, index) =>
            captureLocator(source, index + 1, fullPage));
        } : undefined}
        prepareRegions={activeRegion || statblockRegions.length ? async () => {
          if (!activeRegion) return statblockRegions;
          if (sourcePending) throw new Error("Wait for the PDF source to finish opening.");
          const locator = captureLocator(await retainSource(), page, activeRegion);
          onRetained?.(locator);
          const key = pdfRegionKey(locator);
          return statblockRegions.some(region => pdfRegionKey(region) === key)
            ? statblockRegions : [...statblockRegions, locator];
        } : undefined}
        onRemoveRegion={removeRegion}
      />}
          </header>
          <div style={{ position: "relative", width: readOnly ? `${zoom}%` : "fit-content", maxWidth: readOnly ? undefined : "100%" }}>
            <canvas
              key={page}
              ref={canvas}
              aria-label={`PDF page ${page}`}
              style={{ display: "block", width: readOnly ? "100%" : undefined, maxWidth: "100%", height: "auto", touchAction: readOnly ? "auto" : "none", cursor: readOnly ? undefined : "crosshair" }}
              onPointerDown={event => {
                if (readOnly || renderedPage?.page !== page || event.button !== 0 || drag.current) return;
                const start = pagePoint(event);
                event.currentTarget.setPointerCapture(event.pointerId);
                drag.current = { pointerId: event.pointerId, start };
                setCapture(undefined);
                setRegion({ start, end: start });
              }}
              onPointerMove={event => {
                if (drag.current?.pointerId !== event.pointerId) return;
                setRegion({ start: drag.current.start, end: pagePoint(event) });
              }}
              onPointerUp={event => {
                if (drag.current?.pointerId !== event.pointerId) return;
                setRegion({ start: drag.current.start, end: pagePoint(event) });
                drag.current = undefined;
              }}
              onLostPointerCapture={() => {
                if (!drag.current) return;
                drag.current = undefined;
                setRegion(undefined);
              }}
            />
            {rectangle && <div ref={highlight} aria-hidden="true" style={{
              position: "absolute", pointerEvents: "none", outline: "2px solid #b18127",
              background: "#b1812733", left: `${rectangle.left * 100}%`, top: `${rectangle.top * 100}%`,
              width: `${rectangle.width * 100}%`, height: `${rectangle.height * 100}%`,
            }} />}
          </div>
          {!readOnly && capture && <CropPreviewImage key={capture.id} canvas={capture.canvas} page={page} />}
        </>
      )}
    </section>
  );
}

export function BuildPdfPreview({ worldId, initialFile, initialRetained, onPdfOpen, toolbarControls, persistShortcuts = true }: { worldId?: string; initialFile?: File; initialRetained?: RetainedPdf | string; onPdfOpen?: () => void; toolbarControls?: ReactNode; persistShortcuts?: boolean }) {
  const [selection, setSelection] = useState<{ file: File; version: number; receipt?: PdfReceipt; restored?: PdfLocator } | undefined>(() => initialFile ? { file: initialFile, version: 0 } : undefined);
  const [reopenError, setReopenError] = useState("");
  const [reopening, setReopening] = useState(false);
  const [retained, setRetained] = useState<RetainedPdf[]>(() =>
    persistShortcuts && worldId ? readRetainedPdfRegions(worldId) : []);
  function saveLocator(locator: PdfLocator) {
    if (!worldId || !selection) return;
    const entry = { name: selection.file.name, locator };
    setRetained(previous => [entry, ...previous.filter(
      saved => pdfRegionKey(saved.locator) !== pdfRegionKey(locator),
    )]);
    try {
      localStorage.setItem(retainedPdfKey(worldId) + pdfRegionKey(locator), JSON.stringify(entry));
    } catch {
      setReopenError("Browser storage is unavailable. This region can be reopened until you leave this view.");
    }
  }
  function forgetShortcut(entry: RetainedPdf) {
    if (!worldId) return;
    const key = pdfRegionKey(entry.locator);
    try {
      localStorage.removeItem(retainedPdfKey(worldId) + key);
    } catch {
      setReopenError("Could not remove this shortcut from browser storage.");
      return;
    }
    setRetained(previous => previous.filter(saved => pdfRegionKey(saved.locator) !== key));
    setReopenError("");
  }

  async function reopen(target: RetainedPdf | string, signal?: AbortSignal) {
    if (!worldId || (reopening && !signal)) return;
    setReopening(true);
    setReopenError("");
    try {
      const opened = await openRetainedPdf(worldId, target, signal);
      if (signal?.aborted) return;
      if (!opened) {
        setReopenError("This retained PDF could not be found.");
        return;
      }
      onPdfOpen?.();
      setSelection(previous => ({ ...opened, version: (previous?.version ?? 0) + 1 }));
    } catch {
      if (!signal?.aborted) setReopenError("Could not reopen the retained PDF.");
    } finally {
      if (!signal?.aborted) setReopening(false);
    }
  }
  useEffect(() => {
    if (!initialRetained) return;
    const request = new AbortController();
    void reopen(initialRetained, request.signal);
    return () => request.abort();
  }, [initialRetained, worldId]);

  function select(file: File) {
    onPdfOpen?.();
    setSelection(previous => ({ file, version: (previous?.version ?? 0) + 1 }));
  }

  return (
    <div
      onDragOver={event => event.preventDefault()}
      onDrop={event => {
        event.preventDefault();
        if (initialRetained) return;
        const file = event.dataTransfer.files[0];
        if (file) select(file);
      }}
    >
      {!initialRetained && <label>
        Choose or drop a PDF
        <input type="file" accept="application/pdf,.pdf" onChange={event => {
          const file = event.currentTarget.files?.[0];
          if (file) select(file);
          event.currentTarget.value = "";
        }} />
      </label>}
      {!initialRetained && retained.length > 0 && <ul aria-label="Retained PDFs">
        {retained.map(entry => <li key={pdfRegionKey(entry.locator)}>
          <button type="button" disabled={reopening} onClick={() => void reopen(entry)}>
            {entry.name} · Page {entry.locator.page}
          </button>
          <button type="button" disabled={reopening} onClick={() => forgetShortcut(entry)}
            aria-label={`Remove shortcut for ${entry.name} · Page ${entry.locator.page}`}>
            Remove shortcut
          </button>
        </li>)}
      </ul>}
      {reopening && initialRetained && <p role="status">Opening PDF…</p>}
      {reopenError && <p role="alert">{reopenError}</p>}
      {selection && <PdfPages key={`${worldId ?? ""}:${selection.version}`} file={selection.file} worldId={worldId} initialReceipt={selection.receipt} restored={selection.restored} onRetained={persistShortcuts ? saveLocator : undefined} toolbarControls={toolbarControls} />}
    </div>
  );
}
