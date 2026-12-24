import { VisualDiagnostics } from './VisualDiagnostics';
import {OperationDiagnostics, useOperationTrace, type OperationTrace} from '../planSurface/components/TraceExplorer';
import {resumeLibrary} from "./useToolboxImages";
import { importWorldImage } from "./importWorldImage";
import { useSelectedWorld } from '../selectedWorld/SelectedWorldContext';
import { guestBuildActive } from '../guestWorld/guestBuildSession';
import {useTourNavigationGuard} from '../guidedTour/Navigation';
import {useTourImage} from '../guidedTour/ImageObservations';
import { useEffect, useId, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { authenticatedApiFetch } from '../api/liveApi';
import './MediaImageWizard.css';
import { OriginalImageDownload } from './OriginalImageDownload';
import { ImageContextEdit } from './ImageContextEdit';
import { getNativeGraphAccessGeneration } from '../api/liveApi';

type Model = { id: string; label: string; formats: string[]; controls: string[]; description?: string };
export type GeneratedMediaImage = { data_url: string; media_type: string; asset_id: string; state: string; delivery_url?: string | null };
export type MediaRecord = { asset_id: string; state: string; mime_type: string; data_url?: string; delivery_url?: string | null; created_at: string; provenance: { origin?: string; prompt?: string; authored_prompt?: string; model?: string; settings?: Record<string, unknown> } };
export type ImageGenerationResult = { trace?: OperationTrace; images: GeneratedMediaImage[]; model: string; prompt: string; observation?: { latency_ms?: number; cost_usd?: number | null } };
export type ImageGenerationInput = { prompt: string; model: string; width: number; height: number; options: Record<string, string | number>; purpose?: 'illustration' | 'map'; preparation_id?: string };
type CatalogModel = { endpoint_id: string; metadata: Record<string, unknown>; executable_model: string | null; selectable: boolean };
type CatalogPage = { models: CatalogModel[]; next_cursor: string | null; has_more: boolean; fetched_at: string };
export type ImageGenerationPort = {
  upload?: typeof importWorldImage;
  remove?: (record: MediaRecord) => Promise<void>;
  capabilities: (worldId?: string) => Promise<{ configured: boolean; library_ready: boolean; storage_configured: boolean; models: Model[]; default_model_id?: string; map_framing?: string }>;
  catalog?: (cursor?: string, worldId?: string) => Promise<CatalogPage>;
  list: (cursor?: string, worldId?: string) => Promise<{ items: MediaRecord[] }>;
  get: (assetId: string) => Promise<MediaRecord>;
  save: (assetId: string) => Promise<MediaRecord>;
  generate: (input: ImageGenerationInput) => Promise<ImageGenerationResult>;
};
async function request(path: string, input?: ImageGenerationInput | Record<string, never>) {
  const { response } = await authenticatedApiFetch(`/api/live/media/images/${path}`, input ? { method: 'POST', body: JSON.stringify(input) } : undefined);
  const body = await response.json();
  if (!response.ok) throw Object.assign(new Error(typeof body.detail === 'string' ? body.detail : body.detail?.message ?? 'Image generation is unavailable.'),{trace:body.trace});
  return body;
}
const livePort: ImageGenerationPort = {
  upload: importWorldImage,
  async remove(record) {
    const { response } = await authenticatedApiFetch("/api/live/media/images/" + encodeURIComponent(record.asset_id), {
      method: "DELETE", headers: { "If-Match": JSON.stringify(record.created_at + "/" + record.state) },
    });
    if (response.status !== 204) {
      const message = (await response.json().catch(() => null))?.detail;
      throw new Error(typeof message === "string" ? message : "Could not confirm deletion. Refresh the library and try again.");
    }
  },
  capabilities: worldId => request('capabilities' + (worldId ? '?' + new URLSearchParams({world_id: worldId}) : '')), catalog: (cursor, worldId) => {
    const query = new URLSearchParams();
    if (cursor) query.set('cursor', cursor);
    if (worldId) query.set('world_id', worldId);
    return request('catalog' + (query.size ? '?' + query : ''));
  }, generate: input => request('generate', input),
  list: (cursor = '', worldId) => {
    const query = new URLSearchParams(cursor);
    if (worldId) query.set('world_id', worldId);
    return request('library' + (query.size ? '?' + query : ''));
  }, get: id => request(id), save: id => request(id + '/save', {}),
};

/** Lazy owner-authenticated previews; library reads never run generation or upload. */
function LibraryThumbnail({ record, port }: { record: MediaRecord; port: ImageGenerationPort }) {
  const holder = useRef<HTMLSpanElement>(null);
  const [source, setSource] = useState(record.delivery_url ?? record.data_url ?? '');
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    let started = false;
    const load = () => {
      if (started || source) return;
      started = true;
      port.get(record.asset_id).then(image => {
        if (active) { setSource(image.delivery_url ?? image.data_url ?? ''); setFailed(!image.delivery_url && !image.data_url); }
      }).catch(() => { if (active) setFailed(true); });
    };
    const observer = typeof IntersectionObserver === 'undefined' ? null : new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) { load(); observer?.disconnect(); }
    });
    if (source) return;
    if (observer && holder.current) observer.observe(holder.current); else load();
    return () => { active = false; observer?.disconnect(); };
  }, [port, record.asset_id, source]);
  return <span ref={holder} className="media-image-wizard__thumbnail">{source && !failed ? <img src={source} alt="" loading="lazy" onError={() => setFailed(true)} /> : <span>{failed ? 'Preview unavailable' : 'Loading preview…'}</span>}</span>;
}

