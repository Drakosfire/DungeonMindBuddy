import { useEffect, useRef, type CSSProperties, type ReactNode } from "react";

import type {
  ActiveProjection,
  ProjectionHostLabels,
  ProjectionHostNavigationItem,
  ProjectionHostTheme,
  ProjectionSize,
} from "./types";
import "./projectionHost.css";
import { PeekClaim } from "../peekHost";

export interface ProjectionHostProps {
  active: ActiveProjection | null;
  navigationItems: readonly ProjectionHostNavigationItem[];
  labels: ProjectionHostLabels;
  theme?: ProjectionHostTheme | null;
  body: ReactNode;
  retainedBody?: ReactNode;
  onNavigate: (itemId: string) => void;
  onClose: () => void;
  onExpand: () => void;
  placement?: "legacy" | "peek";
}

function projectionDrawerClass(size: ProjectionSize | undefined): string {
  if (size === "fullscreen") {
    return "surface-projection-drawer surface-projection-drawer--fullscreen";
  }
  if (size === "wide") {
    return "surface-projection-drawer surface-projection-drawer--wide";
  }
  return "surface-projection-drawer surface-projection-drawer--compact";
}

/**
 * Controlled Projection host shell (BLD-SIH-03a).
 * Owns projection panel DOM and lifecycle.
 */
export function ProjectionHost({
  active,
  navigationItems,
  labels,
  theme,
  body,
  retainedBody,
  onNavigate,
  onClose,
  onExpand,
  placement = "legacy",
}: ProjectionHostProps) {
  const isOpen = active !== null;
  const usesPeek = placement === "peek";
  const activeToolId = active?.kind === "tool" ? active.key : null;
  const showModalBackdrop = !usesPeek && isOpen && active?.kind === "tool";
  const drawerClass = projectionDrawerClass(active?.size);
  const toolsNavRef = useRef<HTMLElement | null>(null);
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);
  const returnFocus = useRef<{key:string; button:HTMLButtonElement} | null>(null);
  const launchFocusRef = useRef<HTMLElement | null>(null);
  const rootClass = [
    "surface-projection-host",
    isOpen ? "surface-projection-host--open" : "",
    usesPeek ? "surface-projection-host--peek" : "",
    active?.kind === "content" ? "surface-projection-host--reference" : "",
  ]
    .filter(Boolean)
    .join(" ");

  const themeStyle = (theme?.tokens ?? {}) as CSSProperties;

  useEffect(() => {
    document.body.classList.toggle("surface-projection-open", isOpen && !usesPeek);
    return () => {
      document.body.classList.remove("surface-projection-open");
    };
  }, [isOpen, usesPeek]);

  useEffect(() => {
    if (isOpen) {
      const focused = document.activeElement;
      launchFocusRef.current = focused instanceof HTMLElement && focused !== document.body ? focused : null;
      return;
    }
    const launcher = launchFocusRef.current;
    launchFocusRef.current = null;
    if (launcher?.isConnected && document.activeElement === document.body) {
      launcher.focus({ preventScroll: true });
    }
  }, [isOpen]);

  useEffect(() => {
    if (active?.retained) {
      const button = toolsNavRef.current?.querySelector<HTMLButtonElement>('button[aria-pressed="true"]');
      returnFocus.current = button ? {key:active.retained.projection.key, button} : null;
    }
    const launcher = returnFocus.current;
    if (launcher && !active?.retained) {
      returnFocus.current = null;
      if (activeToolId === launcher.key && launcher.button.isConnected) {
        launcher.button.focus({preventScroll:true});
        return;
      }
    }
    if (!isOpen || (activeToolId && toolsNavRef.current?.contains(document.activeElement))) return;
    closeButtonRef.current?.focus();
  }, [isOpen, active?.key, activeToolId, active?.retained?.projection.key]);

  useEffect(() => {
    if (!isOpen) return;
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    document.addEventListener("keydown", closeOnEscape);
    return () => document.removeEventListener("keydown", closeOnEscape);
  }, [isOpen, onClose]);

  if (!isOpen) {
    return null;
  }

  const host = (
    <div
      className={rootClass}
      style={themeStyle}
      data-md-theme={theme?.themeId}
      data-projection-key={active?.key}
    >
      <div
        className="surface-projection-backdrop"
        hidden={!showModalBackdrop}
        onClick={onClose}
        aria-hidden="true"
      />
      <aside
        id="surface-projection-drawer"
        className={drawerClass}
        aria-label={active ? `${active.title} projection` : labels.closedDrawerLabel}
      >
        <header className="surface-projection-header">
          <div>
            <p className="surface-projection-kicker">
              {active?.kind === "content" ? labels.contentKicker : labels.toolKicker}
            </p>
            <h2>{active?.kind === "content" ? labels.contentTitle : labels.toolTitle}</h2>
          </div>
          <div className="surface-projection-header-actions">
            {active?.kind === "content" && active.glanceOnly ? (
              <button type="button" onClick={onExpand}>
                Expand
              </button>
            ) : null}
            <button
              type="button"
              ref={closeButtonRef}
              onClick={onClose}
              aria-label={labels.closeLabel}
            >
              ×
            </button>
          </div>
        </header>
        <nav
          ref={toolsNavRef}
          className="surface-projection-nav"
          aria-label={labels.navigationLabel}
          hidden={active?.kind === "content"}
        >
          {navigationItems.map((item) => (
            <button
              key={item.id}
              type="button"
              className={activeToolId === item.id ? "active" : undefined}
              aria-pressed={activeToolId === item.id}
              onClick={() => onNavigate(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>
        <div className="surface-projection-body" hidden={retainedBody != null}>{retainedBody ?? body}</div>
        {retainedBody != null && <div className="surface-projection-body">{body}</div>}
      </aside>
    </div>
  );

  return usesPeek ? (
    <PeekClaim
      kind="projection"
      active={isOpen}
      label={active?.title ?? labels.toolTitle}
      onDismiss={onClose}
    >
      {host}
    </PeekClaim>
  ) : host;
}
