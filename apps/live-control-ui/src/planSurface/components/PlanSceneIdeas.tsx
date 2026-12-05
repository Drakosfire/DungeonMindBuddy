import { useState } from 'react';
import { readSceneIdeas } from '../sceneIdeas';

export function PlanSceneIdeas({markdown, scenes, disabled, onSave, onPlace}: {
  markdown: string;
  scenes: readonly {id: string; title: string}[];
  disabled: boolean;
  onSave: (ideas: string[]) => void;
  onPlace: (title: string, beforeSceneId: string) => void;
}) {
  const [title, setTitle] = useState('');
  const [error, setError] = useState('');
  let ideas: string[];
  try { ideas = readSceneIdeas(markdown); }
  catch { return <p role="alert">Saved scene ideas could not be read. Their data is preserved.</p>; }

  function handle(action: () => void) {
    try { action(); setError(''); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not update scene ideas.'); }
  }

  return <details className="plan-scene-ideas">
    <summary>Scene ideas{ideas.length > 0 ? ` (${ideas.length})` : ''}</summary>
    <p>Ideas stay in Plan until you place them in the adventure.</p>
    <form onSubmit={event => {
      event.preventDefault();
      handle(() => {
        const label = title.trim().replace(/\s+/g, ' ');
        if (!label) return;
        if (ideas.includes(label)) throw new Error('A scene idea already has that title.');
        onSave([...ideas, label]);
        setTitle('');
      });
    }}>
      <label>Idea title <input value={title} maxLength={120} disabled={disabled} onChange={event => setTitle(event.currentTarget.value)} /></label>
      <button type="submit" disabled={disabled || !title.trim()}>Save idea</button>
    </form>
    {ideas.length > 0 && <ul>{ideas.map(idea => <li key={idea}>
      <strong>{idea}</strong>
      <form aria-label={`Place ${idea}`} onSubmit={event => {
        event.preventDefault();
        const sceneId = String(new FormData(event.currentTarget).get('before') ?? '');
        if (sceneId) handle(() => onPlace(idea, sceneId));
      }}>
        <label>Place before <select name="before" defaultValue="" required disabled={disabled || !scenes.length}>
          <option value="" disabled>Choose a scene</option>
          {scenes.map(scene => <option key={scene.id} value={scene.id}>{scene.title}</option>)}
        </select></label>
        <button type="submit" disabled={disabled || !scenes.length}>Place scene</button>
        <button type="button" disabled={disabled} onClick={() => handle(() => onSave(ideas.filter(item => item !== idea)))}>Remove idea</button>
      </form>
    </li>)}</ul>}
    {ideas.length > 0 && !scenes.length && <p>Add a playable scene to choose where an idea goes.</p>}
    {error && <p role="alert">{error}</p>}
  </details>;
}
