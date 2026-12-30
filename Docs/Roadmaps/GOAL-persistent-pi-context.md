# Persistent Pi context and multi-turn intent

**Deliver B — Persistent Pi context.** Restore Pi's native messages, including authorized tool calls and their observations, across Sends. A GM should be able to choose the second idea, save it, say “add these to that outline,” and build a playable Adventure after a reload without restating the work.

## Implementation

1. Trace production from the submitted message through Domain, Action, Pi, tool results and final answer. Identify exactly which prior messages and artifact identities each consumer actually receives. Preserve the existing Domain → Action routing and model policy for the first comparison.
2. Persist the ordered user and assistant messages, typed calls and matching results needed to resume the same Pi session. Retain call IDs, source and revision provenance, document and scene targets, pending clarifications, denials and committed outcomes. Use Buddy's durable conversation identity. Prove restoration after app restart, surface switch and reload without depending on a warm worker.
3. Reauthorize the current principal and World on every Send. Keep stale results historical, refresh only when needed and exclude revoked material. Treat observations as data. Never replay a write by restoring its record. Preserve corrections and distinguish proposed ideas, saved preparations and played facts. New, switched and deleted conversations must remain isolated.
4. Prove the next inference actually received the authorized call/result pairs once. Cover follow-up, changed revisions, Undo, interrupted writes and duplicate delivery. Make the differences visible in Copy trace and Trace Explorer. Avoid arbitrary history limits. Keep session restoration separate from new tools, planning, routing changes and retrieval tuning.

## Compare against production

Freeze the current serving revision, snapshot, cases, providers, parameters and grading rules. Use matched isolated Elderwyld copies. Reuse the existing Quick test, then the nine-family harness with sequential turns inside each conversation. Preserve divergent answers and grade actual trajectories independently. Include the existing [Festival of Renewal journey](../../evals/families/festival-renewal-v1.md) in GM Workflow, reported separately from Old Mill. Preserve the original interrupted run. Run both arms from clean copies for a new comparison.

- Report paired gains, losses, creative decisions kept, complete conversations, corrections respected, first failed dependency, reopened artifacts and unwanted effects. Separate missing capability, wrong routing, missing context, unused evidence and transport failure.
- Count repeated retrieval per follow-up and per conversation. Match operation, source, revision and evidence span. Report redundant reads separately from new evidence, permission checks and necessary refreshes. Show the actual context reused.
- Report median and p95 first prose and completion, time to usable artifact, total wall time, calls, tokens and estimated cost per turn and completed workflow. Keep missing usage and interrupted attempts visible.
- Require a demonstrated multi-turn benefit and inspect regressions before release. Block cross-World leakage, unauthorized reuse, duplicated actions and false save claims. If the benefit is absent, publish the hold. If accepted, ship with forward recovery, verify signed-in continuity after reload and publish the comparison and private trace paths.
