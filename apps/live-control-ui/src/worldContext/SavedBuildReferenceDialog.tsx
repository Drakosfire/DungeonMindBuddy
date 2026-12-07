import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { getCommittedPageSnapshot } from "../api/liveApi";
import { BuildSourceReader } from "../buildSurface/BuildSourceReader";
import "../buildSurface/buildSurface.css";
import { buildPageTitleKey, loadMatchingBuildPages, type MatchingBuildPage } from "../graphLens/matchingBuildPages";
import "../statblocks/SavedStatblockDialog.css";
import { SurfaceContextAction } from "../surfaceInteraction/contextHost";

export function SavedBuildReferenceDialog({ page, worldId, onClose }: {
  page: MatchingBuildPage;
  worldId: string;
  onClose: () => void;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [body, setBody] = useState<{ title: string; markdown: string }>();
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const dialog = dialogRef.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);

  useEffect(() => {
    const abort = new AbortController();
    const titleKey = buildPageTitleKey(page.title);
    void Promise.all([
      getCommittedPageSnapshot(page.id),
      loadMatchingBuildPages(worldId, abort.signal),
    ]).then(([snapshot, matches]) => {
      if (abort.signal.aborted) return;
      const { record, committed_markdown: markdown } = snapshot;
      if (record.document_id !== page.id || record.world_id !== worldId ||
        record.kind !== "worldbuilding_source" || record.status !== "active" || markdown == null ||
        buildPageTitleKey(record.title) !== titleKey || matches.get(titleKey)?.id !== page.id) {
        setFailed(true);
        return;
      }
      setBody({ title: record.title, markdown });
    }).catch(() => {
      if (!abort.signal.aborted) setFailed(true);
    });
    return () => abort.abort();
  }, [attempt, page.id, page.title, worldId]);

  return createPortal(
    <dialog ref={dialogRef} className="saved-statblock-dialog saved-statblock-frame saved-build-reference-dialog"
      aria-label={body?.title ?? page.title} onClose={event => {
        if (!event.currentTarget.open) onClose();
      }} onKeyDown={event => {
        if (event.key === "Escape") event.stopPropagation();
      }}>
      <header>
        <strong>{body?.title ?? page.title}</strong>
        <SurfaceContextAction autoFocus aria-label="Close Build page" onClick={() => dialogRef.current?.close()}>×</SurfaceContextAction>
      </header>
      <div className="saved-statblock-dialog__body">
        {body ? <BuildSourceReader {...body} dirty={false} showSavedMedia localOutline /> : failed ? <>
          <p role="alert">This saved Build page could not be opened.</p>
          <button type="button" onClick={() => { setFailed(false); setAttempt(value => value + 1); }}>
            Retry opening page
          </button>
        </> : <p role="status">Opening saved Build page…</p>}
      </div>
    </dialog>,
    document.body,
  );
}
