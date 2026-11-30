# Recovery: start writing on an empty current page

**ACTIVE, serial, one bounded implementation slice.** The user authorized the
general recovery objective through production and clarified that a blank active
page is a usable writing destination without another placement question. This
lane is `codex/recovery-blank-page-serving`, based on observed serving source
`ebf542fa23a71a537d7c3b8b45fba56302669722`, in the current isolated checkout.
Recheck the actual serving parent and active leases before integration or release.
The reader-only clarification draft #5245 is held with its lease released.

## Outcome and boundary

On ordinary Build Send from an editable truly empty page, a request to write on
that page can use the existing captured insertion, source acquisition, proposal
and editor owners without asking the author to choose a location. Preserve the
normal user-visible review and Save behavior unless the authorized product
contract explicitly changes it. Explicit discussion remains discussion; a
nonempty, structured, stale, read-only, foreign, or changed page must not gain
empty-page authority. Do not make a corpus-specific or utterance-specific rule.
The failed turn's private retained snapshot contains one whitespace character;
its write capability was absent. Capture eligibility rejects a root empty
paragraph and the prose catalog has no passage to select on a blank page.

## Ownership and sequence

Own the non-image empty-page eligibility and capture transport in
`apps/live-control-ui/src/buildSurface/buildComposeBridge.ts` and
`apps/live-control-ui/src/planSurface/components/BuildComposeProposal.tsx`,
their focused tests, the relevant action catalog and benchmark coverage, and this
handoff. Image operations and the shared conversation controller remain outside
the lease. Current #3867's latest pinned continuation leases only its handoff
and `evals/inline_prose_targeting/**`; its prior isolated prose work is reference
material, not a dependency. #5241 owns source-append persistence. Recheck active
PRs and splits before any additional path is touched. If the change needs a new
durable wire, server behavior, another capability or shared controller edit,
checkpoint its ownership and compatibility before expanding the assignment.

Use the existing snapshot-bound insertion capability only if the real editor
and server contracts prove it safe for an actually empty page; do not forge a
selection or invent a paragraph. Test ordinary Send through the actual bridge,
server decision and proposal receiver, including blank/whitespace controls,
discussion, populated and unsupported pages, concurrent edits, and wrong or
read-only contexts. Prove source-backed generation, review/apply, Save and cold
reopen through the owning workflow using disposable state; distinguish model
routing evidence from scripted controls. Audit prompt context, replay and old
reader compatibility. Collect focused exact-head checks, independent review,
required hosted checks, compatible rollback, and signed-in production evidence.
One serial PR is intended; no unmerged parent is assumed. If the exact serving
parent changes, reconcile it before delivery. This slice is not completion of
the broader recovery-loop goal.

## Initial component evidence

On the initial uncommitted implementation, five selected Vitest cases passed
(114 filtered): the real editor capture/insertion and its stale, populated,
structured and read-only controls; empty capture transport and discussion; and
three existing contextual Send controls. The run used Node 24.22.3 and a
dependency tree with a matching package-lock, linked into a temporary local
node_modules directory and removed afterward. A first attempt failed before
test collection because Vite tried to write through a read-only shared
dependency link; the successful run used local temporary Vite state. These are
component results, not exact-head, Node 22, ordinary HTTP, model, persisted Save,
or deployment evidence. The empty capture uses the already supported captured
caret wire, not a new paragraph catalog or durable schema.

An isolated Python 3.13.12 schema probe with the locked Core `85d8835`,
WorldKeeper `1eeb283` and GenerationEngine `bd4abcd` source pins accepted a
one-newline draft through both `BuildWriteCapability` and the existing
`BuildDocumentProposalRequest`, preserving the captured caret. The disposable
source export was removed. A prior attempt using an older installed Core failed
to import `AssertionV2`; it is not counted as evidence. Schema validation does
not prove the ordinary route, model decision, persistence, or application.
