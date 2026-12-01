# Recovery: automatically write a fresh blank page

**ACTIVE for serial release.** The writer prerequisite #5253 is live at
`1c30d78f68a64fad8bc45b3f659d9cefc8d50bd2`; blank-page capture #5249 is
live at `03d6bf9919fd892ecdc2f808c13f14d2a4510d45` via
[deployment run 146](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46556666729),
with staged/live receipts and public readiness/auth checks. This branch
incorporates that exact live parent and targets `codex/recovery-live-release`.
Its runtime and test code remains identical to independently reviewed and
tested `2be4f75497ad027e7676ba46709ac7d57e4738dc`; the integration changes
only predecessor and release handoffs. Recheck exact-head independent review,
applicable checks, actual live source, publisher tip and compatible rollback.
Use the bounded publisher configuration procedure and restore the prior value
after source verification without overwriting an observed intervening change.
After activation verify the ordinary signed-in Stafl request, citations, saved
page and reopen; retain the broader recovery-loop goal and full-reload gap.

**Earlier stack state (superseded by the serial release above).**
The user authorized starting writing on the current blank page without another
placement choice or insertion action. Parent #5253 is pinned at
`76e3eeb0b7ed231efd82a2eed73d3b087be6eaa2`; parent #5249 is pinned at
`df955c1644e48af599b928736cfac9eb1182f3a0`. The merge/rebase order is #5253,
#5249, then this successor, with each parent integrated and independently
requalified at the actual serving revision. The intervening serving-parent
and publisher gates remain open; the pending release decision is not approval.

Lane `codex/recovery-auto-blank-placement`, checkout
`/home/drakosfire/Projects/.codex/70b8/DungeonMindBuddy`. #5249 transferred
`BuildComposeProposal.tsx`, `BuildComposeProposal.test.tsx`, and
`BuildPageProposal.test.tsx`, `tests/test_native_build_work_view.py` and the
affected action/benchmark entry; this lane also owns `BuildPageProposal.tsx`,
the synthetic-only `apps/live-control-ui/tests/fixtures/autoCompletionWitness.ts`,
and this handoff. No shared conversation
controller, server schema, provider, retrieval or other lane's file is in scope.
The frontend verification lock is shared; use task-owned scratch and one
reused disposable App clone if the owning-boundary test requires it. Checked
concurrent #3824, #4474, #3816 and #5260 changed-file sets for these paths.
Recheck current leases before integrating; #5260 owns the shared Build harness.

This slice enables the fresh ordinary Send path with no extra placement or
insertion action and reuses the existing review, prepared receipt and saved
page owners. The normal editor already autosaves; this path explicitly saves
and verifies the resulting page. Current-send authority is in memory only:
recovery after a full reload remains a separate required successor and must not
be inferred from historical proposals. Within a mounted fresh attempt, an
uncertain prepared insertion must use the existing exact before/after recovery
owner, never a second generation or blind mutation. Page, permissions, user
edits and review state remain fenced. This does not complete the general
recovery-loop or signed-in delivery goal.

## Intended behavior and authority

An ordinary Send that asks Buddy to write on the current editable, genuinely
blank page can produce and place its own sourced text without another action.
Do not automatically place an earlier suggestion merely because it is the
latest visible proposal. A candidate authority must bind the fresh client turn
and generated action to the exact blank page, editor and draft basis, active
conversation and pointer, and the resulting durable proposal's origin and
action. Only an admitted writing result can use that authority. Discussion,
image actions, selections, structured or read-only pages, other pages and
historical proposals do not acquire it. Existing host-owned identity and
validation stay outside model-visible input.

The existing review owner already uses cross-tab locks, revision checks, a
prepared apply receipt and before/after inspection. Preserve those invariants
and recover unknown outcomes through their authoritative owner, without
regenerating text or repeating an uncertain mutation. A transient in-memory
send binding does not by itself authorize automatic replay after navigation or
reload. If automatic continuation must survive those events, first define and
verify durable, one-time intent with an owner and compatible historical reader;
otherwise retain the proposal for explicit recovery. A new durable schema or
shared turn controller is an ownership and scope checkpoint, not assumed work.

## Save and recovery decision

This action uses the existing `keep` path, which prepares a durable receipt,
applies the exact editor transaction, explicitly saves and verifies the page,
and then confirms. The owning test must prove its Undo, concurrent edit and
lost-acknowledgment behavior. Automatic action must require the fresh Send's
own captured blank authority and matching durable proposal origin, an unchanged
page and untouched initial review; never use the visible latest proposal alone.
A cached or previously edited review, missing coordination lock, stale page,
changed authority or ambiguous outcome is retained for safe review/recovery.
Do not mark an unsaved mutation applied, add a parallel mutation authority, or
use a React effect as the sole exactly-once guard. Across reload, preserve and
surface the existing durable review without auto-replaying based solely on an
untrusted historical record; an explicitly owned durable continuation contract
is required for a later successor.

## Required evidence and delivery

At the real owner boundaries test fresh Send through source-backed generation,
placement, persistence and reopen, plus empty and whitespace pages. Exercise
competing tabs and turns; edits, selection, permissions, sidecar, page or
conversation changes while awaiting; historical proposals; duplicate events
and remount; missing locks; failed or unknown prepare, apply, save and confirm;
before/after/changed recovery; navigation and reload; and Undo/redo. Show that
newer work is retained and that uncertainty cannot cause duplicate insertion.
Use a disposable App, focused locked UI verification and synthetic controls;
distinguish actual-provider and ordinary browser evidence from component seams.
Update the action and owning benchmark catalogs with the same implementation.
Require exact-head independent review, applicable hosted checks, compatible
rollback, and signed-in production verification of the user's Stafl workflow.
This successor alone does not complete the broader recovery-loop objective.

## Focused verification

The focused UI checks cover fresh automatic placement, local and previously
edited review preservation, one bounded recovery, Undo, authority changes,
and an equivalent history refresh while an earlier review lookup is pending.
The synthetic authenticated App checks cover blank and populated targets,
joined editor/HTTP save and reopen, competing blank-page saves with the losing
review retained, and a cited Unicode proposal whose real HTTP history digest
matches the frontend verifier. Ten selected App cases passed with ten existing
Pydantic serializer warnings. These scripted-provider and component results
do not establish real-provider or signed-in production behavior. A full reload
does not preserve automatic authority; the durable review remains available.
