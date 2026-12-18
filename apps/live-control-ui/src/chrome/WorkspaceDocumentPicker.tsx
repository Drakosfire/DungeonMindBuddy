import { useEffect, useRef, useState } from "react";
import { listWorkspacePageInventory } from "../api/liveApi";
import type { WorkspaceDocumentRecord } from "../api/types";
import { navigatePrimaryAppHref } from "./appNavigation";
import { BuildDocumentSelector } from "../buildSurface/BuildDocumentSelector";
import { SurfaceWorldPicker } from "../shared/SurfaceWorldPicker";

export default function WorkspaceDocumentPicker({ worldId, opener, onClose }: {
  worldId: string | null;
  opener: HTMLButtonElement;
  onClose: () => void;
}) {
  const [world, setWorld] = useState(worldId);
  const dialog = useRef<HTMLDialogElement>(null);
  const [pages, setPages] = useState<WorkspaceDocumentRecord[]>([]);
  const [cursor, setCursor] = useState<{ updatedAt: string; documentId: string }>();
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  useEffect(() => {
    if (!world) {
      if (dialog.current?.showModal && !dialog.current.open) dialog.current.showModal();
      else dialog.current?.setAttribute("open", "");
      return;
    }
    if (status !== "loading") return;
    const request = new AbortController();
    listWorkspacePageInventory({ worldId: world }, cursor, request.signal).then(list => {
      if (request.signal.aborted) return;
      setPages(previous => Array.from(new Map([...previous, ...list.records].map(page => [page.document_id, page])).values()));
      setCursor(list.next_before_updated_at && list.next_before_document_id
        ? { updatedAt: list.next_before_updated_at, documentId: list.next_before_document_id } : undefined);
      setStatus("ready");
    }).catch(() => { if (!request.signal.aborted) setStatus("error"); });
    return () => request.abort();
  }, [world, status, cursor]);

  if (!world) return <dialog ref={dialog} className="build-document-picker" aria-label="Choose a World"
    onCancel={onClose}>
    <button type="button" onClick={onClose}>Close</button>
    <SurfaceWorldPicker onSelect={record => setWorld(record.world_id)} />
  </dialog>;

  return <BuildDocumentSelector worldId={world} documents={pages} listStatus={status}
    activeDocumentId={null} activeRecord={null} preferredCampaignId={world} switching={false}
    externalOpener={opener} onClose={onClose}
    loadMorePages={cursor ? () => setStatus("loading") : undefined}
    onSelect={documentId => navigatePrimaryAppHref("/build?" + new URLSearchParams({ world, documentId }), { allowBuildTargetChange: true })} />;
}
