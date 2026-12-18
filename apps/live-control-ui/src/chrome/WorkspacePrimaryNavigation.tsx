import { compactBuild } from "../buildSurface/buildAuthoring";
import "../buildSurface/buildAuthoring.css";
import { createContext, useCallback, useContext, useId, useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import { createPortal } from "react-dom";
import { CompactAppNavigation } from "./CompactAppNavigation";
import { isAdventureRoute, type AppRouteKey } from "./appChromeConfig";
import { adventureHref as buildAdventureHref, navigatePrimaryAppHref } from "./appNavigation";
import { useSelectedWorld } from "../selectedWorld/SelectedWorldContext";

type PrimaryActionsRef = (element: HTMLDivElement | null) => void;
type AdventureSelection = { worldId: string; planId: string | null; runId?: string };
const stoppedRunStorageKey = (worldId: string, planId: string) =>
  JSON.stringify(["dmb:stopped-run", worldId, planId]);
type AdventureCardFocus = { route: "plan" | "play"; worldId: string; planId: string; runId?: string; sceneId: string | null };
type WorkspaceChrome = {
  registerPrimaryActions: (actionsRef: PrimaryActionsRef) => () => void;
  loadingStatusHost: HTMLDivElement | null;
  toolboxHost: HTMLDivElement | null;
  documentHost: HTMLDivElement | null;
  toolbarHost: HTMLDivElement | null;
  transportHost: HTMLDivElement | null;
  setTransportHost: (element: HTMLDivElement | null) => void;
  requestTransportFocus: (route: "plan" | "play") => void;
  focusTransport: (button: HTMLButtonElement | null) => void;
  rememberAdventure: (selection: AdventureSelection) => void;
  rememberCardFocus: (focus: AdventureCardFocus) => void;
  forgetAdventure: (worldId: string, planId: string) => void;
  forgetRun: (worldId: string, planId: string, runId: string) => void;
  resumeRunHref?: string;
  stopPlay: () => void;
};

const WorkspaceNavigationContext = createContext<WorkspaceChrome | null>(null);

export function useWorkspacePrimaryNavigation() {
  return useContext(WorkspaceNavigationContext);
}

export function WorkspaceToolbox({ children }: { children: ReactNode }) {
  const chrome = useWorkspacePrimaryNavigation();
  if (!chrome) return children;
  return chrome.toolboxHost && createPortal(children, chrome.toolboxHost);
}

export function AdventureTransport({ children }: { children: ReactNode }) {
  const chrome = useWorkspacePrimaryNavigation();
  if (!chrome) return children;
  return chrome.transportHost && createPortal(children, chrome.transportHost);
}

export function useAdventureSelection(worldId: string | null, planId: string | null, runId?: string) {
  const rememberAdventure = useWorkspacePrimaryNavigation()?.rememberAdventure;
  useLayoutEffect(() => {
    if (worldId) rememberAdventure?.({ worldId, planId, runId });
  }, [rememberAdventure, worldId, planId, runId]);
}

export function useAdventureCardFocus(route: AdventureCardFocus["route"], worldId: string | null,
  planId: string | null, sceneId: string | null, runId?: string) {
  const rememberCardFocus = useWorkspacePrimaryNavigation()?.rememberCardFocus;
  useLayoutEffect(() => {
    if (worldId && planId) rememberCardFocus?.({ route, worldId, planId, sceneId, runId });
  }, [rememberCardFocus, route, worldId, planId, sceneId, runId]);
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
      if (!Number.isFinite(bottom)) return;
      const top = `${Math.max(0, Math.ceil(bottom))}px`;
      if (rootStyle.getPropertyValue("--app-chrome-top") !== top) rootStyle.setProperty("--app-chrome-top", top);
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
  const [loadingStatusHost, setLoadingStatusHost] = useState<HTMLDivElement | null>(null);
  const contentId = useId();
  const world = useSelectedWorld();
  const worldId = world.kind === "managed" ? world.worldId : null;
  const [adventure, setAdventure] = useState<AdventureSelection>();
  const [cardFocus, rememberCardFocus] = useState<AdventureCardFocus>();
  const rememberAdventure = useCallback((selection: AdventureSelection) => {
    setAdventure(previous => previous?.worldId === selection.worldId && previous.planId === selection.planId &&
      (!selection.runId || selection.runId === previous.runId) ? previous : selection);
  }, []);
  const forgetRun = useCallback((worldId: string, planId: string, runId: string) => {
    const key = stoppedRunStorageKey(worldId, planId);
    try {
      if (sessionStorage.getItem(key) === runId) sessionStorage.removeItem(key);
    } catch { /* optional navigation memory */ }
    setAdventure(previous => previous?.worldId === worldId && previous.planId === planId && (!previous.runId || previous.runId === runId)
      ? {worldId, planId} : previous);
  }, []);
  const selectedAdventure = adventure?.worldId === worldId ? adventure : undefined;
  const stoppedRunKey = selectedAdventure?.planId
    ? stoppedRunStorageKey(selectedAdventure.worldId, selectedAdventure.planId) : null;
  let rememberedRunId = selectedAdventure?.runId;
  if (!rememberedRunId && stoppedRunKey) {
    try { rememberedRunId = sessionStorage.getItem(stoppedRunKey) ?? undefined; } catch { /* optional navigation memory */ }
  }
  function adventureHref(target: "plan" | "play") {
    const query = new URLSearchParams();
    if (worldId && (!localOnly || adventure?.worldId === worldId)) query.set("world", worldId);
    if (worldId && adventure?.worldId === worldId) {
      if (target === "plan" && adventure.planId) query.set("documentId", adventure.planId);
      if (target === "play") {
        if (rememberedRunId) query.set("run", rememberedRunId);
        else if (adventure.planId) query.set("plan", adventure.planId);
        else query.set("choose", "1");
      }
      if (target !== route && cardFocus?.route === route && cardFocus.worldId === worldId
        && cardFocus.planId === adventure.planId && cardFocus.sceneId && rememberedRunId
        && (route === "plan" || cardFocus.runId === rememberedRunId)) {
        query.set("card", cardFocus.sceneId);
      }
    }
    return buildAdventureHref(target === "plan" ? "prep" : "run", query);
  }
  const [transportHost, setTransportHost] = useState<HTMLDivElement | null>(null);
  const transportFocus = useRef<"plan" | "play" | null>(null);
  const requestTransportFocus = useCallback((destination: "plan" | "play") => {
    transportFocus.current = destination;
  }, []);
  const focusTransport = useCallback((button: HTMLButtonElement | null) => {
    if (!button || button.disabled || transportFocus.current !== route) return;
    transportFocus.current = null;
    button.focus();
  }, [route]);
  const [toolboxHost, setToolboxHost] = useState<HTMLDivElement | null>(null);
  const [documentHost, setDocumentHost] = useState<HTMLDivElement | null>(null);
  const [toolbarHost, setToolbarHost] = useState<HTMLDivElement | null>(null);
  const [primaryActionsRef, setPrimaryActionsRef] = useState<PrimaryActionsRef | undefined>();
  const registerPrimaryActions = useCallback((actionsRef: PrimaryActionsRef) => {
    setPrimaryActionsRef(() => actionsRef);
    return () => setPrimaryActionsRef((current: PrimaryActionsRef | undefined) => current === actionsRef ? undefined : current);
  }, []);
  useChromeOffset(header);

  return (
    <WorkspaceNavigationContext.Provider value={{ registerPrimaryActions, loadingStatusHost, toolboxHost, documentHost, toolbarHost, transportHost, setTransportHost, requestTransportFocus, focusTransport, rememberAdventure, rememberCardFocus,
      forgetRun,
      forgetAdventure(worldId, planId) {
        try { sessionStorage.removeItem(stoppedRunStorageKey(worldId, planId)); } catch { /* optional */ }
        setAdventure(previous => previous?.worldId === worldId && previous.planId === planId ? undefined : previous);
        rememberCardFocus(previous => previous?.worldId === worldId && previous.planId === planId ? undefined : previous);
      },
      resumeRunHref: rememberedRunId ? adventureHref("play") : undefined,
      stopPlay: () => {
        if (!stoppedRunKey || !selectedAdventure?.runId) return;
        try { sessionStorage.setItem(stoppedRunKey, selectedAdventure.runId); } catch { /* optional navigation memory */ }
        requestTransportFocus("plan");
        navigatePrimaryAppHref(adventureHref("plan"));
      },
    }}>
      <div className="workspace-frame"
        data-action-row={((route === "build" || isAdventureRoute(route) || route === "graph" || route === "combat") &&
          (!localOnly || world.kind !== "legacy")) || undefined}
        data-build-compact={route === "build" && compactBuild() || undefined}>
        <ChromeSkipLink contentId={contentId} contentRef={content} />
        <header ref={header} className="app-chrome-header" data-testid="app-chrome-header">
          <CompactAppNavigation toolboxActionsRef={setToolboxHost} documentActionsRef={setDocumentHost} activeRoute={route} localOnly={localOnly} primaryActionsRef={primaryActionsRef}
            signInReturnTo={signInReturnTo} adventureHref={isAdventureRoute(route) ? adventureHref(route) : undefined} />
          <div ref={setLoadingStatusHost} className="workspace-loading-status" />
          <div ref={setToolbarHost} style={{ display: "contents" }} />
        </header>
        <div id={contentId} ref={content} className="workspace-frame__content">{children}</div>
      </div>
    </WorkspaceNavigationContext.Provider>
  );
}
