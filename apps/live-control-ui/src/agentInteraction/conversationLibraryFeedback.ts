import {LiveApiError} from "../api/liveApi";

const notices={
  list:"Buddy couldn’t load the conversation list.",
  read:"Buddy couldn’t open this conversation.",
  earlier:"Buddy couldn’t load earlier messages. The messages already here are still available.",
  name:"Buddy couldn’t load the saved name.",
  rename:"Buddy couldn’t confirm the name change. Your typed name is still here.",
  change:"Buddy couldn’t confirm this change. Refresh conversations to check the result, or retry the same action.",
  bulk:"Buddy couldn’t confirm all changes. Refresh conversations to check which changes took effect.",
  export:"Buddy couldn’t prepare the conversation download. You can retry the export.",
};

// A response body, exception or rejected payload can contain private text.
// Keep operation and status for diagnosis without copying those bytes.
export function libraryNotice(action:keyof typeof notices,reason:unknown) {
  const status=reason instanceof LiveApiError ? reason.status : undefined;
  console.warn("Conversation library operation failed",{action,status:typeof status==="number"?status:undefined});
  if (action==="change" && reason instanceof LiveApiError) {
    if (status===409) {
      // Existing APP conflict contract for a conversation with a live turn.
      if (reason.message==="This conversation has a reply in progress.") return "This conversation has a reply in progress.";
      return "The conversation changed. Refresh conversations before trying again.";
    }
    if (status===401 || status===403) return "Buddy couldn’t verify access to change this conversation.";
    if (status===404) return "This conversation is no longer available.";
    if (status===422) return "Buddy couldn’t apply this change.";
  }
  return notices[action];
}
