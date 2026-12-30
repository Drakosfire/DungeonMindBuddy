import {useId, useState, useSyncExternalStore} from "react";
import type {AgentConversationTurnLifecycleV1} from "../api/types";
import {BuddyContextTraceLoader} from "../planSurface/components/BuddyContextTraceLoader";
import {BuddyInlineRetrieval} from "../planSurface/components/BuddyInlineRetrieval";
import {BuddyTurnInspection} from "../planSurface/components/BuddyTurnInspection";
import type {WorldReplyTiming} from "./worldReplyTiming";
import {ConversationReplyDetails, TraceDiagnostics} from "../planSurface/components/ConversationReplyDetails";

interface Props {
  worldId: string;
  conversationId: string;
  turnId: string;
  lifecycle: AgentConversationTurnLifecycleV1;
  timing?: WorldReplyTiming;
}

/** Inspect only the durable turn, independently of the current workspace and composer. */
export function WorldReplyTrace({lifecycle, timing, ...binding}: Props) {
  const [open, setOpen] = useState(false);
  return <ConversationReplyDetails id={useId()} open={open} onOpenChange={setOpen}
    loaded modal initialTab="diagnostics">
    {open && timing && <WorldTimingDetails timing={timing}/>}
    {open && <BuddyTurnInspection {...binding} lifecycle={lifecycle}>
      <BuddyContextTraceLoader {...binding} enabled replyDetails omitEvidence/>
      <BuddyInlineRetrieval {...binding} evidence/>
    </BuddyTurnInspection>}
  </ConversationReplyDetails>;
}

export function WorldTimingDetails({timing}: {timing:WorldReplyTiming}) {
  const elapsed = useSyncExternalStore(timing.subscribe, timing.snapshot);
  return <TraceDiagnostics>
      <details>
        <summary>Browser reply timing</summary>
        <p>Elapsed from Send in this tab. Render times measure the reply in the message viewport before paint.</p>
        <dl>{([
          ["submit", "Delivery started"],
          ["preview", "First streamed text received"],
          ["first", "First reply text rendered"],
          ["completed", "Saved reply confirmed"],
          ["saved", "Saved reply rendered"],
        ] as const).map(([phase, label]) =>
          <div key={phase}><dt>{label}</dt><dd>{elapsed[phase] !== undefined
            ? elapsed[phase].toFixed(1) + " ms" : "Unobserved"}</dd></div>)}</dl>
      </details>
    </TraceDiagnostics>;
}
