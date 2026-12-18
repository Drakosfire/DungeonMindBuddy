import {WorldPlanAgentAnswer} from "./WorldPlanAgentAnswer";

/** Separate alternatives stay readable without repeating a badge before every idea. */
export function AdventureIdeas({segments}: {segments: readonly {text: string}[]}) {
  return <section aria-label="Proposed ideas">
    {segments.map((segment, index) => <WorldPlanAgentAnswer key={index} conversationReply answer={segment.text}/>)}
  </section>;
}
