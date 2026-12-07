import { useEffect, useState, type ReactNode } from "react";
import type { JSONContent } from "@tiptap/core";
import { SurfaceContextAction } from "../surfaceInteraction/contextHost";
import { ReadOnlyBodyContent } from "../markdownReader/ReadOnlyBodyContent";
import { buildPageTitleKey, loadMatchingBuildPages, type MatchingBuildPage } from "../graphLens/matchingBuildPages";
import { SavedBuildReferenceDialog } from "./SavedBuildReferenceDialog";
import { worldContextMaterial } from "./worldContextMedia";
import { WORLD_CONTEXT_ROLES, type WorldContextReference } from "./worldContextReferences";
import "./worldContextPanel.css";

export function WorldContextPanel({ title, references, onOpen, onRemove, controls, children, content, worldId,
  matchingPageScope }: {
  title: "Scene context" | "Plan context" | "Document context";
  references: readonly WorldContextReference[];
  onOpen: (nodeId: string, trigger: HTMLElement) => void;
  onRemove?: (reference: WorldContextReference) => void;
  controls?: ReactNode;
  content?: readonly JSONContent[];
  worldId?: string | null;
  matchingPageScope?: string;
  children?: ReactNode;
}) {
  const [mapsOpen, setMapsOpen] = useState(false);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [pageInventory, setPageInventory] = useState<{
    scope: string;
    matches: ReadonlyMap<string, MatchingBuildPage | null>;
  }>();
  const [pagePreview, setPagePreview] = useState<{
    scope: string;
    page: MatchingBuildPage;
    trigger: HTMLButtonElement;
  }>();
  const inventoryScope = worldId && matchingPageScope && references.length > 0
    ? JSON.stringify([worldId, matchingPageScope])
    : null;
  useEffect(() => {
    if (!worldId || !inventoryScope) {
      setPageInventory(undefined);
      return;
    }
    const abort = new AbortController();
    void loadMatchingBuildPages(worldId, abort.signal).then(matches => {
      if (!abort.signal.aborted) setPageInventory({ scope: inventoryScope, matches });
    }).catch(() => undefined);
    return () => abort.abort();
  }, [inventoryScope, worldId]);
  useEffect(() => {
    setPagePreview(preview => preview?.scope === inventoryScope ? preview : undefined);
  }, [inventoryScope]);
  const { maps, sources } = worldContextMaterial(content ?? []);
  return (
    <aside className="world-context-panel" aria-label={title}>
      <h3>{title}</h3>
      {controls}
      {WORLD_CONTEXT_ROLES.map(role => {
        const entries = references.filter(reference => reference.role === role);
        if (!entries.length) return null;
        return <div key={role} className="world-context-panel__group">
          <h4>{role}</h4>
          <ul>
            {entries.map(entry => {
              const page = inventoryScope && pageInventory?.scope === inventoryScope
                ? pageInventory?.matches.get(buildPageTitleKey(entry.label))
                : undefined;
              return <li key={entry.nodeId}>
                <SurfaceContextAction aria-label={`Open ${entry.label} in the World viewer`}
                  onClick={event => onOpen(entry.nodeId, event.currentTarget)}>{entry.label}</SurfaceContextAction>
                {page && inventoryScope && <SurfaceContextAction aria-label={`Read matching Build page: ${page.title}`}
                  title={`Read matching Build page: ${page.title}`}
                  onClick={event => setPagePreview({ scope: inventoryScope, page, trigger: event.currentTarget })}>
                  <span aria-hidden="true">📖</span>
                </SurfaceContextAction>}
                {onRemove && entry.explicit && <SurfaceContextAction aria-label={`Remove ${entry.label} from ${role.toLowerCase()}`}
                  onClick={() => onRemove(entry)}>×</SurfaceContextAction>}
              </li>;
            })}
          </ul>
        </div>;
      })}
      {maps.length > 0 && <details className="world-context-panel__group"
        onToggle={event => setMapsOpen(event.currentTarget.open)}>
        <summary>Maps</summary>
        {mapsOpen && <ReadOnlyBodyContent content={maps} sceneWorldId={worldId} />}
      </details>}
      {sources.length > 0 && <details className="world-context-panel__group"
        onToggle={event => setSourcesOpen(event.currentTarget.open)}>
        <summary>Source passages</summary>
        {sourcesOpen && <ReadOnlyBodyContent content={sources} sceneWorldId={worldId} />}
      </details>}
      {!references.length && !maps.length && !sources.length && <p>No World references yet.</p>}
      {children}
      {pagePreview && worldId && pagePreview.scope === inventoryScope &&
        <SavedBuildReferenceDialog key={pagePreview.page.id} page={pagePreview.page} worldId={worldId}
          onClose={() => {
            pagePreview.trigger.focus({ preventScroll: true });
            setPagePreview(undefined);
          }} />}
    </aside>
  );
}
