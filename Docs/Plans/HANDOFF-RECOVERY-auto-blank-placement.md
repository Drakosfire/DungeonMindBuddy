# Recovery: automatically write a fresh blank page

**BLOCKED design; no implementation lease, merge, or activation.** The user
authorized writing on the current blank page without another placement choice
or insertion action. This is the serial successor to #5253 and #5249, in that
order. Design reference: #5253 `1932538e1834d479b63bc7e043063d3646fd682a`,
#5249 `9d4a53a59683f91ab5db1518bb7ada6417d1a8bd`. Those are review references,
not the future implementation base. Re-anchor on the actual qualified serving
revision after both predecessors land. Their serving-parent and publisher gates
remain open. #5249 currently owns the compose and bridge paths, so this design
does not transfer or claim those paths. Recheck open PRs, exact leases and
runtime ownership before authorizing a bounded successor.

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

The editor normally autosaves authored changes. The existing proposal `keep`
path goes further: it prepares the receipt, applies to the editor, explicitly
saves and verifies the committed page, then confirms the receipt. Reusing it
automatically would therefore save immediately, with implications for Undo and
intervening edits. Prove those semantics are appropriate for this user action
and do not overwrite newer work before adopting that path. A draft-only design
must instead provide a truthful recoverable state; it must not confirm a saved
receipt while only an unsaved editor mutation exists. Do not introduce a
parallel mutation authority or treat a component effect as an exactly-once
mechanism.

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
