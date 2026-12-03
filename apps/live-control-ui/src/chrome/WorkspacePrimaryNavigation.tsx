import { createContext, useCallback, useContext, useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import { CompactAppNavigation } from "./CompactAppNavigation";
import type { AppRouteKey } from "./appChromeConfig";

type PrimaryActionsRef = (element: HTMLDivElement | null) => void;
type WorkspaceChrome = {
  registerPrimaryActions: (actionsRef: PrimaryActionsRef) => () => void;
  toolbarHost: HTMLDivElement | null;
};

const WorkspaceNavigationContext = createContext<WorkspaceChrome | null>(null);

export function useWorkspacePrimaryNavigation() {
  return useContext(WorkspaceNavigationContext);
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

export function WorkspacePrimaryNavigation({ route, localOnly = false, children }: {
  route: AppRouteKey;
  localOnly?: boolean;
  children: ReactNode;
}) {
  const header = useRef<HTMLElement>(null);
  const [toolbarHost, setToolbarHost] = useState<HTMLDivElement | null>(null);
  const [primaryActionsRef, setPrimaryActionsRef] = useState<PrimaryActionsRef | undefined>();
  const registerPrimaryActions = useCallback((actionsRef: PrimaryActionsRef) => {
    setPrimaryActionsRef(() => actionsRef);
    return () => setPrimaryActionsRef((current: PrimaryActionsRef | undefined) => current === actionsRef ? undefined : current);
  }, []);
  useChromeOffset(header);

  return (
    <WorkspaceNavigationContext.Provider value={{ registerPrimaryActions, toolbarHost }}>
      <div className="workspace-frame">
        <header ref={header} className="app-chrome-header" data-testid="app-chrome-header">
          <CompactAppNavigation activeRoute={route} localOnly={localOnly} primaryActionsRef={primaryActionsRef} />
          <div ref={setToolbarHost} style={{ display: "contents" }} />
        </header>
        {children}
      </div>
    </WorkspaceNavigationContext.Provider>
  );
}
