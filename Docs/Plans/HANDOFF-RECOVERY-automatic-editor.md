# Continue an eligible failed Build request in the active editor

REVIEW HOLD at `bb3f694e345c77fd027f443ace95e13a9bfa0e35`; the user's recovery-through-production objective remains active. Branch
`codex/recovery-automatic-editor` is stacked on #5307 at exact head
`646264439f56be8b311dca96b5b6e621fa7a0c53`, after #5274 and #5282. Merge
and rebase in that order, repeating exact-head checks. This owner uses the
existing checkout serially with the parent lanes; the serving port is separate.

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
Rebase this editor PR onto that reviewed parent and repeat mounted cross-tab,
crash/reload and scope-away/scope-back tests. Do not merge or deploy this draft
until the shared owner protocol and older-tab behavior are qualified. The
server's root budget is not a substitute for preserving exact client envelopes.
