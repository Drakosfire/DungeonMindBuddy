import { type ReactNode, useId, useLayoutEffect, useRef } from "react";
import { createPortal } from "react-dom";

import type { SurfaceInteractionWorkObjectIdentity } from "../surfaceInteraction/types";
import {
  SurfaceContextHost,
} from "../surfaceInteraction/contextHost";
import { PeekRegionSlot, usePeekRegionState } from "../surfaceInteraction/peekHost";
import type { AppRouteKey } from "./appChromeConfig";
import { CompactAppNavigation } from "./CompactAppNavigation";
import { ChromeSkipLink, useChromeOffset, useWorkspacePrimaryNavigation } from "./WorkspacePrimaryNavigation";

export interface AppChromeAction {
  id: string;
  label: string;
  eyebrow?: string;
  onClick: () => void;
  disabled?: boolean;
  /** Specific reason surfaced through Surface Interaction availability. */
  disabledReason?: string;
  pressed?: boolean;
}

export interface AppChromeToolSection {
  id: string;
  title: string;
  actions: AppChromeAction[];
  defaultOpen?: boolean;
  /** Optional rich panel under the section actions (e.g. graph search). */
  panel?: ReactNode;
}

export interface AppChromeTools {
  pinnedActions?: AppChromeAction[];
  sections?: AppChromeToolSection[];
}

export interface AppChromeToolsGeneration {
  target: SurfaceInteractionWorkObjectIdentity;
  tools: AppChromeTools;
}

interface AppChromeProps {
  workspaceLayout?: "content" | "bounded";
  activeRoute: AppRouteKey;
  primaryActionsRef?: (element: HTMLDivElement | null) => void;
  contextToolbarRef?: (element: HTMLDivElement | null) => void;
  /** Local guest entry suppresses controls that call hosted World owners. */
  localOnlyNavigation?: boolean;
  children: ReactNode;
}

export function AppChrome({
  primaryActionsRef,
  contextToolbarRef,
  activeRoute,
  localOnlyNavigation = false,
  workspaceLayout = "content",
  children,
}: AppChromeProps) {
  const { winner: secondaryContext } = usePeekRegionState();
  const supportsSharedPeek = ["build", "plan", "play", "ingest"].includes(activeRoute);
  const priorSecondaryKindRef = useRef(secondaryContext?.kind ?? null);
  const secondaryKindRef = useRef(secondaryContext?.kind ?? null);
  secondaryKindRef.current = secondaryContext?.kind ?? null;
  const savedNarrowScrollYRef = useRef<number | null>(null);
  const centerRef = useRef<HTMLDivElement | null>(null);
  const contentRef = useRef<HTMLDivElement | null>(null);
  const contentId = useId();
  const chromeHeaderRef = useRef<HTMLElement | null>(null);
  const workspaceChrome = useWorkspacePrimaryNavigation();
  const registerPrimaryActions = workspaceChrome?.registerPrimaryActions;
  useLayoutEffect(() => {
    if (primaryActionsRef) return registerPrimaryActions?.(primaryActionsRef);
  }, [registerPrimaryActions, primaryActionsRef]);
  useChromeOffset(chromeHeaderRef, !workspaceChrome);
  const savedCenterScrollRef = useRef<{ element: HTMLElement; top: number } | null>(null);

  useLayoutEffect(() => {
    const center = centerRef.current;
    if (!supportsSharedPeek || !center) return;
    const captureReadingPosition = (event: Event) => {
      if (secondaryKindRef.current !== null) return;
      const element = event.target;
      if (!(element instanceof HTMLElement) || !center.contains(element)) return;
      savedCenterScrollRef.current = { element, top: element.scrollTop };
    };
    center.addEventListener("scroll", captureReadingPosition, true);
    return () => center.removeEventListener("scroll", captureReadingPosition, true);
  }, [supportsSharedPeek]);

  useLayoutEffect(() => {
    if (!supportsSharedPeek) return;
    const previousKind = priorSecondaryKindRef.current;
    const nextKind = secondaryContext?.kind ?? null;
    const narrow = window.matchMedia?.("(max-width: 900px)").matches ?? false;

    if (previousKind === null && nextKind !== null && narrow) {
      savedNarrowScrollYRef.current = window.scrollY;
      requestAnimationFrame(() => window.scrollTo({ top: 0, behavior: "auto" }));
    } else if (previousKind !== null && nextKind === null && savedNarrowScrollYRef.current !== null) {
      const returnY = savedNarrowScrollYRef.current;
      savedNarrowScrollYRef.current = null;
      const centerReadingPosition = savedCenterScrollRef.current;
      requestAnimationFrame(() => {
        window.scrollTo({ top: returnY, behavior: "auto" });
        if (centerReadingPosition?.element.isConnected) {
          centerReadingPosition.element.scrollTop = centerReadingPosition.top;
        }
      });
    }

    priorSecondaryKindRef.current = nextKind;
  }, [supportsSharedPeek, secondaryContext?.kind]);

  const mainContent = (
    <div ref={contentRef} id={contentId} tabIndex={-1} className="app-wrap" data-workspace-layout={workspaceLayout}>
      {supportsSharedPeek || workspaceLayout === "bounded" ? (
        <div className="app-chrome-workspace">
          <div ref={centerRef} className="app-chrome-center" data-testid="app-chrome-center">
            {activeRoute === "play" ? (
              <div className="app-chrome-play-workspace" data-testid="app-chrome-play-workspace">{children}</div>
            ) : children}
          </div>
          {supportsSharedPeek ? <PeekRegionSlot /> : null}
        </div>
      ) : children}
    </div>
  );

  const contextualControls = <>
    <SurfaceContextHost />
    {contextToolbarRef && <div ref={contextToolbarRef} />}
  </>;

  return (
    <div className="app-shell">
      <div className="app-shell-layout">
        {!workspaceChrome && <ChromeSkipLink contentId={contentId} contentRef={contentRef} />}
        {workspaceChrome ? (
          workspaceChrome.toolbarHost && createPortal(contextualControls, workspaceChrome.toolbarHost)
        ) : (
          <header ref={chromeHeaderRef} className="app-chrome-header" data-testid="app-chrome-header">
            <CompactAppNavigation activeRoute={activeRoute} localOnly={localOnlyNavigation} primaryActionsRef={primaryActionsRef} />
            {contextualControls}
          </header>
        )}
        {mainContent}
      </div>

    </div>
  );
}
