import {useTourImage} from '../guidedTour/ImageObservations';
import { useEffect, useRef, useState } from 'react';
import { authenticatedApiFetch, getNativeGraphAccessGeneration } from '../api/liveApi';
import { DeferredMediaImageWizard } from './DeferredMediaImageWizard';
import type { DocumentMediaBridge } from './documentMediaBridge';
import type { ImageStudioView } from '../shared/useSurfaceImageStudio';
import './DocumentImageStudio.css';

/** The existing Studio generates/retains assets; the host alone writes its document. */
export function DocumentImageStudio({ bridge, onClose, targetLabel, initialPrompt = "", initialView = "create", position }: {
  bridge: DocumentMediaBridge; onClose: () => void; targetLabel: string; initialPrompt?: string; initialView?: ImageStudioView; position?: number;
}) {
  const tourImage=useTourImage();
  const active = useRef(true);
  const [anchor] = useState(() => {
    if (position === undefined) return null;
    try { return bridge.captureAt?.(position) ?? new Error('The insertion point is unavailable.'); }
    catch (error) { return error instanceof Error ? error : new Error('The insertion point is unavailable.'); }
  });
  useEffect(() => { active.current = true; return () => { active.current = false; }; }, [bridge]);
  return <aside className="document-image-studio" aria-label={`Image Studio · ${targetLabel}`}>
    <DeferredMediaImageWizard placeAfterBlock directPlacement={position !== undefined} initialView={initialView} initialPrompt={initialPrompt} onClose={onClose} chooseLabel={`Place in ${targetLabel}`} onChoose={async (image, _result, placement) => {
      const generation = getNativeGraphAccessGeneration();
      if (anchor instanceof Error) throw anchor;
      const target = anchor ?? await bridge.pickInsertion({ ...placement, assetId: image.asset_id });
      placement.signal.throwIfAborted();
      const { response, requestEpoch } = await authenticatedApiFetch(`/api/live/media/images/${encodeURIComponent(image.asset_id)}/metadata`, { signal: placement.signal, cache: 'no-store' });
      if (!response.ok) throw new Error('The saved image could not be verified. Try placing it again.');
      const asset = await response.json();
      placement.signal.throwIfAborted();
      if (!active.current || !asset || typeof asset !== 'object' || asset.asset_id !== image.asset_id || !['staged', 'ready'].includes(asset.state) || generation !== getNativeGraphAccessGeneration() || requestEpoch !== generation) throw new Error('The retained image or access changed. Open it again before placing it.');
      bridge.insert(target, asset.asset_id, 'Saved artwork');
      tourImage?.placed(asset.asset_id);
      onClose();
    }} />
  </aside>;
}
