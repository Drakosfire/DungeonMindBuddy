import { useEffect, useState } from "react";
import { listWorkspacePageInventory } from "../api/liveApi";
import { navigatePrimaryAppHref, shouldInterceptPrimaryNavigationClick } from "../chrome/appNavigation";

export function MatchingBuildPageLink({ worldId, label, onOpen }: { worldId: string; label: string; onOpen?: () => void }) {
  const name = label.trim().toLocaleLowerCase();
  const key = JSON.stringify([worldId, name]);
  const [match, setMatch] = useState<{ key: string; id: string; title: string }>();
  useEffect(() => {
    if (!name) return;
    const abort = new AbortController();
    async function findPage() {
      let pageMatch: { key: string; id: string; title: string } | undefined;
      let before: { updatedAt: string; documentId: string } | undefined;
      do {
        const result = await listWorkspacePageInventory({ worldId, status: "active" }, before, abort.signal);
        if (abort.signal.aborted || result.schema_version !== "dmb_workspace_document_registry_v1") return;
        for (const record of result.records) {
          if (record.world_id !== worldId || record.kind !== "worldbuilding_source" ||
            record.status !== "active" || record.title.trim().toLocaleLowerCase() !== name) continue;
          if (pageMatch) return;
          pageMatch = { key, id: record.document_id, title: record.title };
        }
        before = result.next_before_updated_at && result.next_before_document_id
          ? { updatedAt: result.next_before_updated_at, documentId: result.next_before_document_id }
          : undefined;
      } while (before);
      setMatch(pageMatch);
    }
    void findPage().catch(() => undefined);
    return () => abort.abort();
  }, [key, name, worldId]);

  if (match?.key !== key) return null;
  const href = "/build?" + new URLSearchParams({ world: worldId, documentId: match.id });
  return <a className="native-graph-object-preview__page" href={href} onClick={event => {
    if (!shouldInterceptPrimaryNavigationClick(event, event.currentTarget)) return;
    event.preventDefault();
    const current = new URLSearchParams(window.location.search);
    if (window.location.pathname !== "/build" || current.get("world") !== worldId ||
      current.get("documentId") !== match.id) navigatePrimaryAppHref(href, { allowBuildTargetChange: true });
    onOpen?.();
  }}>Open matching page · {match.title}</a>;
}
