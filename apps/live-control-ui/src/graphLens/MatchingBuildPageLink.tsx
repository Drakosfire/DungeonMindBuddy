import { useEffect, useState } from "react";
import { buildPageTitleKey, loadMatchingBuildPages } from "./matchingBuildPages";
import { navigatePrimaryAppHref, shouldInterceptPrimaryNavigationClick } from "../chrome/appNavigation";

export function MatchingBuildPageLink({ worldId, label, onOpen }: { worldId: string; label: string; onOpen?: () => void }) {
  const name = buildPageTitleKey(label);
  const key = JSON.stringify([worldId, name]);
  const [match, setMatch] = useState<{ key: string; id: string; title: string }>();
  useEffect(() => {
    setMatch(undefined);
    if (!name) return;
    const abort = new AbortController();
    void loadMatchingBuildPages(worldId, abort.signal, name).then(pages => {
      if (abort.signal.aborted) return;
      const page = pages.get(name);
      setMatch(page ? { key, ...page } : undefined);
    }).catch(() => undefined);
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
