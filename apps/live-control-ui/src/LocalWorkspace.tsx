import { guestBuildActive } from "./guestWorld/guestBuildSession";
import {SavedStatblockProvider} from './statblocks/SavedStatblockSession';
import { DocumentReferenceSurfaceHost } from './documentReference/DocumentReferenceSurfaceHost';
import type { ComponentType, ReactNode } from "react";
import type { GraphProjectionReuse } from "./nativeGraphDemo/managedNativeGraphApi";
import { WarmWorldGraphProvider } from "./WarmWorldGraphProvider";
import { useHostedAuthStatus } from "./auth/HostedAuthGate";
import type { AppRouteKey } from "./chrome/appChromeConfig";
import { WorldDraftHandoffProvider } from "./agentInteraction/conversationComposerDrafts";
import { WorldConversationDock } from "./agentInteraction/WorldConversationDock";
import { ConversationWorldAccess } from "./agentInteraction/ConversationWorldAccess";
import { useSelectedWorld } from "./selectedWorld/SelectedWorldContext";
import { AgentInteractionProvider } from "./agentInteraction/AgentInteractionProvider";
import { RegisteredWorldConversation, useWorldAgentConversationState, WorldAgentConversation, WorldAgentConversationProvider } from "./agentInteraction/WorldAgentConversation";
import { AskPluginSlotProvider } from "./agentInteraction/AskPluginSlot";
import { AgentInteractionChrome } from "./agentInteraction/AgentInteractionChrome";
import { LegacyProjectionHostAdapter } from "./planSurface/projection/LegacyProjectionHostAdapter";
import { PeekRegionProvider } from "./surfaceInteraction/peekHost";
import { SurfaceContextProvider } from "./surfaceInteraction/contextHost";

import type { WorkspaceBinding } from "./agentInteraction/WorldConversationSession";

type WorkspaceProps = {
  workspace?: WorkspaceBinding;
  route: AppRouteKey;
  pageAdmitted: boolean;
  projectionReuse?: GraphProjectionReuse;
  children: ReactNode;
};

function placement(route:AppRouteKey,pageAdmitted:boolean,workspace?:WorkspaceBinding) {
  const origin = route === "plan" || route === "play" || route === "build" ? route : undefined;
  return {
    surface:pageAdmitted && origin ? origin : "other",
    workspaceRoute:route,
    workspace:pageAdmitted && !origin ? workspace : undefined,
    pendingRoute:pageAdmitted ? undefined : origin,
  } as const;
}

// Mounted above page selection. Changing pages only changes the optional binding.
export function WorldConversationHost({route,pageAdmitted,children,workspace}:WorkspaceProps) {
  const auth=useHostedAuthStatus();
  const mode=guestBuildActive() ? null : auth.status==="local_operator" ? "local_operator"
    : auth.status==="authenticated" && auth.subject ? "hosted" : null;
  const scope=JSON.stringify([auth.status,auth.subject,mode]);
  return <ConversationWorldAccess key={scope} route={route} mode={mode}>
    {(worldId,access,discovering,startDiscovery)=><WorldAgentConversationProvider worldId={worldId}>
      <WorldDraftHandoffProvider world={worldId}>
        <WorldConversationDock reader={children} onOpen={startDiscovery} available={discovering || (!!worldId && mode!==null)}>
          {access}
          <RegisteredWorldConversation {...placement(route,pageAdmitted,workspace)} worldId={worldId}/>
        </WorldConversationDock>
      </WorldDraftHandoffProvider>
    </WorldAgentConversationProvider>}
  </ConversationWorldAccess>;
}

function PageRegistration({worldId,children}:{worldId:string|null;children:ReactNode}) {
  const inherited=useWorldAgentConversationState();
  if (inherited) return children;
  return <WorldAgentConversationProvider worldId={worldId}>{children}</WorldAgentConversationProvider>;
}

export function LocalWorkspace(props:WorkspaceProps) {
  return <WorldWorkspaceLayout {...props} Conversation={guestBuildActive() ? WorldAgentConversation : undefined}/>;
}

// The World shell owns this single slot across route and page admission changes.
export function WorldWorkspaceLayout({route,workspace,pageAdmitted,projectionReuse,children,Conversation}:WorkspaceProps & {
  Conversation?:ComponentType<{workspaceRoute?:AppRouteKey;workspace?:WorkspaceBinding;surface:"build"|"plan"|"play"|"other";pendingRoute?:"build"|"plan"|"play";worldId:string|null;worldName?:string}>;
}) {
  const hosted = useWorldAgentConversationState();
  const selectedWorld = useSelectedWorld();
  const guestBuild = guestBuildActive();
  const buddyAvailable = !guestBuild || (import.meta.env.VITE_HOSTED_GUEST_BUDDY === "1" && (route !== "play" || import.meta.env.VITE_HOSTED_GUEST_PLAY_BUDDY === "1")
    && (route !== "build" || import.meta.env.VITE_HOSTED_GUEST_BUILD_BUDDY === "1"));
  const auth = useHostedAuthStatus();
  const worldId = selectedWorld.kind === "managed" ? selectedWorld.worldId : null;
  const graphStatus = selectedWorld.kind === "managed" ? selectedWorld.graphStatus : undefined;
  const warmGraph = route !== "players" && route !== "combat" && route !== "statblock"
    && (graphStatus === undefined || graphStatus === "active");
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
                  <WarmWorldGraphProvider key={JSON.stringify([graphOwner, worldId])} worldId={graphWorldId} projectionReuse={projectionReuse} warmOnEntry={warmGraph}>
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
