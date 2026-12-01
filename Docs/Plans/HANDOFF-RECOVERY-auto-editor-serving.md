# Port bounded editor retry continuation to serving

**ACTIVE serial serving editor.** Under the operator's recovery-through-production objective, `codex/recovery-auto-editor-serving` is rebased on serving lock #5338, merged at `b233285f58ade94e32645137ae64eabe7b724e93`. The accounting and admission migrations and the lock have not yet been deployed. Repeat focused checks and independent review; retain the old-tab qualification hold on merge and deployment. Main #5311 remains a draft held on that qualification; reconcile its final merged implementation before delivery. Recheck live image and schema.

Outcome: port the reviewed editor continuation for a just-submitted, proven
settled and unapplied Build failure. Obtain the host grant, recapture the active
page, preserve the exact request and use the existing retry admission. When the
user leaves, keep recoverable original bytes and a scoped continuation marker;
revalidate the page, conversation and server sequence before any continuation.
A changed or unknown effect, stale page, consumed budget, newer conversation,
missing lock or failed capture must not result in an automatic dispatch. A crash
after successor installation remains recoverable through existing exact-request
manual recovery; autonomous redispatch is not established by this slice.

Exclusive writes: this handoff; the automatic-grant API client and its tests;
the automatic Build recovery regions of `WorldPlanAgentConversation.tsx`; and
focused cases in `WorldAgentConversation.planPlay.integration.test.tsx`. Main
#5311 and serving #5338 own overlapping UI paths serially under this owner.
No server, schema, source retrieval, package or deployment config changes.

Verify mounted automatic success, refusal and bounded retry, navigation/reload,
newer work, stale page, exact request preservation, occupied slots, corruption,
storage errors, competing tabs and missing locks; run applicable TypeScript,
inspect the exact parent-to-head diff and obtain independent review. A qualified
old-tab rollout fence, actual mixed-version rollback, real browser/server and
signed-in production acceptance remain separate delivery evidence.
