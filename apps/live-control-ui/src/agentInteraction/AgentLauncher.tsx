import type {Ref} from "react";
import dungeonBuddyAgentImage from "../assets/dungeonbuddy-agent-launcher.webp";
import "./AgentInteractionChrome.css";

export function AgentLauncher({buttonRef,open,title,label,onOpen}:{
  buttonRef?:Ref<HTMLButtonElement>;open:boolean;title:string;label:string;onOpen:()=>void;
}) {
  return <div className="plan-agent-bar agent-interaction-bar" data-testid="agent-interaction-bar">
    <button ref={buttonRef} type="button" onClick={onOpen} aria-expanded={open}
      aria-label={label} title={title} data-testid="agent-interaction-open" data-guided-control={open ? undefined : "memory"}>
      <img src={dungeonBuddyAgentImage} alt="" aria-hidden="true" />
    </button>
  </div>;
}
