# Continue an eligible failed Build request in the active editor

**ACTIVE serial editor slice based on merged main.** The user's recovery-through-production objective remains active. Branch `codex/recovery-automatic-editor` is rebased on #5316's main merge `861413ca40fbba80a0568152798ae5d4abf7531f`, following #5307, #5274 and #5282. Repeat exact-head focused verification and independent review. The existing older-tab qualification hold below remains in force. This owner uses the existing checkout serially; the serving port is separate.

Ordinary outcome: while the original Build page and conversation remain active,
a just-submitted request that history proves failed can receive one server-granted
automatic retry using a freshly captured editor capability, without a Retry click.
The saved-request sender and its exact-receipt recovery remain authoritative.
Do not autonomously resend an unknown outcome, a historical unrelated failure,
reviewed or selected-passage/image work, a changed page or conversation, or a
request whose server grant is refused. Avoid loops across retries and reloads;
the server's root-scoped allowance is the durable bound. Preserve the original
request, page and authored references and never reuse its action key.

Write scope: this handoff; the automatic-grant client in
`apps/live-control-ui/src/api/conversationRetryApi.ts` and its focused tests;
the pending Build history reconciliation, fresh capture, and retry dispatch
regions in `WorldPlanAgentConversation.tsx`; and focused cases in its existing
Plan/Play integration test. No server, source retrieval, unrelated shared UI,
package, schema, or deployment configuration changes. Preserve #5282's manual
retry behavior and #5293's separately based serving work when porting.

Verify the actual mounted editor path, including first success without a click,
no duplicate after repeated history refresh/reload, grant refusal and expiry,
unknown effect, stale page/World/conversation and unmount, exact request replay,
manual retry compatibility, stored user drafts/references and no unsolicited
write. Run UI type checks and focused tests; inspect the exact parent-to-head
diff and obtain independent review. This slice does not establish earlier-session
retrieval quality, real-provider success or production deployment.

## Cross-tab checkpoint

Independent review found automatic-only locking insufficient: manual Build and
Play writes and pending-slot removals do not take that lock and can overwrite or
delete another tab's exact recovery envelope. Split out shared coordination for
all mutations of the World pending slot, serially owned and based on #5307.
This editor draft is rebased on that reviewed parent and uses its shared lock
for the final exact-envelope replacement, in addition to an automatic-only lock
for orchestration. Repeat mounted cross-tab, crash/reload and scope-away/scope-back
tests. Do not merge or deploy until older-tab behavior is qualified. The
server's root budget is not a substitute for preserving exact client envelopes.

## Return-to-page liveness finding

The mounted `surface-return` case fails: after the user leaves Build while a
grant is pending, the other surface reconciles the terminal original and clears
its pending envelope, so returning to Build cannot restage recovery. Do not mask
the test or claim that this draft recovers across navigation. Design a durable
continuation that preserves the exact original without monopolizing the shared
World slot while the user is on another surface; it must coordinate with the
shared lock, allow unrelated work, and resume only after current scope, no-effect
and grant checks. Repeat cross-tab, reload and return-to-page tests afterward.

## Durable navigation handoff

The same editor slice owns an indivisible durable continuation needed to close
the observed return-to-page gap. Under #5316's World lock, copy the exact failed
request to the existing retained-request location and write an explicitly scoped
automatic-continuation marker before releasing the shared pending slot. This lets
other surface work proceed. A return to the original Build page reopens the exact
failed turn and current active conversation, validates the retained bytes and
server eligibility, then obtains a grant and fresh editor capture. Under the
same World lock, install the successor only if the pending slot remains empty and
the continuation and retained bytes still match; retire the marker only after
the successor is durable. The immutable kept copy remains available for manual
recovery. A changed conversation, missing or malformed marker, stale source,
unknown effect, occupied slot or revoked authority must not dispatch.

This adds only a browser-local recovery marker to the existing editor scope; it
is coupled to the requested reload/navigation behavior and must be reviewed with
the editor change. Test crashes/reloads at the copy, marker, slot-release and
successor-install boundaries; unrelated work while away; concurrent tabs; and
return without relying on an unverified history row.

## Sequence-fence checkpoint

Independent review of `637704f3f94485adfc7f4f799c30c26c8ff730ae` found a
same-conversation race: new work can commit while the deferred turn or grant
is being read. Client-side sequence rechecks narrow the window but cannot close
it. The server admission owner in #5307 must reject an automatic grant if any
later turn exists, under its existing conversation lock; rebase #5316 and this
draft after that change. The deferred scan must also skip superseded markers
rather than letting the first marker starve later eligible work, and surface
corrupt markers without deleting the retained bytes. Retest the actual admission
race, marker ordering, navigation, and cross-tab paths after the parent changes.

## Current review and limits

The navigation handoff, sequence-fenced parent and marker scan received
independent source approval at `4e2fc2093ddc08d1a9e23f39c1c364b510e9a4ed`.
The previously failing return-to-page case now passes. Retained marker writes
are ordered and recoverable, not a crash-atomic multi-key transaction. A crash
after successor installation leaves the exact pending request for the existing
recovery flow; automatic redispatch is not yet proven. Old-tab compatibility,
actual browser/server integration, source selection and production remain open.
