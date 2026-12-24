import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent, type ReactNode, type RefObject } from "react";
import "./ConversationDock.css";
import { useConversationPlacement } from "./conversationPlacement";

export interface ConversationDockProps {
  reader: ReactNode;
  readerLabel?: string;
  conversationLabel?: string;
  messages: ReactNode;
  composer: ReactNode;
  title?: string;
  showTitle?: boolean;
  contextLabel?: string;
  contextDetails?: ReactNode;
  collapsedPreview?: ReactNode;
  collapseMode?: "composer" | "launcher";
  launcher?: ReactNode;
  fullscreenEnabled?: boolean;
  headerActions?: ReactNode;
  menuActions?: ReactNode;
  menuRef?: RefObject<HTMLDetailsElement | null>;
  initialExpanded?: boolean;
  takeInitialFocus?: () => boolean;
  expanded?: boolean;
  initialHeight?: number;
  minHeight?: number;
  maxHeight?: number;
  minimumReaderHeight?: number;
  onExpandedChange?: (expanded: boolean) => void;
  className?: string;
  style?: CSSProperties;
}

/**
 * A height-owning workspace's reader and floating conversation column.
 * Context mounts on first opening, then retains its state through collapse.
 * Other slots stay mounted throughout. Callers own messages,
 * compact composer behavior, verified context and all external actions.
 * Paint through --conversation-dock-* variables; no application providers.
 */
