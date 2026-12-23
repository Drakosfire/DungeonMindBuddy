# Where Buddy makes the GM repeat work

Baseline `05c6cb363b0`. Scope covers the eight World actions in the
[action catalog](../../src/application_state/agent_conversation/surface_action_catalog.py)
and adjacent previews. These are baseline findings, not a list of shipped fixes.
Use the [decision](../Design/DESIGN-unified-world-conversation.md#reversible-work)
and the existing [Act, show and undo cases](../../evals/plan-authoring-benchmark.md#act-show-and-undo).
Preserve earlier grades. No new campaign or benchmark required.

## Reproduced without model calls

Feed ten numbered completed pairs with messages longer than 1,200 characters
to the two context builders. Both return pairs 8–10. Only the passage path
also cuts each message at 1,200 characters. An earlier correction disappears
even if the current request clearly authorizes a save.

* [Create](../../apps/live_control_server/services/conversation_document.py)
  also checks recap coordinates against the latest message. Selecting creation
  cannot overcome that check. Use GM details from the conversation, honor
  corrections, and show the editable assignment. The original failure trace
  alone does not establish which stage stopped. No observed invented destination
  was needed to reproduce the restriction.
* [Correct a passage](../../apps/live_control_server/services/direct_passage.py)
  uses [the short projection](../../src/application_state/agent_conversation/jev_retrieval_contract.py)
  for comparison and revision. Retain full instructions and exact source
  verification. Test an early correction and one at the end of a long message.
* [Graph creation](../../apps/live_control_server/services/conversation_graph_write.py)
  and creation with a link parse only current text. In the
  [parser](../../apps/live_control_server/services/pi_graph_connect.py),
  “Create a location named Lantern Vault.” succeeds but “Create a location
  named Hall of Salt and Glass.” fails. “Add her as an NPC.” cannot resolve
  a prior subject here. Separate name extraction from command counting.
  Graph connect already consults earlier GM messages for candidates. Keep
  exact endpoints, direction and atomic writes. Verify recovery before
  treating graph writes as reversible.

## Code findings to verify in Elderwyld

| Path | Risk and expected behavior |
| --- | --- |
| [Named edit](../../apps/live_control_server/services/conversation_document_edit.py) | Longer context depends on a previous save chain. Test an explicit existing page with instructions developed before any save. Preserve draft and revision checks. |
| [Undo](../../apps/live_control_server/services/conversation_document_undo.py) | Short argument context may diverge from the [saved target](../../src/application_state/agent_conversation/document_destination.py). Test intervening discussion. Never fall back to an older edit after Undo. |
| [Title collisions](../../src/application_state/agent_conversation/document_creation.py) | Distinguish an editable duplicate title from a duplicate recap for the same session. For explicit new pages prefer a visible unique title and Undo. Never overwrite on title match. [Recap metadata](../../apps/live-control-ui/src/buildSurface/BuildRecapConfiguration.tsx) has separate controls. |
| [Prepare combat](../../apps/live_control_server/services/conversation_roster_action.py) | Sheet choices retain a target. Check whether a corrected count survives a missing-lineup question. Preserve manual edits and keep Play separate. |
| [Build and Adventure suggestions](../../apps/live_control_server/services/conversation_placement.py) | Placement uses the short projection. Inspect arguments separately from final prose. Honor explicit preview and protect unsaved layout. |
| [Variant save](../../apps/live_control_server/services/conversation_variant_save.py) and previews | Check the extra confirmation against actual recovery support. Measure rejected harmless previews separately from unauthorized writes before changing thresholds. |

## Cap inventory and proof burden

* The [50-turn lineage constant](../../src/application_state/agent_conversation/offer_lineage.py)
  reaches [repository reads](../../src/application_state/agent_conversation/repository.py),
  [dialogue projection](../../src/application_state/agent_conversation/dialogue_projection.py)
  and destination selection. Test a premise beyond the first page. Separate
  batch size from accessible history and retain exact prior receipt replay.
* Output settings include 1,024 in [action arguments](../../apps/live_control_server/services/action_arguments.py),
  4,000 in [plan proposals](../../apps/live_control_server/services/plan_document_edit_proposal.py)
  and 12,000 in [scene proposals](../../apps/live_control_server/services/play_scene_edit_proposal.py).
  These settings alone establish neither necessity nor an observed cutoff.
  Check the actual outgoing request, provider requirements and finish reason.
* For each path compare completion, wrong writes, extra turns, time to first
  prose and saved result, tokens and cost. Remove unsupported limits from
  fresh requests. Preserve historical evidence and reject incomplete writes.
  Test discussion, explicit save, ambiguity, preview, recovery and Undo
  against the same authorized material.

## Document follow-through

The default World opening now walks scoped history in chronological order
after fetching newest-first batches. Reference checks still run per batch.
Document actions use all admitted pairs. The mounted recap case verifies
52 preceding exchanges, including the first instruction, reach the creation
request. The previous-save test uses two-row batches to exercise paging,
a competing destination and Undo. These checks use controlled responses.
They do not establish live writing quality. Historical offer reconstruction,
separate routing formats and other specialist budgets remain distinct.
