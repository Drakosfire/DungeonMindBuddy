import { useEffect, useRef, useState } from "react";
import { authenticatedApiFetch } from "../api/liveApi";
import type { GraphDepiction, InspectionPin } from "../api/nativeGraphInspection";
import type { MediaRecord } from "../media/MediaImageWizard";
import { SavedMediaImage } from "../media/SavedMediaImage";
import { GraphVisualRegion } from "./GraphVisualRegion";

export function GraphDepictions({ entityId, scope, initial }: {
  entityId: string;
  scope: InspectionPin;
  initial: GraphDepiction[];
}) {
  const [depictions, setDepictions] = useState(initial);
  const requested = new URLSearchParams(window.location.search);
  const requestedRegion = requested.get("node") === entityId ? requested.get("region") : null;
  const regionIsPresent = depictions.some(image => image.visual_regions?.some(region => region.region_id === requestedRegion));
  const [picker, setPicker] = useState<{
    previous: string | null;
    images: MediaRecord[];
    cursor: MediaRecord | null;
  } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const request = useRef<AbortController | null>(null);
  const add = useRef<HTMLButtonElement>(null);
  useEffect(() => () => request.current?.abort(), []);

  async function run(action: (signal: AbortSignal) => Promise<void>) {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setBusy(true);
    setError("");
    try {
      await action(controller.signal);
    } catch (cause) {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Image request failed.");
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  function loadImages(previous: string | null, nextPage = false) {
    const page = nextPage ? picker : null;
    if (!nextPage) setPicker(null);
    void run(async signal => {
      const query = new URLSearchParams({ world_id: scope.managed_world_id });
      if (page?.cursor) {
        query.set("before_time", page.cursor.created_at);
        query.set("before_id", page.cursor.asset_id);
      }
      const { response } = await authenticatedApiFetch(`/api/live/media/images/library?${query}`, { signal });
      if (!response.ok) throw new Error("Saved images are unavailable.");
      const result: { items: MediaRecord[] } = await response.json();
      const images = (page?.images ?? []).concat(result.items.filter(image =>
        image.state === "ready" || image.state === "staged"));
      if (!signal.aborted) setPicker({
        previous,
        images,
        cursor: result.items.length >= 30 ? result.items.at(-1) ?? null : null,
      });
    });
  }

  function importImage(file: File, asMap: boolean) {
    void run(async signal => {
      const world = encodeURIComponent(scope.managed_world_id);
      const { response } = await authenticatedApiFetch(`/api/live/media/images/worlds/${world}/${asMap ? "import-map" : "import"}`, {
        method: "POST",
        body: file,
        signal,
      });
      const image = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof image?.detail === "string" ? image.detail : "Image could not be imported.");
      if (!signal.aborted) setPicker(current => current && {
        ...current,
        images: [image, ...current.images.filter(saved => saved.asset_id !== image.asset_id)],
      });
    });
  }

  function change(asset: string | null, previous: string | null) {
    void run(async signal => {
      const world = encodeURIComponent(scope.managed_world_id);
      const { response } = await authenticatedApiFetch(`/api/live/graph-authoring/worlds/${world}/graph-depictions`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          entity_id: entityId,
          campaign_id: scope.campaign_id,
          expected_revision_id: scope.revision_id,
          asset_id: asset,
          previous_asset_id: previous,
        }),
        signal,
      });
      const result = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof result?.detail === "string" ? result.detail : "Image link could not be saved.");
      if (!signal.aborted) {
        setDepictions(result.depictions);
        setPicker(null);
      }
    });
  }

  return <section aria-label="Depictions" className="native-node-dossier graph-node-explorer__group graph-depictions"
    onKeyDown={event => {
      if (event.key === "Escape" && picker && !busy) {
        event.stopPropagation();
        setPicker(null);
        add.current?.focus();
      }
    }}>
    <h3>Depictions</h3>
    {requestedRegion && !regionIsPresent && <p role="status">This region is unavailable among the object's current depictions.</p>}
    {depictions.map((image, index) => <div key={image.asset_id} className="graph-depictions__row">
      <SavedMediaImage assetId={image.asset_id} alt={`Depiction ${index + 1}`} />
      <div className="graph-depictions__actions">
        <button type="button" disabled={busy} onClick={() => loadImages(image.asset_id)}
          aria-label={`Replace depiction ${index + 1}`}><span aria-hidden="true">↻ </span>Replace</button>
        <button type="button" disabled={busy} onClick={() => change(null, image.asset_id)}
          aria-label={`Remove link to depiction ${index + 1}`}><span aria-hidden="true">× </span>Remove link</button>
        {image.visual_state === "failed" && <p>Visual reading unavailable.</p>}
        {(image.visual_state === "pending" || image.visual_state === "running") && <p>Reading image…</p>}
      </div>
      {!!image.visual_regions?.length && <details className="graph-depictions__reading"
        open={image.visual_regions.some(region => region.region_id === requestedRegion) || undefined}>
        <summary>Visual evidence</summary>
        <ul>{image.visual_regions.map(region => <li key={region.region_id}>
          <a href={`/graph?${new URLSearchParams({
            world: scope.managed_world_id, node: entityId, region: region.region_id,
          })}`}>
            {region.kind === "visible_text" ? "Visible text" : "Observation"} · {region.text}
          </a>
          {region.region_id === requestedRegion && <GraphVisualRegion depiction={image} region={region} />}
        </li>)}</ul>
      </details>}
    </div>)}
    <button ref={add} type="button" disabled={busy} onClick={() => loadImages(null)}><span aria-hidden="true">+ </span>Add image</button>
    {busy && <p role="status">Working with saved images…</p>}
    {error && <p role="alert">{error}</p>}
    {picker && <div role="group" aria-label="Choose a saved image" className="graph-depictions__picker">
      <button type="button" disabled={busy} onClick={() => { setPicker(null); add.current?.focus(); }}>
        <span aria-hidden="true">× </span>Close image picker
      </button>
      {[false, true].map(asMap => <label key={String(asMap)}>{asMap ? "Import map" : "Import image"}
        <input type="file" accept="image/png,image/jpeg,image/webp" disabled={busy} onChange={event => {
          const file = event.currentTarget.files?.[0];
          event.currentTarget.value = "";
          if (file) importImage(file, asMap);
        }} />
      </label>)}
      {picker.images.filter(image => !depictions.some(existing => existing.asset_id === image.asset_id)).map(image => {
        const label = image.provenance.authored_prompt ?? image.provenance.prompt ?? (image.provenance.origin === "import" ? "Imported image" : "Saved image");
        return <div key={image.asset_id} className="graph-depictions__row">
          <SavedMediaImage assetId={image.asset_id} alt={label} />
          <button type="button" disabled={busy} onClick={() => change(image.asset_id, picker.previous)} title={label}>
            <span aria-hidden="true">↗ </span>{picker.previous ? "Use as replacement" : "Link image"}
          </button>
        </div>;
      })}
      {picker.cursor && <button type="button" disabled={busy} onClick={() => loadImages(picker.previous, true)}>
        <span aria-hidden="true">↓ </span>More images
      </button>}
      {picker.images.every(image => depictions.some(existing => existing.asset_id === image.asset_id))
        && <p>No other saved images are available.</p>}
    </div>}
  </section>;
}
