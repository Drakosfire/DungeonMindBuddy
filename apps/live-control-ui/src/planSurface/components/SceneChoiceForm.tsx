import { useLayoutEffect, useRef, useState } from 'react';
import type { SceneChoiceOutcome } from '../planPlayableAuthoring';
import { SurfaceContextPopover } from '../../surfaceInteraction/contextHost';

export function SceneChoiceForm({ scenes, disabled, onSave, onClose, openRequested = false }: {
  scenes: readonly { id: string; title: string }[];
  disabled: boolean;
  openRequested?: boolean;
  onClose?: () => void;
  onSave: (title: string, outcomes: readonly SceneChoiceOutcome[]) => void;
}) {
  const [open, setOpen] = useState(false);
  const [error, setError] = useState('');
  const [newDestinations, setNewDestinations] = useState<Record<number, boolean>>({});
  const trigger = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);
  useLayoutEffect(() => {
    if (openRequested && !disabled) setOpen(true);
  }, [openRequested, disabled]);
  useLayoutEffect(() => {
    if (!open && wasOpen.current) trigger.current?.focus();
    wasOpen.current = open;
  }, [open]);
  function close() {
    setError('');
    setNewDestinations({});
    setOpen(false);
    onClose?.();
  }
  return <SurfaceContextPopover open={open} onOpenChange={next => { if (!next) close(); }}
    title="Add a scene choice" trigger={<button ref={trigger} type="button" className="surface-context-action"
      aria-expanded={open} disabled={disabled} onClick={() => { if (open) close(); else setOpen(true); }}>Add a choice</button>}>
  <form aria-label="Add a scene choice" onSubmit={event => {
    event.preventDefault();
    if (disabled) return;
    const fields = new FormData(event.currentTarget);
    const value = (name: string) => String(fields.get(name) ?? '');
    try {
      onSave(value('choice'), [1, 2].map(number => {
        const label = value(`outcome-${number}`);
        const destination = value(`destination-${number}`);
        return destination === 'new' ? {label, sceneTitle: value(`new-scene-${number}`), rejoinSceneId: value(`rejoin-${number}`) || undefined}
          : {label, sceneId: destination};
      }));
      close();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not save the choice.');
    }
  }}>
    <fieldset disabled={disabled}>
      <legend>Connect two outcomes</legend>
      <label>Choice title <input name="choice" maxLength={120} required autoFocus /></label>
      {[1, 2].map(number => <div key={number}>
        <label>Outcome {number} <input name={`outcome-${number}`} maxLength={120} required /></label>
        <label>Destination {number} <select name={`destination-${number}`} required defaultValue="" onChange={event => {
          const isNew = event.currentTarget.value === 'new';
          setNewDestinations(previous => ({ ...previous, [number]: isNew }));
        }}>
          <option value="" disabled>Choose a scene</option>
          {scenes.map(scene => <option key={scene.id} value={scene.id}>{scene.title}</option>)}
          <option value="new">Create a new scene</option>
        </select></label>
        {newDestinations[number] && <div>
          <label>New scene title for outcome {number} <input name={`new-scene-${number}`} required maxLength={120} /></label>
          <label>Rejoin after outcome {number} <select name={`rejoin-${number}`} defaultValue="">
            <option value="">Leave unconnected for now</option>
            {scenes.map(scene => <option key={scene.id} value={scene.id}>{scene.title}</option>)}
          </select></label>
        </div>}
      </div>)}
      <button type="submit">Add connected choice</button>
    </fieldset>
    <button type="button" onClick={close}>Cancel</button>
    {error && <p role="alert">{error}</p>}
  </form></SurfaceContextPopover>;
}
