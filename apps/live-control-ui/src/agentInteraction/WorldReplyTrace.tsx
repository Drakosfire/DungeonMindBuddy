import {useId, useState} from "react";
import type {AgentConversationTurnLifecycleV1} from "../api/types";
import {BuddyContextTraceLoader} from "../planSurface/components/BuddyContextTraceLoader";
import {BuddyInlineRetrieval} from "../planSurface/components/BuddyInlineRetrieval";
import {BuddyTurnInspection} from "../planSurface/components/BuddyTurnInspection";
import {ConversationReplyDetails} from "../planSurface/components/ConversationReplyDetails";

interface Props {
  worldId: string;
  conversationId: string;
  turnId: string;
  lifecycle: AgentConversationTurnLifecycleV1;
}

/** Inspect only the durable turn, independently of the current workspace and composer. */
export function WorldReplyTrace({lifecycle, ...binding}: Props) {
  const [open, setOpen] = useState(false);
  return <ConversationReplyDetails id={useId()} open={open} onOpenChange={setOpen}
    loaded initialTab={lifecycle === "completed" ? "evidence" : "timeline"}>
    {open && <BuddyTurnInspection {...binding} lifecycle={lifecycle}>
      <BuddyContextTraceLoader {...binding} enabled replyDetails omitEvidence/>
      <BuddyInlineRetrieval {...binding} evidence/>
    </BuddyTurnInspection>}
  </ConversationReplyDetails>;
}
