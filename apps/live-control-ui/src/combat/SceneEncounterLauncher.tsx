import type { RefObject } from "react";

export function SceneEncounterLauncher({onOpen,disabled=false,buttonRef}:{onOpen:()=>void;disabled?:boolean;buttonRef?:RefObject<HTMLButtonElement|null>}){
 return <button ref={buttonRef} className="surface-context-action" type="button" disabled={disabled} onClick={onOpen}>Scene encounter</button>;
}
