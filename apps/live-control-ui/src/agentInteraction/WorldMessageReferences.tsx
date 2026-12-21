import {deferredComponent} from "../ui/deferredComponent";
import type {WorldDraft} from "./conversationComposerDrafts";

export const MessageReferences = deferredComponent(
  async () => ({default:(await import("../surface/SurfaceGraphReferenceInput")).SurfaceGraphReferenceInput}),
  "message references", {reloadAfterLoadFailure:false,loadingFallback:()=>null,
    fallbackActions:props=>!props.readOnly && props.value.length
      ? <button type="button" onClick={()=>props.onChange([])}>Remove references</button> : null},
);

export function UnsentMessage({draft,world}:{draft:WorldDraft;world:string}) {
  if (typeof draft==="string") return <p>{draft}</p>;
  return <>
    <p>{draft.text}</p>
    <MessageReferences worldId={world} label="Unsent references" readOnly
      value={[...draft.references]} onChange={()=>{}}/>
  </>;
}
