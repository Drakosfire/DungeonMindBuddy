import {useEffect, useRef, useState} from 'react';
import type {BuildComposeBridge, BuildGeneratedImagePlacement} from './buildComposeBridge';
import {authenticatedApiFetch} from '../api/liveApi';
import {useSavedMediaImage} from '../media/useSavedMediaImage';

export function BuildGeneratedImageReview({bridge, placement, turnId, isCurrent}: {
  bridge: BuildComposeBridge;
  placement: BuildGeneratedImagePlacement;
  turnId: string;
  isCurrent: () => boolean;
}) {
  const {url, onError} = useSavedMediaImage(placement.asset_id);
  const current = useRef({bridge, placement});
  current.current = {bridge, placement};
  const active = useRef(true);
  const inFlight = useRef(false);
  const [phase, setPhase] = useState<'review' | 'applying' | 'applied'>('review');
  const [error, setError] = useState('');
  useEffect(() => {
    active.current = true;
    return () => { active.current = false; };
  }, []);

  async function apply() {
    if (inFlight.current || phase !== 'review' || !isCurrent() || !bridge.prepareGeneratedImage || !bridge.applyGeneratedImage) return;
    inFlight.current = true;
    setError('');
    setPhase('applying');
    try {
      const prepared = await bridge.prepareGeneratedImage(placement);
      const canApply = () => active.current && isCurrent()
        && current.current.bridge === bridge && current.current.placement === placement;
      if (!canApply()) {
        if (active.current) setPhase('review');
        return;
      }
      const world = encodeURIComponent(placement.basis.world_id);
      const {response} = await authenticatedApiFetch(
        `/api/live/agent/worlds/${world}/build-generated-images/${encodeURIComponent(turnId)}/validate-application`,
        {method: 'POST', body: JSON.stringify({
          after_editor_json: prepared.afterEditorJson, after_draft: prepared.afterDraft,
        })},
      );
      if (!response.ok) throw new Error('Buddy could not verify this image placement on the current page.');
      if (!canApply()) {
        if (active.current) setPhase('review');
        return;
      }
      bridge.applyGeneratedImage(prepared);
      setPhase('applied');
    } catch (reason) {
      if (active.current) {
        setError(reason instanceof Error ? reason.message : 'Image placement could not be applied.');
        setPhase('review');
      }
    } finally {
      inFlight.current = false;
    }
  }

  return <section aria-label="Generated image placement">
    {url ? <img src={url} alt={placement.alt} onError={onError} style={{maxWidth: '100%'}}/> : <p>{placement.alt}</p>}
    <p>Place {placement.boundary.operation === 'insert_before' ? 'before' : 'after'} this paragraph</p>
    <blockquote>{placement.anchor_text}</blockquote>
    {phase === 'applied' ? <p role="status">Image inserted into your draft. Save the page when ready.</p> :
      <button type="button" disabled={phase === 'applying' || !bridge.prepareGeneratedImage || !bridge.applyGeneratedImage}
        onClick={() => void apply()}>Apply image placement</button>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
