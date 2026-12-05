import { useEffect, useState } from "react";
import { listWorldThreatDrafts, type WorldThreatDraftSummary } from "../../api/liveApi";
import type { SavedStatblockTarget } from "../../statblocks/savedStatblockLocation";

export function SavedSceneStatblockPicker({ worldId, onInsert, onCancel }: {
  worldId: string;
  onInsert: (label: string, target: SavedStatblockTarget) => void;
  onCancel: () => void;
}) {
  const [drafts, setDrafts] = useState<WorldThreatDraftSummary[] | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const request = new AbortController();
    listWorldThreatDrafts(worldId, request.signal).then(entries => {
      if (!request.signal.aborted) setDrafts(entries.filter(entry => entry.world_id === worldId && entry.saved_revision_id));
    }, () => {
      if (!request.signal.aborted) setError("Could not load saved statblocks.");
    });
    return () => request.abort();
  }, [worldId, attempt]);
  return <form className="plan-prepared-roll-form" aria-label="Insert saved statblock" onSubmit={event => {
    event.preventDefault();
    const draftId = new FormData(event.currentTarget).get("draftId");
    const draft = drafts?.find(entry => entry.draft_id === draftId);
    if (!draft?.saved_revision_id) return;
    try {
      onInsert(draft.name, { worldId, draftId: draft.draft_id, revisionId: draft.saved_revision_id });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not insert the statblock.");
    }
  }}>
    <h2>Insert saved statblock</h2>
    {drafts?.length ? <>
      <label>Saved statblock <select name="draftId" required autoFocus defaultValue="">
        <option value="" disabled>Choose a saved statblock</option>
        {drafts.map(draft => <option key={draft.draft_id} value={draft.draft_id}>{draft.name}</option>)}
      </select></label>
      <button type="submit">Insert statblock</button>
    </> : drafts ? <p>No saved statblocks in this World. Save one in the Statblocks tool to use it here.</p>
      : !error ? <p role="status">Loading saved statblocks…</p> : null}
    {error && <p role="alert">{error} {!drafts && <button type="button" onClick={() => {
      setError("");
      setAttempt(value => value + 1);
    }}>Retry</button>}</p>}
    <button type="button" onClick={onCancel}>Cancel</button>
  </form>;
}
