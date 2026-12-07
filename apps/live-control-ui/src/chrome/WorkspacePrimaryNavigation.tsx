import { createContext, useCallback, useContext, useId, useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import { CompactAppNavigation } from "./CompactAppNavigation";
import { isAdventureRoute, type AppRouteKey } from "./appChromeConfig";
import { interceptPrimaryNavigationClick } from "./appNavigation";
import { useSelectedWorld } from "../selectedWorld/SelectedWorldContext";
import { worldScopedSurfaceHref } from "../selectedWorld/worldSelectionNavigation";
import "./AdventureWorkspaceNavigation.css";

type PrimaryActionsRef = (element: HTMLDivElement | null) => void;
type AdventureSelection = { worldId: string; planId: string | null; runId?: string };
type WorkspaceChrome = {
  registerPrimaryActions: (actionsRef: PrimaryActionsRef) => () => void;
  toolbarHost: HTMLDivElement | null;
  rememberAdventure: (selection: AdventureSelection) => void;
};

const WorkspaceNavigationContext = createContext<WorkspaceChrome | null>(null);

export function useWorkspacePrimaryNavigation() {
  return useContext(WorkspaceNavigationContext);
}

export function useAdventureSelection(worldId: string | null, planId: string | null, runId?: string) {
  const rememberAdventure = useWorkspacePrimaryNavigation()?.rememberAdventure;
  useLayoutEffect(() => {
    if (worldId) rememberAdventure?.({ worldId, planId, runId });
  }, [rememberAdventure, worldId, planId, runId]);
}

export function ChromeSkipLink({ contentId, contentRef }: {
  contentId: string;
  contentRef: RefObject<HTMLElement | null>;
}) {
  return <a className="app-skip-link" href={`#${contentId}`} onClick={event => {
    const content = contentRef.current;
    if (!content) return;
    const target = content.querySelector<HTMLElement>("main, [role='main']") ?? content;
    event.preventDefault();
    if (!target.hasAttribute("tabindex")) target.tabIndex = -1;
    target.focus();
  }}>Skip to content</a>;
}

/** Align fixed drawers with the owner of the visible header. */
export function useChromeOffset(headerRef: RefObject<HTMLElement | null>, enabled = true) {
  useLayoutEffect(() => {
    const header = headerRef.current;
    if (!enabled || !header) return;
    const rootStyle = document.documentElement.style;
    const previousTop = rootStyle.getPropertyValue("--app-chrome-top");
    const previousPriority = rootStyle.getPropertyPriority("--app-chrome-top");
    const update = () => {
      const bottom = header.getBoundingClientRect().bottom;
      if (Number.isFinite(bottom)) rootStyle.setProperty("--app-chrome-top", `${Math.max(0, Math.ceil(bottom))}px`);
    };
    update();
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(update);
    observer?.observe(header);
    window.addEventListener("resize", update, { passive: true });
    window.addEventListener("scroll", update, { passive: true });
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", update);
      window.removeEventListener("scroll", update);
      if (previousTop) rootStyle.setProperty("--app-chrome-top", previousTop, previousPriority);
      else rootStyle.removeProperty("--app-chrome-top");
    };
  }, [enabled, headerRef]);
}

export function WorkspacePrimaryNavigation({ route, localOnly = false, signInReturnTo, children }: {
  route: AppRouteKey;
  localOnly?: boolean;
  signInReturnTo?: string;
  children: ReactNode;
}) {
  const header = useRef<HTMLElement>(null);
  const content = useRef<HTMLDivElement>(null);
  const contentId = useId();
  const world = useSelectedWorld();
  const worldId = world.kind === "managed" ? world.worldId : null;
  const [adventure, setAdventure] = useState<AdventureSelection>();
  const rememberAdventure = useCallback((selection: AdventureSelection) => {
    setAdventure(previous => previous?.worldId === selection.worldId && previous.planId === selection.planId &&
      (!selection.runId || selection.runId === previous.runId) ? previous : selection);
  }, []);
  function adventureHref(target: "plan" | "play") {
    const href = worldScopedSurfaceHref(`/${target}`, localOnly ? null : worldId);
    if (!worldId || adventure?.worldId !== worldId) return href;
    const destination = new URL(href, window.location.origin);
    destination.searchParams.set("world", worldId);
    if (target === "plan" && adventure.planId) destination.searchParams.set("documentId", adventure.planId);
    else if (adventure.runId) destination.searchParams.set("run", adventure.runId);
    else if (target === "play" && adventure.planId) destination.searchParams.set("plan", adventure.planId);
    else if (target === "play") destination.searchParams.set("choose", "1");
    return destination.pathname + destination.search;
  }
  const [toolbarHost, setToolbarHost] = useState<HTMLDivElement | null>(null);
  const [primaryActionsRef, setPrimaryActionsRef] = useState<PrimaryActionsRef | undefined>();
  const registerPrimaryActions = useCallback((actionsRef: PrimaryActionsRef) => {
    setPrimaryActionsRef(() => actionsRef);
    return () => setPrimaryActionsRef((current: PrimaryActionsRef | undefined) => current === actionsRef ? undefined : current);
  }, []);
  useChromeOffset(header);

  return (
    <WorkspaceNavigationContext.Provider value={{ registerPrimaryActions, toolbarHost, rememberAdventure }}>
      <div className="workspace-frame">
        <ChromeSkipLink contentId={contentId} contentRef={content} />
        <header ref={header} className="app-chrome-header" data-testid="app-chrome-header">
          <CompactAppNavigation activeRoute={route} localOnly={localOnly} primaryActionsRef={primaryActionsRef}
            signInReturnTo={signInReturnTo} adventureHref={isAdventureRoute(route) ? adventureHref(route) : undefined} />
          {isAdventureRoute(route) && <nav className="app-site-nav adventure-workspace-nav" aria-label="Adventure workspace">
            <a href={adventureHref("plan")} className={route === "plan" ? "active" : undefined} aria-current={route === "plan" ? "page" : undefined}
              onClick={interceptPrimaryNavigationClick}>Prep</a>
            <a href={adventureHref("play")} className={route === "play" ? "active" : undefined} aria-current={route === "play" ? "page" : undefined}
              onClick={interceptPrimaryNavigationClick}>Run</a>
          </nav>}
          <div ref={setToolbarHost} style={{ display: "contents" }} />
        </header>
        <div id={contentId} ref={content} className="workspace-frame__content">{children}</div>
      </div>
    </WorkspaceNavigationContext.Provider>
  );
}
