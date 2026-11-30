# RETRIEVAL: Verify Rules offers against the producing ballot scope

Status: ACTIVE under #5188 following #5202. Base `feb0f842012e`, branch `codex/retrieval-rules-opening-scope` in the existing shared retrieval checkout. The write lease covers the Rules selected-offer owner and this handoff.

The ordinary mixed Plan test returned 503 on both #5202 and its parent. The first Plan ballot uses the request-admission scope, while later retrieval ballots use the resolved Graph and source pins. Validate the Rules offer against the scope of its exact settled producer. Continue to require the actual selected handle, protected request digest, request and attempt IDs, question, and current Rules authorization. Do not add a fallback search.

Verify the previously failing ordinary Plan mixed Graph and Rules case through delivery, reload and citation opening. Verify a Rules-only Plan control and ordinary Play mixed acquisition as compatibility controls. Use recorded provider fixture responses and a disposable App clone.