type MediaImageWizardProps = {
  directPlacement?: boolean;
  initialView?: import("../shared/useSurfaceImageStudio").ImageStudioView;
  initialPrompt?: string; initialPurpose?: 'illustration' | 'map'; preparationId?: string; chooseLabel?: string; placeAfterBlock?: boolean; selectionOnly?: boolean; requireSaved?: boolean; onClose: () => void; onChoose?: (image: GeneratedMediaImage, result: ImageGenerationResult, placement: { mode: 'click' | 'drag'; signal: AbortSignal }) => void | Promise<void>; port?: ImageGenerationPort;
};

/** Surface-independent generator. The host owns placement and any eventual document write. */
export function MediaImageWizard(props: MediaImageWizardProps) {
  const world = useSelectedWorld();
  const worldId = world.kind === "managed" ? world.worldId : undefined;
  return <WorldImageWizard key={worldId} worldId={worldId} {...props} />;
}

function WorldImageWizard({ worldId, onClose, onChoose, initialPrompt = '', initialView = 'create', initialPurpose = 'illustration', preparationId, chooseLabel = 'Insert into page', placeAfterBlock = false, directPlacement = false, selectionOnly = false, requireSaved = false, port = livePort }: MediaImageWizardProps & { worldId?: string }) {
  const guest = guestBuildActive();
  const imageObservation=useTourImage(),tourImage=selectionOnly?null:imageObservation;
  const [collapsed, setCollapsed] = useState(false);
  const [placing, setPlacing] = useState(false);
  const placementAbort = useRef<AbortController | null>(null);
  const [purpose, setPurpose] = useState<'illustration' | 'map'>(initialPurpose);
  const [mapFraming, setMapFraming] = useState('');
  useEffect(() => () => placementAbort.current?.abort(), []);
  const [models, setModels] = useState<Model[]>([]);
  const [configured, setConfigured] = useState(false);
  const [capabilityState,setCapabilityState]=useState<'loading'|'loaded'|'failed'>('loading');
  const [storageConfigured, setStorageConfigured] = useState(false);
  const [libraryReady, setLibraryReady] = useState(false);
  const [library, setLibrary] = useState<MediaRecord[]>([]);
  // Keep upload order separate from the server's creation-time pagination cursor.
  const [uploads, setUploads] = useState<MediaRecord[]>([]);
  const visibleImages = [...new Map([...uploads, ...library].map(item => [item.asset_id, item])).values()];
  const panelId = useId();
  const focusPrompt = useRef(initialView === "create");
  useEffect(() => { focusPrompt.current = false; }, []);
  const [libraryOpen, setLibraryOpen] = useState(initialView === "library");
  const [libraryBusy, setLibraryBusy] = useState(false);
  const [saving, setSaving] = useState<string | null>(null);
  const saveBusy = useRef(false);
  const [diagnostic,inspect]=useOperationTrace(worldId);
  const [completion, setCompletion] = useState<GeneratedMediaImage | null>(null);
  const libraryOpenRef = useRef(initialView === "library");
  const initialLibraryPending = useRef(initialView === "library");
  const browseSequence = useRef(0);
  const currentWorld = useRef(worldId);
  currentWorld.current = worldId;
  const [prompt, setPrompt] = useState(initialPrompt);
  const [modelId, setModelId] = useState('');
  const [shape, setShape] = useState('1024x1024');
  const [format, setFormat] = useState('png');
  const [quality, setQuality] = useState('high');
  const [background, setBackground] = useState('auto');
  const [seed, setSeed] = useState('');
  const [pending, setPending] = useState(false);
  const inFlight = useRef(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<ImageGenerationResult | null>(null);
  const [catalog, setCatalog] = useState<CatalogPage | null>(null);
  const [catalogBusy, setCatalogBusy] = useState(false);
  const [catalogError, setCatalogError] = useState('');
  const catalogInFlight = useRef(false);
  useEffect(() => () => { browseSequence.current += 1; }, []);
  const model = models.find(item => item.id === modelId);
  const currentResult = useRef(result); currentResult.current = result;
  const mounted = useRef(true);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  useEffect(() => {
    let active = true;
    setCapabilityState('loading');
    port.capabilities(worldId).then(data => { if (active) { setCapabilityState('loaded'); setMapFraming(data.map_framing ?? ''); setModels(data.models); setModelId(current => data.models.some(item => item.id === current) ? current : data.default_model_id ?? data.models[0]?.id ?? ''); setConfigured(data.configured); setStorageConfigured(data.storage_configured); setLibraryReady(data.library_ready); } }).catch(error => { if (active) { setCapabilityState('failed'); setError(error.message); } });
    return () => { active = false; };
  }, [port, worldId]);
  const imageInspection=capabilityState==='failed'||error?{status:'failed' as const,reason:error||'Image Studio capabilities could not be read.'}
    :capabilityState==='loading'?{status:'pending' as const,reason:'Checking Image Studio capabilities…'}
    :!configured||!libraryReady||!model?{status:'unavailable' as const,reason:!configured?'Connect the server’s fal credential to generate images.':!libraryReady?'The private image library is not ready.':'Choose an available image model.'}
    :{status:'pending' as const,reason:pending?'Image generation is in progress.':placing?'Finish placing the artwork in the Plan.':saving?'Image Save is in progress.':'Generate an image, place the retained artwork in this Plan, then Save and inspect the exact saved Plan.'};
  const inspectionSignature=JSON.stringify(imageInspection);
  useEffect(()=>{tourImage?.inspect(imageInspection);return()=>tourImage?.inspect(null);},[tourImage?.inspect,inspectionSignature]);
  const readCatalog = async (more = false) => {
    if (!port.catalog || catalogInFlight.current) return;
    catalogInFlight.current = true; setCatalogBusy(true); setCatalogError('');
    try {
      const cursor = more ? catalog?.next_cursor ?? undefined : undefined;
      const page = worldId ? await port.catalog(cursor, worldId) : await port.catalog(cursor);
      setCatalog(old => more && old ? { ...page, models: [...new Map([...old.models, ...page.models].map(item => [item.endpoint_id, item])).values()] } : page);
    } catch (error) { setCatalogError(error instanceof Error ? error.message : 'The model catalog is unavailable.'); }
    finally { catalogInFlight.current = false; setCatalogBusy(false); }
  };
  const submit = async () => {
    if (inFlight.current || !model || !configured || !libraryReady || !prompt.trim()) return;
    if (seed && model.controls.includes('seed') && (!/^\d+$/.test(seed) || Number(seed) > 4294967295)) { setError('Seed must be a whole number from 0 to 4294967295.'); return; }
    inspect(undefined);
    inFlight.current = true; libraryOpenRef.current = false; setPending(true); setError('');
    const [width, height] = shape.split('x').map(Number);
    const options: Record<string, string | number> = { output_format: format };
    if (model.controls.includes('quality')) options.quality = quality;
    if (model.controls.includes('background')) options.background = background;
    if (model.controls.includes('seed') && seed !== '') options.seed = Number(seed);
    const tourScope=tourImage?.captureScope()??null;
    const generation = getNativeGraphAccessGeneration();
    const scopeIsCurrent = () => mounted.current && currentWorld.current === worldId && generation === getNativeGraphAccessGeneration();
    try {
      const input = { prompt, purpose, model: modelId, width, height, options, ...(preparationId ? { preparation_id: preparationId } : {}) };
      const generated: ImageGenerationResult = worldId && port === livePort
        ? await request(`generate?world_id=${encodeURIComponent(worldId)}`, input)
        : await port.generate(input);
      if (!scopeIsCurrent()) return;
      inspect(generated.trace);
      tourImage?.generated(generated.images.map(image=>image.asset_id),generated.model,tourScope);
      setCompletion(generated.images[0] ?? null);
      if (libraryOpenRef.current) {
        const sequence = browseSequence.current;
        void (worldId ? port.list(undefined, worldId) : port.list()).then(page => {
          if (scopeIsCurrent() && sequence === browseSequence.current) setLibrary(page.items);
        }).catch(() => { /* Completion still opens the acknowledged asset. */ });
      }
      // Keep the reader's library selection visible; completion is always reachable in chrome.
      if (!libraryOpenRef.current) setResult({...generated, trace:undefined});
    }
    catch (error) {
      if (scopeIsCurrent()) {
        inspect((error as {trace?: OperationTrace})?.trace);
        setError(error instanceof Error ? error.message : 'Image generation did not complete.');
      }
    }
    finally { inFlight.current = false; setPending(false); }
  };
  const openLibrary = async (more = false) => {
    if (libraryBusy || uploading) return;
    const sequence = ++browseSequence.current;
    setLibraryBusy(true); setLibraryOpen(true); libraryOpenRef.current = true;
    try {
      const last = more ? library[library.length - 1] : null;
      const cursor = last ? `?before_time=${encodeURIComponent(last.created_at)}&before_id=${encodeURIComponent(last.asset_id)}` : '';
      const page = worldId ? await port.list(cursor, worldId) : await port.list(cursor);
      if (sequence === browseSequence.current) setLibrary(old => more ? [...new Map([...old, ...page.items].map(item => [item.asset_id, item])).values()] : page.items);
    } catch (error) { if (sequence === browseSequence.current) setError(error instanceof Error ? error.message : 'The image library could not be opened.'); }
    finally { if (sequence === browseSequence.current) setLibraryBusy(false); }
  };
  useEffect(() => {
    if (!initialLibraryPending.current || capabilityState === "loading") return;
    initialLibraryPending.current = false;
    if (libraryReady) void openLibrary();
    else if (capabilityState === "loaded") setError("The image library is unavailable.");
  });
  const reopen = async (id: string) => {
    const sequence = ++browseSequence.current;
    const access = getNativeGraphAccessGeneration();
    setLibraryBusy(true); setError(''); libraryOpenRef.current = true;
    try {
      const record = await port.get(id);
      if (sequence !== browseSequence.current || access !== getNativeGraphAccessGeneration()) return;
      const prompt = record.provenance.authored_prompt ?? record.provenance.prompt ?? (record.provenance.origin === 'import' ? 'Uploaded image' : 'Saved image');
      const savedModel = record.provenance.model ?? (record.provenance.origin === 'import' ? 'import' : 'flux-2-pro');
      if (!inFlight.current && record.provenance.origin !== 'import') {
        setPrompt(prompt);
        if (models.some(model => model.id === savedModel)) setModelId(savedModel);
        const settings = record.provenance.settings;
        if (settings && typeof settings.width === 'number' && typeof settings.height === 'number') setShape(`${settings.width}x${settings.height}`);
        setPurpose(settings?.purpose === 'map' ? 'map' : 'illustration');
        const options = settings?.options as Record<string, unknown> | undefined;
        setFormat(typeof options?.output_format === 'string' ? options.output_format : 'png');
        setQuality(typeof options?.quality === 'string' ? options.quality : 'high');
        setBackground(typeof options?.background === 'string' ? options.background : 'opaque');
        setSeed(typeof options?.seed === 'number' ? String(options.seed) : '');
      }
      inspect(undefined);
      setResult({ prompt: record.provenance.prompt ?? prompt, model: savedModel, images: [{ asset_id: record.asset_id, media_type: record.mime_type, data_url: record.data_url ?? '', state: record.state, delivery_url: record.delivery_url }] });
      setLibraryOpen(false);
    } catch (error) { if (sequence === browseSequence.current) setError(error instanceof Error ? error.message : 'This image could not be opened.'); }
    finally { if (sequence === browseSequence.current) setLibraryBusy(false); }
  };
  const imageFile = useRef<HTMLInputElement>(null);
  const mapFile = useRef<HTMLInputElement>(null);
  const uploadController = useRef<AbortController | null>(null);
  const [uploading, setUploading] = useState(false);
  useEffect(() => () => uploadController.current?.abort(), []);
  const upload = async (file: File, asMap: boolean) => {
    if (!worldId || !port.upload || guest || !libraryReady || libraryBusy || uploadController.current) return;
    const controller = new AbortController();
    uploadController.current = controller;
    const sequence = ++browseSequence.current;
    const generation = getNativeGraphAccessGeneration();
    const active = () => !controller.signal.aborted && sequence === browseSequence.current && generation === getNativeGraphAccessGeneration();
    setUploading(true);
    setError('');
    try {
      const image = await port.upload(worldId, file, asMap, controller.signal);
      if (!active()) return;
      setUploads(items => [image, ...items.filter(item => item.asset_id !== image.asset_id)]);
      void port.list('', worldId).then(page => {
        if (active()) setLibrary(page.items);
      }).catch(() => { /* The acknowledged upload remains available for placement. */ });
    } catch (reason) {
      if (active()) setError(reason instanceof Error ? reason.message : 'Upload failed. Try again.');
    } finally {
      uploadController.current = null;
      if (mounted.current) setUploading(false);
    }
  };
  const saveImage = async (id: string) => {
    if (saveBusy.current) return;
    saveBusy.current = true; setSaving(id); setError('');
    try {
      const record = await port.save(id);
      setResult(old => old && ({ ...old, images: old.images.map(image => image.asset_id === id ? { ...image, state: record.state, delivery_url: record.delivery_url } : image) }));
    } catch (error) {
      setError(error instanceof Error ? error.message : 'Save could not be confirmed. The original image is retained.');
      try {
        const record = await port.get(id);
        setResult(old => old && ({ ...old, images: old.images.map(image => image.asset_id === id ? { ...image, state: record.state, delivery_url: record.delivery_url } : image) }));
      } catch { /* Leave existing preview intact; don't retry generation or upload. */ }
    } finally { saveBusy.current = false; setSaving(null); }
  };
  const selectable = (image: GeneratedMediaImage) => ['staged', 'ready'].includes(image.state) && (!requireSaved || image.state === 'ready');
  const choose = async (image: GeneratedMediaImage, mode: 'click' | 'drag') => {
    if (!onChoose || !result || !selectable(image) || selectionOnly && mode === 'drag' || placementAbort.current) return;
    const controller = new AbortController(); placementAbort.current = controller;
    setPlacing(true); setCollapsed(!selectionOnly && mode === 'click'); setError('');
    try { await onChoose(image, result, { mode, signal: controller.signal }); }
    catch (reason) { if (!controller.signal.aborted) { setError(reason instanceof Error ? reason.message : selectionOnly ? 'The image could not be selected.' : 'The image could not be placed.'); setCollapsed(false); } }
    finally { if (placementAbort.current === controller) placementAbort.current = null; setPlacing(false); }
  };
  const [target, setTarget] = useState<MediaRecord | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState("");
  const confirmation = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (target && confirmation.current && !confirmation.current.open) confirmation.current.showModal();
  }, [target]);
  const removeImage = async () => {
    if (!target || !port.remove || deleting || guest || !worldId) return;
    const id = target.asset_id;
    ++browseSequence.current;
    setDeleting(true);
    setDeleteError("");
    try {
      await port.remove(target);
      if (!mounted.current) return;
      setLibrary(items => items.filter(item => item.asset_id !== id));
      setUploads(items => items.filter(item => item.asset_id !== id));
      inspect(undefined);
      setCompletion(item => item?.asset_id === id ? null : item);
      setResult(previous => {
        if (!previous) return null;
        const images = previous.images.filter(item => item.asset_id !== id);
        return images.length ? {...previous, images} : null;
      });
      setTarget(null);
      setError("");
    } catch (reason) {
      setDeleteError(reason instanceof Error ? reason.message : "Image deletion failed.");
    } finally {
      setDeleting(false);
    }
  };
  const showCreate = () => { initialLibraryPending.current = false; ++browseSequence.current; libraryOpenRef.current = false; setLibraryBusy(false); setLibraryOpen(false); };
  const cancelPlacement = () => { placementAbort.current?.abort(); placementAbort.current = null; setPlacing(false); setCollapsed(false); };
  useTourNavigationGuard({worldId:null,reason:()=>!selectionOnly&&(pending||placing||saving!==null||!!prompt.trim()||!!result||!!completion)?'Finish or explicitly close Image Studio before leaving its work.':null});
  const placementLabel = chooseLabel === 'Insert into page' ? 'Place on page' : chooseLabel;
  const phase = placing ? (selectionOnly ? 'Selecting image…' : directPlacement ? 'Placing image…' : placeAfterBlock ? 'Click or drop on a block to place the image after it' : 'Click the page or drop the image to place it') : pending ? 'Generating…' : saving ? 'Saving…' : error ? 'Couldn’t finish — expand for details' : completion || result ? 'Image ready' : 'Ready';
  const [resumeRequested, setResumeRequested] = useState(false);
  const libraryButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (selectionOnly) return;
    const resume = (event: Event) => {
      if (event.defaultPrevented) return;
      event.preventDefault();
      setCollapsed(false);
      setResumeRequested(true);
    };
    window.addEventListener(resumeLibrary, resume);
    return () => window.removeEventListener(resumeLibrary, resume);
  }, [selectionOnly]);
  useEffect(() => {
    if (!resumeRequested || collapsed) return;
    setResumeRequested(false);
    libraryButton.current?.click();
    libraryButton.current?.focus();
  }, [resumeRequested, collapsed]);
  const studio = <section className={'media-image-wizard' + (collapsed ? ' is-collapsed' : '')} aria-label="Create an image" aria-busy={pending}>
    <header className="media-image-wizard__header" role="toolbar" aria-label="Image Studio controls">
      <h2>Image Studio</h2>
        <label className="media-image-wizard__purpose"><span className="sr-only">Creating</span><select aria-label="Image purpose" value={purpose} disabled={pending || placing || saving !== null} onChange={event => setPurpose(event.target.value as 'illustration' | 'map')}><option value="illustration">Illustration</option><option value="map" disabled={!mapFraming}>Map</option></select></label>

      <p className="media-image-wizard__phase" role="status" title={phase}>{phase}</p>
      <div className="media-image-wizard__actions">
        {placing && <button type="button" onClick={cancelPlacement}>Cancel placement</button>}
      {completion && (collapsed || libraryOpen || !result?.images.some(image => image.asset_id === completion.asset_id)) && <button type="button" disabled={uploading || placing || saving !== null} onClick={() => { setCollapsed(false); void reopen(completion.asset_id); }} aria-label="Open generated image in library">View generated image</button>}
      {!collapsed && !libraryOpen && <>
        <button type="button" disabled={pending || placing || saving !== null || !configured || !libraryReady || !model || !prompt.trim()} onClick={submit} aria-label={pending ? 'Generating your image…' : result ? 'Generate another image' : 'Generate image'} title={result ? 'Generate another image' : 'Generate image'}>{pending ? 'Generating…' : result ? 'Regenerate' : 'Generate'}</button>
        {result?.images.map((image, index) => <span className="media-image-wizard__image-actions" key={image.asset_id}>
          {!guest && ['staged', 'ready'].includes(image.state) && <ImageContextEdit key={image.asset_id} assetId={image.asset_id} previewOnly
            editable={!pending && !placing && saving === null} captureApply={() => {
              const parent = result, sequence = browseSequence.current, generation = getNativeGraphAccessGeneration();
              return async assetId => {
                const record = await port.get(assetId);
                if (!mounted.current || generation !== getNativeGraphAccessGeneration() || currentResult.current !== parent || sequence !== browseSequence.current || inFlight.current || saveBusy.current || placementAbort.current)
                  throw new Error('The Studio image changed. Your alternative remains in the library.');
                if (record.asset_id !== assetId || !['staged', 'ready'].includes(record.state) || !(record.data_url || record.delivery_url))
                  throw new Error('The alternative could not be opened. Your current image is unchanged.');
                const replacement = {asset_id:record.asset_id, state:record.state, media_type:record.mime_type, data_url:record.data_url ?? '', delivery_url:record.delivery_url};
                inspect(undefined);
                setResult({...parent, images:parent.images.map(item => item.asset_id === image.asset_id ? replacement : item), prompt:record.provenance.prompt ?? parent.prompt, model:record.provenance.model ?? parent.model});
                setCompletion(replacement);
              };
            }} />}
          {onChoose && ['staged', 'ready'].includes(image.state) && <button type="button" disabled={pending || placing || saving !== null || !selectable(image)} onClick={() => void choose(image, 'click')}>{placementLabel}</button>}
          <OriginalImageDownload dataUrl={image.data_url} mediaType={image.media_type} filename={`world-image-${index + 1}.${image.media_type.split('/')[1]}`} />
        </span>)}
      </>}
      </div>
      <div className="media-image-wizard__window-actions">
          <button type="button" onClick={() => setCollapsed(value => !value)} aria-label={collapsed ? 'Expand image studio' : 'Collapse image studio'} aria-expanded={!collapsed}>{collapsed ? '↗' : '−'}</button>
          <button type="button" onClick={() => { placementAbort.current?.abort(); onClose(); }} disabled={pending || saving !== null} aria-label="Close image studio">×</button>
        </div>
    </header>
    {!collapsed && <div className="media-image-wizard__tabs" role="tablist" aria-label="Images">
      {(["library", "generation"] as const).map(view => {
        const libraryTab = view === "library";
        const selected = libraryTab === libraryOpen;
        return <button ref={libraryTab ? libraryButton : undefined} key={view} id={panelId + view} type="button" role="tab" aria-selected={selected}
          aria-controls={panelId} tabIndex={selected ? 0 : -1} autoFocus={libraryTab && initialView === "library"}
          disabled={!selected && (placing || saving !== null || uploading || deleting || (libraryTab && !libraryReady))}
          onClick={() => { if (!selected) libraryTab ? void openLibrary() : showCreate(); }}
          onKeyDown={event => {
            if (!["Home", "End", "ArrowLeft", "ArrowRight"].includes(event.key)) return;
            event.preventDefault();
            const first = event.key === "Home" || (event.key !== "End" && !libraryTab);
            const target = event.currentTarget.parentElement?.querySelector<HTMLButtonElement>(first ? "button:first-child" : "button:last-child");
            if (target && !target.disabled) { target.focus(); target.click(); }
          }}>{libraryTab ? "Image library" : "Generation"}</button>;
      })}
    </div>}
    <div className="media-image-wizard__body" hidden={collapsed} role="tabpanel" id={panelId}
      aria-labelledby={panelId + (libraryOpen ? "library" : "generation")}>
    {libraryOpen && <section className="media-image-wizard__library" aria-label="Image library"><h3>Your images</h3>
      {worldId && !guest && port.upload && libraryReady && !initialLibraryPending.current && <>
        {[false, true].map(asMap => {
          const label = asMap ? "Upload map" : "Upload image";
          const input = asMap ? mapFile : imageFile;
          return <span key={label}>
            <button type="button" disabled={libraryBusy || uploading || pending} onClick={() => input.current?.click()}>{label}</button>{" "}
            <input ref={input} hidden type="file" aria-label={label} accept="image/png,image/jpeg,image/webp"
              onChange={event => {
                const file = event.target.files?.[0];
                event.target.value = "";
                if (file) void upload(file, asMap);
              }} />
          </span>;
        })}
        <p>PNG, JPEG or WebP up to 10 MB. Uploaded to your private World library.</p>
      </>}
      {uploading ? <p role="status">Uploading…</p> : libraryBusy && <p role="status">Loading images…</p>}
      {visibleImages.length === 0 && !libraryBusy && !uploading && <p>No images yet.</p>}
      {uploads.length > 0 && !uploading && <p role="status">Latest upload shown first. Select it to preview and place.</p>}
      <div className="media-image-wizard__grid">{visibleImages.map(record => <div className="media-library-item" key={record.asset_id}>
        <button className="media-image-wizard__card" type="button" disabled={libraryBusy || uploading} onClick={() => reopen(record.asset_id)}>
        <LibraryThumbnail record={record} port={port} /><span className="media-image-wizard__card-caption">{record.provenance.authored_prompt ?? record.provenance.prompt ?? 'Image'} · {record.state === 'ready' ? 'Saved' : record.provenance.origin === 'import' ? 'Private' : 'Not yet on CDN'}</span>
        </button>
        {worldId && !guest && port.remove && <button type="button" className="media-library-remove"
          disabled={libraryBusy || uploading || pending || deleting} aria-label="Delete image permanently"
          title="Delete image permanently" onClick={() => { setDeleteError(""); setTarget(record); }}>×</button>}
      </div>)}</div>
      {target && <dialog className="media-library-confirm" aria-label="Delete image permanently" ref={confirmation}
        onCancel={event => { event.preventDefault(); if (!deleting) setTarget(null); }}>
        <h3>Delete this image permanently?</h3>
        <LibraryThumbnail record={target} port={port} />
        <p>This removes the original and any public copy from storage. You can’t undo this.</p>
        {deleteError && <p role="alert">{deleteError}</p>}
        <button type="button" autoFocus disabled={deleting} onClick={() => setTarget(null)}>Cancel</button>{" "}
        <button type="button" disabled={deleting} onClick={() => void removeImage()}>{deleting ? "Deleting…" : "Delete permanently"}</button>
      </dialog>}
      {library.length > 0 && <button type="button" disabled={libraryBusy || uploading} onClick={() => openLibrary(true)}>More images</button>}
      </section>}
    {!libraryReady && models.length > 0 && <p role="status">The media library needs database setup before generation.</p>}
    {diagnostic && diagnostic.world_id === (worldId ?? null) && <OperationDiagnostics trace={diagnostic}/>}
    {error && <p role="alert">{error}</p>}
    {models.length > 0 && !configured && <p role="status">Connect the server’s fal credential to generate images.</p>}
    {!libraryOpen && <fieldset disabled={pending || placing || saving !== null} className="media-image-wizard__creation">
      <label>What would you like to see?<textarea autoFocus={focusPrompt.current} value={prompt} maxLength={16000} rows={3} onChange={e => setPrompt(e.target.value)} placeholder="A weathered fort town at the edge of a vast swamp, warm lanterns reflected in the water…" /></label>
      <details className="media-image-wizard__details"><summary>Details</summary>
      <div className="media-image-wizard__settings">
      <label>Model<select value={modelId} onChange={e => { setModelId(e.target.value); setFormat('png'); }}>{models.map(item => <option value={item.id} key={item.id}>{item.label}</option>)}</select></label>
      {model?.description && <p className="media-image-wizard__model-note">{model.description}</p>}
      <label>Shape<select value={shape} onChange={e => setShape(e.target.value)}><option value="1024x1024">Square · 1:1</option><option value="1536x1024">Landscape · 3:2</option><option value="1024x1536">Portrait · 2:3</option></select></label>
      <label>Format<select value={format} onChange={e => setFormat(e.target.value)}>{model?.formats.map(value => <option key={value}>{value}</option>)}</select></label>
      {model?.controls.includes('quality') && <label>Quality<select value={quality} onChange={e => setQuality(e.target.value)}>{['low', 'medium', 'high'].map(value => <option key={value}>{value}</option>)}</select></label>}
      {model?.controls.includes('background') && <label>Background<select value={background} onChange={e => setBackground(e.target.value)}>{['opaque', 'transparent', 'auto'].map(value => <option key={value}>{value}</option>)}</select></label>}
      {model?.controls.includes('seed') && <label>Seed (optional)<input inputMode="numeric" value={seed} onChange={e => setSeed(e.target.value)} placeholder="Random" /></label>}
      {!guest && port.catalog && <details className="media-image-wizard__catalog"><summary>Explore the fal model catalog</summary>
        <p>Models listed by fal. Only choices supported by this studio can be selected. Listing order is not a quality ranking.</p>
        <button type="button" disabled={catalogBusy || pending} onClick={() => readCatalog()}>{catalogBusy ? 'Reading catalog…' : catalog ? 'Refresh catalog' : 'Load catalog'}</button>
        {catalogError && <p role="alert">{catalogError}</p>}
        {catalog && <><p>Last read: {new Date(catalog.fetched_at).toLocaleString()}. Pages may change while browsing.</p>
          <ul>{catalog.models.map(item => <li key={item.endpoint_id}><strong>{typeof item.metadata.display_name === 'string' ? item.metadata.display_name : item.endpoint_id}</strong>
            <small>{item.endpoint_id}</small>
            {typeof item.metadata.description === 'string' && <p>{item.metadata.description}</p>}
            {item.selectable && models.some(model => model.id === item.executable_model) ? <button type="button" disabled={pending} onClick={() => { setModelId(item.executable_model!); setFormat('png'); }}>Use this model</button> : <span>Not supported by this studio</span>}
          </li>)}</ul>
          {catalog.has_more && <button type="button" disabled={catalogBusy || pending} onClick={() => readCatalog(true)}>More models</button>}
        </>}
      </details>}
    </div>
      <p>{guest ? 'Generated images are retained privately in this guest World.' : 'Generation is billed to DungeonBuddy’s configured fal account. New images are retained privately in your library. Save uploads the artwork to a public CDN; prompts and settings stay private.'}</p>
      {purpose === 'map' && <details><summary>Map framing added to your prompt</summary><p>{mapFraming}</p></details>}
      {!guest && port === livePort && result?.images.map(image =>
        <VisualDiagnostics key={image.asset_id} assetId={image.asset_id}/>)}
      {result && <><details><summary>Prompt used</summary><p>{result.prompt}</p></details>
        {!guest && result.images.map(image => <div key={image.asset_id}>{image.state === 'ready' ? <span role="status">Saved to CDN</span> : <button type="button" disabled={saving !== null || !storageConfigured} onClick={() => saveImage(image.asset_id)}>{saving === image.asset_id ? 'Saving…' : image.state === 'staged' ? 'Save image' : 'Check Save status'}</button>}
          {!storageConfigured && image.state !== 'ready' && <p>CDN storage needs configuration; your image is retained.</p>}
        </div>)}
        {selectionOnly && requireSaved && result.images.some(image => image.state !== 'ready') && <p>Save the image before choosing it as a portrait.</p>}
      </>}
      </details></fieldset>}
    {result && <figure className="media-image-wizard__result" hidden={libraryOpen}>{result.images.map((image, index) => <img key={index} src={image.delivery_url ?? image.data_url} alt={result.prompt} draggable={!selectionOnly && !directPlacement && selectable(image) && !!onChoose} onDragStart={event => { if (selectionOnly || directPlacement || !selectable(image) || !onChoose) { event.preventDefault(); return; } event.dataTransfer.clearData(); event.dataTransfer.setData('application/x-dmb-media', image.asset_id); event.dataTransfer.effectAllowed='copy'; void choose(image, 'drag'); }} />)}</figure>}
    </div>
  </section>;
  return selectionOnly ? studio : createPortal(<div className="media-image-wizard-overlay">{studio}</div>, document.body);
}
