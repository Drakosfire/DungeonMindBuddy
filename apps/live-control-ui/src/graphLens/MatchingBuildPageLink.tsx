import { useEffect, useState } from "react";
import { listWorkspaceDocuments } from "../api/liveApi";
import { navigatePrimaryAppHref, shouldInterceptPrimaryNavigationClick } from "../chrome/appNavigation";

export function MatchingBuildPageLink({ worldId, label }: { worldId: string; label: string }) {
  const name = label.trim().toLocaleLowerCase();
  const key = JSON.stringify([worldId, name]);
  const [match, setMatch] = useState<{ key: string; id: string; title: string }>();
  useEffect(() => {
    if (!name) return;
    let active = true;
    void listWorkspaceDocuments({ world_id: worldId, kind: "worldbuilding_source", status: "active" }).then(result => {
      if (!active || result.schema_version !== "dmb_workspace_document_registry_v1") return;
      const pages = result.records.filter(record => record.world_id === worldId &&
        record.kind === "worldbuilding_source" && record.status === "active" &&
        record.title.trim().toLocaleLowerCase() === name);
      if (pages.length === 1) setMatch({ key, id: pages[0].document_id, title: pages[0].title });
    }).catch(() => undefined);
    return () => { active = false; };
  }, [key, name, worldId]);

  if (match?.key !== key) return null;
  const href = "/build?" + new URLSearchParams({ world: worldId, documentId: match.id });
  return <a className="native-graph-object-preview__page" href={href} onClick={event => {
    if (!shouldInterceptPrimaryNavigationClick(event, event.currentTarget)) return;
    event.preventDefault();
    navigatePrimaryAppHref(href, { allowBuildTargetChange: true });
  }}>Open matching page · {match.title}</a>;
}
