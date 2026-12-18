import {WorldPlanAgentAnswer} from "./WorldPlanAgentAnswer";

/** Separate alternatives stay readable without repeating a badge before every idea. */
export function AdventureIdeas({segments}: {segments: readonly {text: string}[]}) {
  return <section aria-label="Proposed ideas">
    <WorldPlanAgentAnswer className="adventure-ideas" conversationReply answer={segments.map(segment => segment.text).join("\n")}/>
  </section>;
}
