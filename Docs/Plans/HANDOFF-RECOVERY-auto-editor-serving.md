# Port bounded editor retry continuation to serving

ACTIVE under the operator's recovery-through-production objective. Branch
`codex/recovery-auto-editor-serving` is stacked on serving pending-slot lock
[#5338](https://github.com/Drakosfire/DungeonMindBuddy/pull/5338) at
`0e6c1e78ca627ed745241f57036186f8cfbb5fa3`, after #5332, #5330, #5293 and
#5321. Merge and rebase in that order; rebase this port on its actual serving
parent and repeat exact-head checks and review. Reconcile merged main #5311 and
its parents before delivery, then recheck the actual live image and schema.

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