export function ConversationDock({
  reader, readerLabel = "Workspace content", conversationLabel, messages, composer, title = "Buddy", showTitle = true, contextLabel = "Context",
  contextDetails, collapsedPreview, collapseMode = "composer", launcher, fullscreenEnabled = false, headerActions, menuActions, menuRef, initialExpanded = false, takeInitialFocus, expanded: controlledExpanded,
  initialHeight, minHeight = 280, maxHeight = 1440,
  minimumReaderHeight = 160, onExpandedChange, className = "", style,
}: ConversationDockProps) {
  const id = useId();
  const [placement, setPlacement] = useConversationPlacement();
  const ownMenu = useRef<HTMLDetailsElement>(null);
  const menu = menuRef ?? ownMenu;
  const [menuOpen, setMenuOpen] = useState(false);
  const contextPanel = useRef<HTMLDivElement>(null);
  const dismissOptions = useCallback((returnFocus: boolean) => {
    if (menu.current) menu.current.open = false;
    setMenuOpen(false);
    if (returnFocus) menu.current?.querySelector<HTMLElement>("summary")?.focus({preventScroll:true});
  }, [menu]);
  useEffect(() => {
    if (!menuOpen) return;
    const outside = (event: globalThis.PointerEvent) => {
      if (menu.current?.open && event.target instanceof Node && !menu.current.contains(event.target)) dismissOptions(false);
    };
    const escape = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape" && menu.current?.open) {
        if (event.target instanceof Element && event.target.closest("dialog")?.closest("dialog:modal")) return;
        event.preventDefault(); event.stopPropagation(); dismissOptions(true);
      }
    };
    document.addEventListener("pointerdown", outside, true);
    document.addEventListener("keydown", escape, true);
    return () => { document.removeEventListener("pointerdown", outside, true); document.removeEventListener("keydown", escape, true); };
  }, [dismissOptions, menu, menuOpen]);
  const root = useRef<HTMLDivElement>(null);
  const messageRegion = useRef<HTMLDivElement>(null);
  const composerRegion = useRef<HTMLDivElement>(null);
  const scrollPosition = useRef(0);
  const launcherRegion = useRef<HTMLDivElement>(null);
  const conversationRegion = useRef<HTMLElement>(null);
  const fullscreenButton = useRef<HTMLButtonElement>(null);
  const dockToggle = useRef<HTMLButtonElement>(null);
  const [fullscreen, setFullscreen] = useState(false);
  const [floatWidth, setFloatWidth] = useState<number>();
  const drag = useRef<{ x: number; y: number; height: number; pointerId: number;
    bounds: ReturnType<typeof floatBounds> } | null>(null);
  const [floatOffset, setFloatOffset] = useState({right: 0, bottom: 0});
  const moving = useRef<{pointerId: number; x: number; y: number; right: number; bottom: number} | null>(null);
  const [localExpanded, setExpanded] = useState(initialExpanded);
  const expanded = controlledExpanded ?? localExpanded;
  const previousExpanded = useRef(expanded);
  const initialLayout = useRef(true);
  const [contextOpen, setContextOpen] = useState(false);
  const [contextVisited, setContextVisited] = useState(false);
  const [requestedHeight, setRequestedHeight] = useState<number | null>(initialHeight ?? null);
  const [containerHeight, setContainerHeight] = useState<number | null>(null);
  const [containerWidth, setContainerWidth] = useState<number | null>(null);
  const hasReader = reader !== null && reader !== undefined && reader !== false;
  const [resizing, setResizing] = useState(false);
  const hasContext = contextDetails !== undefined && contextDetails !== null && contextDetails !== false;

  const reserve = containerHeight === null ? minimumReaderHeight : Math.min(minimumReaderHeight, containerHeight * 0.3);
  const ceiling = Math.max(160, Math.min(maxHeight, containerHeight === null ? maxHeight : containerHeight - reserve - (hasReader ? 32 : 0)));
  const floor = Math.min(Math.max(160, minHeight), ceiling);
  const narrowWorkspace = hasReader && containerWidth !== null && containerWidth < 832;
  const effectivePlacement = narrowWorkspace && placement === "side" ? "bottom" : placement;
  const preferredHeight = narrowWorkspace || effectivePlacement === "bottom"
    ? Math.round((containerHeight ?? 680) * 0.62) : 640;
  const height = Math.max(floor, Math.min(ceiling, requestedHeight ?? preferredHeight));

  const canMoveFloat = hasReader && effectivePlacement === "float" && expanded && !fullscreen;
  useLayoutEffect(() => {
    if (!canMoveFloat) moving.current = null;
  }, [canMoveFloat]);

  useLayoutEffect(() => {
    const element = root.current;
    if (!element) return;
    const measure = () => {
      const next = element.getBoundingClientRect();
      if (next.height > 0) setContainerHeight(next.height);
      if (next.width > 0) setContainerWidth(next.width);
    };
    measure();
    if (typeof ResizeObserver !== "undefined") {
      const observer = new ResizeObserver(measure);
      observer.observe(element);
      return () => observer.disconnect();
    }
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, []);

  useLayoutEffect(() => {
    if (expanded && messageRegion.current) messageRegion.current.scrollTop = scrollPosition.current;
    if (!expanded) {
      if (menu.current) menu.current.open = false;
      setMenuOpen(false);
      setContextOpen(false);
      setFullscreen(false);
      if (collapseMode === "launcher" && previousExpanded.current) launcherRegion.current?.querySelector<HTMLElement>("button,a")?.focus({ preventScroll: true });
    } else if (collapseMode === "launcher" && (!previousExpanded.current || (initialLayout.current && takeInitialFocus?.()))) {
      const input = composerRegion.current?.querySelector<HTMLElement>("textarea:not(:disabled),input:not(:disabled)");
      (input ?? dockToggle.current)?.focus({ preventScroll: true });
    }
    previousExpanded.current = expanded;
    initialLayout.current = false;
  }, [expanded, collapseMode, takeInitialFocus]);

  useLayoutEffect(() => {
    if (!hasContext) setContextOpen(false);
    else if (contextOpen && expanded) contextPanel.current?.focus({preventScroll:true});
  }, [hasContext, contextOpen, expanded]);

  function changeExpanded(next: boolean) {
    if (next === expanded) return;
    if (!next) {
      scrollPosition.current = messageRegion.current?.scrollTop ?? 0;
      setContextOpen(false);
      const focused = document.activeElement;
      if (collapseMode === "composer" && focused && messageRegion.current?.contains(focused)) {
        composerRegion.current?.querySelector<HTMLElement>("textarea,input,button,select")?.focus({ preventScroll: true });
      }
    }
    setExpanded(next);
    onExpandedChange?.(next);
  }

  const topLimit = canMoveFloat && containerHeight !== null
    ? Math.max(height, Math.min(ceiling, containerHeight - 32 - floatOffset.bottom)) : ceiling;

  function resizeFromKeyboard(event: KeyboardEvent<HTMLButtonElement>) {
    const edge = event.currentTarget.dataset.edge;
    const bounds = canMoveFloat && floatBounds();
    if (bounds && edge) {
      const delta = edge === "bottom"
        ? {ArrowUp: -24, ArrowDown: 24} : {ArrowLeft: -24, ArrowRight: 24};
      const amount = delta[event.key as keyof typeof delta];
      if (amount === undefined) return;
      event.preventDefault();
      resizeEdge(bounds, edge, amount);
      return;
    }
    const requested = event.key === "ArrowUp" ? height + 24
      : event.key === "ArrowDown" ? height - 24
      : event.key === "Home" ? floor
      : event.key === "End" ? ceiling : null;
    if (requested === null) return;
    event.preventDefault();
    changeExpanded(true);
    setRequestedHeight(Math.max(floor, Math.min(topLimit, requested)));
  }

  function startResize(event: PointerEvent<HTMLButtonElement>) {
    if (event.button !== 0 || event.isPrimary === false || drag.current) return;
    drag.current = { x: event.clientX, y: event.clientY, bounds: canMoveFloat ? floatBounds() : null, height, pointerId: event.pointerId };
    event.currentTarget.setPointerCapture?.(event.pointerId);
    changeExpanded(true);
    setResizing(true);
  }

  function moveResize(event: PointerEvent<HTMLButtonElement>) {
    if (!drag.current || drag.current.pointerId !== event.pointerId) return;
    if (drag.current.bounds) {
      const edge = event.currentTarget.dataset.edge ?? "top";
      resizeEdge(drag.current.bounds, edge, edge === "left" || edge === "right"
        ? event.clientX - drag.current.x : event.clientY - drag.current.y);
      return;
    }
    setRequestedHeight(Math.max(floor, Math.min(ceiling, drag.current.height + drag.current.y - event.clientY)));
  }

  function finishResize(event: PointerEvent<HTMLButtonElement>) {
    if (drag.current?.pointerId !== event.pointerId) return;
    drag.current = null;
    if (event.currentTarget.hasPointerCapture?.(event.pointerId)) event.currentTarget.releasePointerCapture?.(event.pointerId);
    setResizing(false);
  }

  function floatBounds() {
    const workspace = root.current?.getBoundingClientRect();
    const dock = conversationRegion.current?.getBoundingClientRect();
    if (!workspace || !dock) return null;
    return {
      width: dock.width, height: dock.height,
      right: Math.max(0, workspace.right - dock.right - 16),
      bottom: Math.max(0, workspace.bottom - dock.bottom - 16),
      maxRight: Math.max(0, workspace.width - dock.width - 32),
      maxBottom: Math.max(0, workspace.height - dock.height - 32),
    };
  }

  function resizeEdge(b: NonNullable<ReturnType<typeof floatBounds>>, edge: string, delta: number) {
    // Keep the opposite edge fixed, even when dragged past the workspace.
    if (edge === "left" || edge === "right") {
      const space = edge === "left" ? b.maxRight - b.right : b.right;
      const width = Math.min(b.width + space, Math.max(288, b.width + (edge === "left" ? -delta : delta)));
      setFloatWidth(width);
      setFloatOffset({right: edge === "right" ? b.right + b.width - width : b.right, bottom: b.bottom});
    } else {
      const space = edge === "top" ? b.maxBottom - b.bottom : b.bottom;
      const next = Math.min(ceiling, b.height + space, Math.max(floor, b.height + (edge === "top" ? -delta : delta)));
      setRequestedHeight(next);
      setFloatOffset({right: b.right, bottom: edge === "bottom" ? b.bottom + b.height - next : b.bottom});
    }
  }

  function moveFloat(right: number, bottom: number) {
    const bounds = floatBounds();
    if (bounds) setFloatOffset({
      right: Math.max(0, Math.min(bounds.maxRight, right)),
      bottom: Math.max(0, Math.min(bounds.maxBottom, bottom)),
    });
  }

  function startMove(event: PointerEvent<HTMLButtonElement>) {
    if (event.button !== 0 || event.isPrimary === false || moving.current) return;
    const bounds = floatBounds();
    if (!bounds) return;
    moving.current = {pointerId: event.pointerId, x: event.clientX, y: event.clientY,
      right: bounds.right, bottom: bounds.bottom};
    event.currentTarget.setPointerCapture?.(event.pointerId);
  }

  function dragFloat(event: PointerEvent<HTMLButtonElement>) {
    const start = moving.current;
    if (!start || start.pointerId !== event.pointerId) return;
    moveFloat(start.right + start.x - event.clientX, start.bottom + start.y - event.clientY);
  }

  function finishMove(event: PointerEvent<HTMLButtonElement>) {
    if (moving.current?.pointerId !== event.pointerId) return;
    moving.current = null;
    if (event.currentTarget.hasPointerCapture?.(event.pointerId)) event.currentTarget.releasePointerCapture?.(event.pointerId);
  }

  function moveFloatWithKeyboard(event: KeyboardEvent<HTMLButtonElement>) {
    const directions: Record<string, [number, number] | undefined> = {ArrowLeft: [1, 0], ArrowRight: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1]};
    const direction = directions[event.key];
    if (!direction && event.key !== "Home") return;
    event.preventDefault();
    const bounds = floatBounds();
    if (!bounds) return;
    if (event.key === "Home") moveFloat(0, 0);
    else if (direction) moveFloat(bounds.right + 24 * direction[0], bounds.bottom + 24 * direction[1]);
  }

  function toggleFullscreen() {
    scrollPosition.current = messageRegion.current?.scrollTop ?? 0;
    setFullscreen(!fullscreen);
  }

  function fullscreenKeys(event: KeyboardEvent<HTMLElement>) {
    // Portal events bubble through React. Native dialogs own Escape and Tab.
    if (!fullscreen || event.defaultPrevented || !event.currentTarget.contains(event.target as Node)) return;
    if (event.key === "Escape") {
      event.preventDefault(); setFullscreen(false); fullscreenButton.current?.focus({ preventScroll: true });
    } else if (event.key === "Tab") {
      const controls = Array.from(conversationRegion.current?.querySelectorAll<HTMLElement>("button:not(:disabled),input:not(:disabled),textarea:not(:disabled),select:not(:disabled),a[href],summary,[tabindex='0']") ?? []).filter((node) => {
        if (node.closest("[hidden]")) return false;
        const details = node.closest("details");
        return (!details || details.open || node === details.querySelector("summary")) && node.getClientRects().length > 0;
      });
      const first = controls[0], last = controls[controls.length - 1];
      if (event.shiftKey && document.activeElement === first && last) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last && first) { event.preventDefault(); first.focus(); }
    }
  }

  useLayoutEffect(() => {
    if (messageRegion.current && expanded) messageRegion.current.scrollTop = scrollPosition.current;
  }, [fullscreen, expanded]);

  const variables = {
    ...style,
    ...(canMoveFloat && floatWidth !== undefined && {"--conversation-dock-column-width": floatWidth+"px",
      "--conversation-dock-user-width": floatWidth+"px"}),
    "--conversation-dock-height": `${height}px`,
    "--conversation-dock-float-right": `${floatOffset.right}px`,
    "--conversation-dock-float-bottom": `${floatOffset.bottom}px`,
  } as CSSProperties;

  return (
    <div ref={root} data-placement={effectivePlacement} data-preferred-placement={placement} className={`conversation-dock ${hasReader ? "has-reader" : ""} ${narrowWorkspace ? "is-narrow" : ""} ${expanded ? "is-expanded" : ""} ${resizing ? "is-resizing" : ""} ${fullscreen ? "is-fullscreen" : ""} ${collapseMode === "launcher" ? "has-launcher-collapse" : ""} ${className}`.trim()} style={variables}>
      <div className="conversation-dock__reader" hidden={fullscreen} role="region" aria-label={readerLabel}>{reader}</div>
      <section ref={conversationRegion} id={`${id}-conversation`} className="conversation-dock__conversation" hidden={collapseMode === "launcher" && !expanded} role={fullscreen ? "dialog" : undefined} aria-modal={fullscreen || undefined} onKeyDown={fullscreenKeys} onSubmitCapture={() => setContextOpen(false)} aria-label={conversationLabel ?? `${title} conversation`}>
        <button type="button" role="separator" aria-label={title === "Conversation" ? "Resize conversation" : `Resize ${title} conversation`} aria-orientation="horizontal"
          aria-controls={`${id}-messages`} aria-valuemin={floor} aria-valuemax={topLimit} aria-valuenow={height}
          hidden={fullscreen} className="conversation-dock__resize" onKeyDown={resizeFromKeyboard}
          onPointerDown={startResize} onPointerMove={moveResize} onPointerUp={finishResize} onPointerCancel={finishResize} onLostPointerCapture={finishResize}>
          <span aria-hidden="true" />
        </button>
        {canMoveFloat && (["left", "right", "bottom"] as const).map(edge =>
          <button key={edge} type="button" className="conversation-dock__edge" data-edge={edge}
            aria-label={`Resize conversation from ${edge}`} title={`Drag or use arrow keys to resize from ${edge}`}
            onPointerDown={startResize} onPointerMove={moveResize} onPointerUp={finishResize}
            onPointerCancel={finishResize} onLostPointerCapture={finishResize} onKeyDown={resizeFromKeyboard} />
        )}
        <header className="conversation-dock__header">
          {canMoveFloat &&
            <button type="button" className="conversation-dock__move" aria-label="Move conversation"
              aria-keyshortcuts="ArrowUp ArrowDown ArrowLeft ArrowRight Home"
              title="Drag to move. Use arrow keys when focused. Home resets the position."
              onPointerDown={startMove} onPointerMove={dragFloat} onPointerUp={finishMove}
              onPointerCancel={finishMove} onLostPointerCapture={finishMove} onKeyDown={moveFloatWithKeyboard}>
              <span aria-hidden="true">⠿</span> Move
            </button>}
          {showTitle && <strong>{title}</strong>}
          <div className="conversation-dock__actions">{headerActions}
            <details ref={menu} className="conversation-dock__menu" aria-label="Conversation options" onToggle={event => setMenuOpen(event.currentTarget.open)}>
              <summary aria-label="Conversation options" title="Conversation options" data-focus-label="Conversation options" onClick={event => { event.preventDefault(); if (menu.current) { menu.current.open = !menu.current.open; setMenuOpen(menu.current.open); } }}><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><circle cx="5" cy="12" r="1.6" fill="currentColor"/><circle cx="12" cy="12" r="1.6" fill="currentColor"/><circle cx="19" cy="12" r="1.6" fill="currentColor"/></svg></summary>
              <div hidden={!menuOpen}>
                <div role="group" aria-label="Conversation placement" className="conversation-dock__placement">
                  {(["side", "bottom", "float"] as const).map(value => <button key={value} type="button"
                    aria-pressed={placement === value} onClick={() => setPlacement(value)}>
                    {value === "side" ? "Side" : value === "bottom" ? "Bottom" : "Float"}</button>)}
                </div>
                {narrowWorkspace && placement === "side" && <p>Side placement uses Bottom at this width.</p>}
                {hasContext && <button type="button" aria-expanded={contextOpen} aria-controls={`${id}-context`}
                  onClick={() => { dismissOptions(contextOpen); changeExpanded(true); setContextVisited(true); setContextOpen(!contextOpen); }}>
                  {contextOpen ? "Hide" : "Show"} {contextLabel}
                </button>}
                {menuActions}
              </div>
            </details>
          </div>
          {fullscreenEnabled && expanded && <button ref={fullscreenButton} className="conversation-dock__icon-button" type="button" title={fullscreen ? "Restore dock" : "Fullscreen"} aria-label={fullscreen ? "Restore conversation dock" : "Expand conversation fullscreen"} aria-pressed={fullscreen} onClick={toggleFullscreen}>
            <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d={fullscreen ? "M3 8h5V3M21 8h-5V3M8 21v-5H3M16 21v-5h5" : "M8 3H3v5M16 3h5v5M3 16v5h5M21 16v5h-5"} fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" /></svg>
          </button>}
          <button ref={dockToggle} type="button" aria-label={expanded ? collapseMode === "launcher" ? "Close conversation" : "Collapse" : "Open chat"} title={expanded ? collapseMode === "launcher" ? "Close conversation" : "Collapse" : "Open chat"} className={`conversation-dock__toggle${expanded ? " conversation-dock__icon-button" : ""}`} aria-expanded={expanded}
            aria-controls={`${id}-messages`} onClick={() => changeExpanded(!expanded)}>
            {expanded ? <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d={collapseMode === "launcher" ? "M6 6l12 12M18 6 6 18" : "m6 9 6 6 6-6"} fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" /></svg> : "Open chat"}
          </button>
        </header>
        <div ref={contextPanel} role="group" aria-label={contextLabel} tabIndex={-1} id={`${id}-context`} className="conversation-dock__context" hidden={!contextOpen}>{contextVisited ? contextDetails : null}</div>
        <div ref={messageRegion} id={`${id}-messages`} className="conversation-dock__messages" role="log"
          aria-label={`${title} messages`} hidden={!expanded}
          onScroll={() => { if (expanded) scrollPosition.current = messageRegion.current?.scrollTop ?? 0; }}>{messages}</div>
        {collapsedPreview !== undefined && <div className="conversation-dock__preview" hidden={expanded}>{collapsedPreview}</div>}
        <div ref={composerRegion} className="conversation-dock__composer">{composer}</div>
      </section>
      {collapseMode === "launcher" && <div ref={launcherRegion} className="conversation-dock__launcher" hidden={expanded || launcher===false} onClickCapture={() => changeExpanded(true)}>{launcher ?? <button type="button" aria-label="Open conversation" aria-expanded={expanded} aria-controls={`${id}-conversation`} onClick={() => changeExpanded(true)}>Conversation</button>}</div>}
    </div>
  );
}
