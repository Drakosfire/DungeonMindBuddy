import type {ReactNode} from "react";
import {useHostedAuthStatus} from "../auth/HostedAuthGate";
import type {AppRouteKey} from "../chrome/appChromeConfig";
import {guestBuildActive} from "../guestWorld/guestBuildSession";
import {WorldDraftHandoffProvider} from "./conversationComposerDrafts";
import {ConversationWorldAccess} from "./ConversationWorldAccess";
import {RegisteredWorldConversation,WorldRegistrationProvider} from "./WorldAgentConversation";
import {WorldConversationDock} from "./WorldConversationDock";
import type {WorkspaceBinding} from "./WorldConversationSession";

export type ConversationHostProps = {
  workspace?: WorkspaceBinding;
  route: AppRouteKey;
  pageAdmitted: boolean;
  children: ReactNode;
};

export function placement(route:AppRouteKey,pageAdmitted:boolean,workspace?:WorkspaceBinding) {
  const origin = route === "plan" || route === "play" || route === "build" ? route : undefined;
  return {
    surface:pageAdmitted && origin ? origin : "other",
    workspaceRoute:route,
    workspace:pageAdmitted && !origin ? workspace : undefined,
    pendingRoute:pageAdmitted ? undefined : origin,
  } as const;
}

// Mounted above page selection. Changing pages only changes the optional binding.
export function WorldConversationHost({route,pageAdmitted,children,workspace}:ConversationHostProps) {
  const auth=useHostedAuthStatus();
  const mode=guestBuildActive() ? null : auth.status==="local_operator" ? "local_operator"
    : auth.status==="authenticated" && auth.subject ? "hosted" : null;
  const scope=JSON.stringify([auth.status,auth.subject,mode]);
  return <ConversationWorldAccess key={scope} route={route} mode={mode}>
    {(worldId,access,discovering,startDiscovery)=><WorldRegistrationProvider worldId={worldId}>
      <WorldDraftHandoffProvider world={worldId}>
        <WorldConversationDock reader={children} prep={route === "plan"} onOpen={discovering ? startDiscovery : undefined} available={discovering || (!!worldId && mode!==null)}>
          {access}
          <RegisteredWorldConversation {...placement(route,pageAdmitted,workspace)} worldId={worldId}/>
        </WorldConversationDock>
      </WorldDraftHandoffProvider>
    </WorldRegistrationProvider>}
  </ConversationWorldAccess>;
}
