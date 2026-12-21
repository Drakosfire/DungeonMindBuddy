import type {ActiveConversationMessages} from "../api/conversationLibraryApi";
import type {ConversationDraftScope} from "../api/conversationDraftApi";
import {ConversationDraftEditor, ConversationVariantApproval, type DraftEdits, type VariantPagePlacement} from "./ConversationDraftEditor";

type SavedMessage = ActiveConversationMessages["messages"][number];
export type DraftReview = Pick<SavedMessage,"conversation_draft_count"|"conversation_draft_available"|"variant_approval_requested"> & {
  documentId?:string|null;
};

export function WorldDraftReview({scope,review,placement,onDraft,edits}:{
  edits:DraftEdits;
  scope:ConversationDraftScope;
  review:DraftReview;
  placement?:VariantPagePlacement;
  onDraft:(key:string,active:boolean)=>void;
}) {
  if (review.conversation_draft_count) {
    return <div className="world-chat-drafts">
      {Array.from({length:review.conversation_draft_count},(_,index)=>
        <ConversationDraftEditor edits={edits} key={index} scope={{...scope,draftNumber:index+1}} onDraft={onDraft}/>)}
    </div>;
  }
  const original=review.documentId && placement?.documentId===review.documentId ? placement : undefined;
  return <>
    {review.conversation_draft_available &&
      <ConversationDraftEditor scope={scope} placement={original} onDraft={onDraft}/>}
    {review.variant_approval_requested &&
      <ConversationVariantApproval scope={scope} placement={original} onDraft={onDraft}/>}
  </>;
}
