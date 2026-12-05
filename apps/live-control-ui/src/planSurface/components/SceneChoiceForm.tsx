import { useLayoutEffect, useRef, useState } from 'react';

type Outcome = { label: string; sceneId: string };

export function SceneChoiceForm({ scenes, disabled, onSave }: {
  scenes: readonly { id: string; title: string }[];
  disabled: boolean;
  onSave: (title: string, outcomes: readonly Outcome[]) => void;
}) {
  const [open, setOpen] = useState(false);
  const [error, setError] = useState('');
  const trigger = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);
  useLayoutEffect(() => {
    if (!open && wasOpen.current) trigger.current?.focus();
    wasOpen.current = open;
  }, [open]);
  if (!open) return <button ref={trigger} type="button" className="surface-context-action" disabled={disabled}
    onClick={() => setOpen(true)}>Add a choice</button>;

  return <form aria-label="Add a scene choice" onSubmit={event => {
    event.preventDefault();
    if (disabled) return;
    const fields = new FormData(event.currentTarget);
    const value = (name: string) => String(fields.get(name) ?? '');
    try {
      onSave(value('choice'), [1, 2].map(number => ({
        label: value(`outcome-${number}`), sceneId: value(`destination-${number}`),
      })));
      setError('');
      setOpen(false);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not save the choice.');
    }
  }}>
    <fieldset disabled={disabled}>
      <legend>Connect two outcomes</legend>
      <label>Choice title <input name="choice" maxLength={120} required autoFocus /></label>
      {[1, 2].map(number => <div key={number}>
        <label>Outcome {number} <input name={`outcome-${number}`} maxLength={120} required /></label>
        <label>Destination {number} <select name={`destination-${number}`} required defaultValue="">
          <option value="" disabled>Choose a scene</option>
          {scenes.map(scene => <option key={scene.id} value={scene.id}>{scene.title}</option>)}
        </select></label>
      </div>)}
      <button type="submit">Add connected choice</button>
    </fieldset>
    <button type="button" onClick={() => { setError(''); setOpen(false); }}>Cancel</button>
    {error && <p role="alert">{error}</p>}
  </form>;
}
