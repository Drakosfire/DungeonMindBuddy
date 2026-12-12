import "./AgentInteractionChrome.css";
import { useConversationPlacement } from "../ui/conversationPlacement";
import { agentSurfaceLabel, surfaceContextSubtitle } from "./surfaceContextDisplay";
import { useAskPluginSlot, useOwnedAskHostRef } from "./AskPluginSlot";
import { createPortal } from "react-dom";
import { useAgentInteraction } from "./useAgentInteraction";
import dungeonBuddyAgentImage from "../assets/dungeonbuddy-agent-launcher.webp";
import { useEffect, useLayoutEffect, useRef, useState } from "react";

/** Document workspaces own the dock. Chrome supplies their launcher and hosts Run and Index. */
export function AgentInteractionChrome() {
  const { paneState, setPaneOpen, activeThread, activeSurfaceContext } = useAgentInteraction();
  const { askPluginPresent, layoutOwner, launcherHost, launcherFocus } = useAskPluginSlot();
  const setHostElement = useOwnedAskHostRef();
  const workspaceOwned = layoutOwner === "plan-workspace";
  const open = paneState.isOpen;
  const threadTitle = activeThread?.title?.trim() || "New thread";
  const surfaceId = activeSurfaceContext?.surfaceId ?? null;
  const surfaceLabel = agentSurfaceLabel(surfaceId);
  const surfaceSubtitle = surfaceContextSubtitle(activeSurfaceContext);
  const isPlay = surfaceId === "play" || surfaceId === "build";
  const exactPlay = surfaceId === "play";
  const launcherButton = useRef<HTMLButtonElement>(null);
  const previousOpenSurface = useRef<typeof surfaceId>(null);
  useLayoutEffect(() => {
    if (!open && isPlay && previousOpenSurface.current === surfaceId) {
      launcherButton.current?.focus({preventScroll: true});
    }
    previousOpenSurface.current = open ? surfaceId : null;
    if (!open || launcherFocus.current !== surfaceId) launcherFocus.current = null;
  }, [open, isPlay, surfaceId, launcherFocus]);
  const [placement] = useConversationPlacement();
  const [narrowPlay, setNarrowPlay] = useState(() => typeof window.matchMedia === "function" && window.matchMedia("(max-width: 42rem)").matches);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const query = window.matchMedia("(max-width: 42rem)");
    const sync = () => setNarrowPlay(query.matches);
    sync(); query.addEventListener?.("change", sync);
    return () => query.removeEventListener?.("change", sync);
  }, []);
  const effectivePlayLayout = narrowPlay && placement === "side" ? "bottom" : placement;

  const launcher = (
    <div className="plan-agent-bar agent-interaction-bar" data-testid="agent-interaction-bar">
      <button
        ref={launcherButton}
        type="button"
        onClick={() => {
          if (surfaceId === "play" || surfaceId === "build") launcherFocus.current = surfaceId;
          setPaneOpen(true);
        }}
        aria-expanded={open}
        aria-label="Open"
        title={[
          "Ask DungeonBuddy",
          surfaceLabel,
          threadTitle,
          surfaceSubtitle ?? "Graph-grounded ask ready",
        ].filter(Boolean).join(" · ")}
        data-testid="agent-interaction-open" data-guided-control={open ? undefined : "memory"}
      >
        <img src={dungeonBuddyAgentImage} alt="" aria-hidden="true" />
      </button>
    </div>
  );

  // A document workspace owns an available conversation dock even before a
  // saved object is ready for agent execution. Readiness stays with the composer.
  if (workspaceOwned) return launcherHost ? createPortal(launcher, launcherHost) : null;
  if (!askPluginPresent || surfaceId === "plan") return null;

  return (
    <section
      className={`plan-agent-shell agent-interaction-shell${isPlay ? " agent-interaction-shell--play" : ""}${open ? " open" : ""}`}
      aria-label="DungeonBuddy agent"
      data-testid="agent-interaction-chrome"
      data-surface-id={surfaceId ?? "none"}
      data-play-layout={exactPlay ? effectivePlayLayout : undefined}
    >
      {open ? (
        <>
          {!isPlay && (
            <button type="button" className="agent-interaction-exit" onClick={() => setPaneOpen(false)} aria-label="Close chat">
              Close
            </button>
          )}
          <div className="agent-interaction-ask-host" data-testid="agent-interaction-ask-host" ref={setHostElement} />
        </>
      ) : launcher}
    </section>
  );
}
