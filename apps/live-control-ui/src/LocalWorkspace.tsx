import { guestBuildActive } from "./guestWorld/guestBuildSession";
import {SavedStatblockProvider} from './statblocks/SavedStatblockSession';
import { DocumentReferenceSurfaceHost } from './documentReference/DocumentReferenceSurfaceHost';
import type { ComponentType, ReactNode } from "react";
import { graphStartupTimingEnabled, warmGraphStartupForTiming } from "./nativeGraphDemo/graphStartupTiming";
import type { GraphProjectionReuse } from "./nativeGraphDemo/managedNativeGraphApi";
import { WarmWorldGraphProvider } from "./WarmWorldGraphProvider";
import { useHostedAuthStatus } from "./auth/HostedAuthGate";
import type { AppRouteKey } from "./chrome/appChromeConfig";
import { placement, type ConversationHostProps } from "./agentInteraction/WorldConversationHost";
import { useSelectedWorld } from "./selectedWorld/SelectedWorldContext";
import { AgentInteractionProvider } from "./agentInteraction/AgentInteractionProvider";
import { useWorldRegistrations, WorldAgentConversation, WorldAgentConversationProvider, WorldRegistrationProvider } from "./agentInteraction/WorldAgentConversation";
import { AskPluginSlotProvider } from "./agentInteraction/AskPluginSlot";
import { AgentInteractionChrome } from "./agentInteraction/AgentInteractionChrome";
import { LegacyProjectionHostAdapter } from "./planSurface/projection/LegacyProjectionHostAdapter";
import { PeekRegionProvider } from "./surfaceInteraction/peekHost";
import { SurfaceContextProvider } from "./surfaceInteraction/contextHost";

import type { WorkspaceBinding } from "./agentInteraction/WorldConversationSession";

type WorkspaceProps = ConversationHostProps & { projectionReuse?: GraphProjectionReuse };

function PageRegistration({worldId,children}:{worldId:string|null;children:ReactNode}) {
  const inherited=useWorldRegistrations();
  if (inherited) return children;
  const Provider = guestBuildActive() ? WorldAgentConversationProvider : WorldRegistrationProvider;
  return <Provider worldId={worldId}>{children}</Provider>;
}

export function LocalWorkspace(props:WorkspaceProps) {
  return <WorldWorkspaceLayout {...props} Conversation={guestBuildActive() ? WorldAgentConversation : undefined}/>;
}

// The World shell owns this single slot across route and page admission changes.
export function WorldWorkspaceLayout({route,workspace,pageAdmitted,projectionReuse,children,Conversation}:WorkspaceProps & {
  Conversation?:ComponentType<{workspaceRoute?:AppRouteKey;workspace?:WorkspaceBinding;surface:"build"|"plan"|"play"|"other";pendingRoute?:"build"|"plan"|"play";worldId:string|null;worldName?:string}>;
}) {
  const hosted = useWorldRegistrations();
  const selectedWorld = useSelectedWorld();
  const guestBuild = guestBuildActive();
  const buddyAvailable = !guestBuild || (import.meta.env.VITE_HOSTED_GUEST_BUDDY === "1" && (route !== "play" || import.meta.env.VITE_HOSTED_GUEST_PLAY_BUDDY === "1")
    && (route !== "build" || import.meta.env.VITE_HOSTED_GUEST_BUILD_BUDDY === "1"));
  const auth = useHostedAuthStatus();
  const worldId = selectedWorld.kind === "managed" ? selectedWorld.worldId : null;
  const graphStatus = selectedWorld.kind === "managed" ? selectedWorld.graphStatus : undefined;
  const graphReady = graphStatus === undefined || graphStatus === "active";
  // Start the read while the admitted Graph's renderer is still loading.
  const graphView = route === "graph" ? new URLSearchParams(window.location.search).get("view") : null;
  const directGraphRead = graphView === "sessions" || graphView === "connections";
  const warmGraph = graphReady && !directGraphRead && (graphStartupTimingEnabled
    ? warmGraphStartupForTiming && route !== "players" && route !== "combat" && route !== "statblock"
    : route === "graph" && pageAdmitted);
  const graphOwner = auth.status === "authenticated" ? auth.subject : auth.status;
  const graphWorldId = auth.status === "local_operator" || (auth.status === "authenticated" && auth.subject)
    ? worldId : null;
  return (
    <AgentInteractionProvider>
      <AskPluginSlotProvider>
        <PageRegistration key={selectedWorld.kind === "managed" ? selectedWorld.worldId : "legacy"}
          worldId={selectedWorld.kind === "managed" ? selectedWorld.worldId : null}>
          <SavedStatblockProvider worldId={selectedWorld.kind === 'managed' ? selectedWorld.worldId : null}>
            <SurfaceContextProvider>
              <PeekRegionProvider key={selectedWorld.kind === "managed" ? selectedWorld.worldId : "legacy"}>
                <DocumentReferenceSurfaceHost worldName={selectedWorld.kind === "managed" ? selectedWorld.name : undefined} accountIdentity={graphOwner} editorAccount={auth.status === "authenticated" ? auth.subject : auth.status === "local_operator" ? "local-operator" : null} worldId={selectedWorld.kind === "managed" ? selectedWorld.worldId : null} surface={pageAdmitted ? route : "pending"}>
                  <WarmWorldGraphProvider key={JSON.stringify([graphOwner, worldId])} worldId={graphWorldId} projectionReuse={projectionReuse} warmOnEntry={warmGraph} recoverInterruptedOverview={auth.status === "authenticated"}>
                    {children}
                  </WarmWorldGraphProvider>
                  {pageAdmitted ? <>
                    <LegacyProjectionHostAdapter />
                    {Conversation && buddyAvailable && !hosted && <AgentInteractionChrome />}
                  </> : null}
                  {Conversation && buddyAvailable && !hosted && <Conversation {...placement(route,pageAdmitted,workspace)}
                    worldId={selectedWorld.kind === "managed" ? selectedWorld.worldId : null}
                    worldName={selectedWorld.kind === "managed" ? selectedWorld.name : undefined} />}
                </DocumentReferenceSurfaceHost>
              </PeekRegionProvider>
            </SurfaceContextProvider>
          </SavedStatblockProvider>
        </PageRegistration>
      </AskPluginSlotProvider>
    </AgentInteractionProvider>
  );
}
