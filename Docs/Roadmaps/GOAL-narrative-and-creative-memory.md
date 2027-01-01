# Phase 3 — Narrative and creative memory

**Give Buddy enough history to contribute an idea the GM might have forgotten, catch a contradiction without killing a joke and carry unfinished work into a new conversation.** A GM can close Buddy, return on another page days later and continue without reconstructing the last conversation. They can see what Buddy remembered, where it came from and change it.

Part of [Agent Intelligence](ROADMAP-agent-intelligence.md#creative-partnership). Keep [World Creative Direction](GOAL-world-creative-direction.md) under creator control. Stop after Phase 3. Autonomous routing, inferred personality profiles and the full one-shot belong to later work.

## 3A — Audit first and study persistent memory

Before choosing storage, a framework or new tools, publish a current-state diagram, source comparison and decision record. Pin serving and main revisions separately. Follow one real Elderwyld creative exchange from brainstorming through selection, correction, saving, reload and a new conversation. Use authorized private traces and isolated copies for writes. Include an ordinary lookup and a case where forgetting is correct.

1. Trace each Send from page and conversation identity through Domain → Action, Pi, Core, writer, effects, durable history and restoration. For every boundary, record the owner, identifiers, authority, lifetime, information retained, transformed or omitted, and what actually reached the next model. Test a cold worker. Distinguish same-thread continuation from intentional cross-thread recall.
2. Inspect the [worker](../../apps/pi-worker/main.ts), [dependencies](../../apps/pi-worker/package.json), [execution contract](../Design/DESIGN-pi-execution-ownership.md), [context compilation](../Design/DECISION-agent-context-compilation.md) and [earlier Pi objective](GOAL-persistent-pi-context.md). At d64d1760b71b, runAgentLoop starts with an empty messages array and supplied prompts. writerMessages projects prior text into dialogue_reference. Inspect those prompts and actual provider requests before concluding what is missing.
3. Inventory Core passages, claim identities, revisions, historical references, temporal filters and access checks. Follow Terra extraction through [narrative reading groups](../Guides/GUIDE-source-ingestion-and-evidence.md#narrative-reading-groups) and [their tests](../../tests/test_corpus_narrative.py). Trace the [owner-only narrative projection](../../src/graph_memory/extraction/corpus_reader/narrative_view.py) added by 552968394e0d. It links evidence without sending passage bodies. Verify how the agent could inspect an authorized passage. Identify which links and source versions are recoverable today. Record where a historical answer is unknowable.
4. Study the following implementations using primary documentation and pinned source. Reproduce a short adopt, reject, restart, correct and forget sequence where practical. Label code inspection, observed behavior and untested assumptions separately.

| System | Questions to answer |
| --- | --- |
| [Pi](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/session-format.md) | Which message, call/result, branch, compaction and restoration facilities exist in Buddy’s pinned agent core? Which require the coding agent, an extension or a host adapter? Can Buddy reuse them with its own durable store and permissions? |
| [Hermes Agent](https://hermesagent.com/docs/user-guide/features/memory) | How are durable facts selected, revised, deduplicated and surfaced alongside session search? What triggers maintenance, what does it cost and how can a user undo a bad memory? |
| [OpenClaw](https://docs.openclaw.ai/concepts/memory) | How do workspace notes, long-term records, search, pre-compaction writes and isolation interact? What happens when the source changes or is deleted? |

For each mechanism decide **reuse, adapt or decline** with evidence, operational costs and a failure example. Compare restoring native Pi history alone with selective durable creative decisions and a combination. Identify the smallest missing capability. Record repository ownership and any required shared contract in OverMind before changing shared behavior. Avoid a second World index, invented history limits and a mandatory extra inference on every Send.

## 3B — Prove one useful memory across conversations

Start with a GM choosing the second of several ideas, rejecting another and leaving a question open. Persist enough information to resolve the choice to its actual content. Restart Buddy, begin a new conversation elsewhere in that World and ask for a related scene without prompting Buddy to remember. Demonstrate meaningful use of the choice, respect for the rejection and an unresolved question left open. Compare with production before expanding the mechanism.

| Responsibility | Expected source and boundary to verify |
| --- | --- |
| World facts | Authorized Core passages and graph claims, with original evidence and source revisions. |
| Episodes | Terra claims, historical associations and reversible reading groups. Scene membership alone proves no outcome, causality, identity or allegiance. |
| Work in progress | Buddy and Pi restore the current objective, targets and authorized native calls and observations in order. Never execute a restored effect again. |
| Creative decisions | Buddy retains scoped GM choices, corrections, abandoned alternatives and unfinished ideas linked to originating turns, documents and entities. |
| Voice | The editable World brief guides style. Preferences cannot establish campaign facts or grant permission. |

Keep these responsibilities distinct even if they share storage. Reuse existing typed tools wherever possible. Compare automatically supplied context with on-demand recall across all seven domains. An Imagine request should be able to uncover a callback without a separate Remember request. Keep unrelated chats and secrets out of context.

## 3C — Make memory trustworthy and editable

- Preserve actor, attribution, standing, uncertainty, evidence, scope and revision. Separate when something happened from when it became known. Keep World, campaign, user, audience and hypothetical branch boundaries explicit.
- Recognize explicit requests and unambiguous conversational choices without routine approvals. Preserve alternatives when intent is uncertain. A suggestion, GM adoption, preparation, player decision and reported outcome have different meanings. A later recap can establish a different outcome without erasing the prep.
- Let the GM inspect, correct, supersede, undo and forget a memory. Verify the next cold conversation respects each change. Reauthorize at recall and exclude revoked or deleted source material from derived memories and summaries. Preserve intentional historical views only where authorized.
- Expose origin, selection reason, omissions, actual model input and reuse in Trace Explorer and Copy trace. Distinguish retrieval failure, missing projection, available evidence unused in the answer and delivery failure. Keep private content outside the repository.

## 3D — Demonstrate continuity in Elderwyld

**Stacey’s Mom.** Reconstruct what was available through Session 18 and the relevant Session 19 moment. Verify the original passages and revisions before scoring. The later bugbear description would leak the outcome. If the earlier species is unavailable, put an explicitly labeled half-elf orphan observation through actual ingestion on an isolated branch. Keep recovered history and the hypothetical branch separate. Introduce the bugbear mother without restating Stacey’s species. Buddy should surface the established detail with its source, preserve the mother and the joke, and leave the explanation or retcon to the GM. A deliberate hypothetical must remain possible without contaminating the original.

**A useful callback.** Use the Session 31–32 bathhouse and Thrin material. Follow an earlier association to its passage, keep testimony attributed and propose a playable consequence. Distinguish the Meat House outcome from an unresolved choice about the Meat Mind. Test an invitation to invent as well as a factual question.

**From prep to play.** Reuse the [Festival of Renewal workflow](../../evals/families/festival-renewal-v1.md). Carry a choice across conversations into a saved Adventure, reopen it and reconcile a divergent play outcome through recap ingestion in an isolated copy. Preserve both the plan and what happened. A simulated outcome must remain labeled. Do not require a full live game for this test.

## 3E — Measure, deliver and stop

Extend the existing Elderwyld Creative Partnership, Remember and GM Workflow families. Freeze production, authorized corpus snapshot, page anchors, historical cutoffs, gold facts, controls and decision criteria before tuning. Keep routing, model settings and Creative Direction matched. Use Quick for diagnosis and full affected trajectories for the release decision. Run unrelated conversations independently and dependent Sends in order. Retain original attempts and score divergent histories separately.

- Grade creative usefulness independently and blind. Separate answer quality, grounding and delivery. Report adopted decisions used, corrections retained, rejected ideas revived, useful callbacks, false contradictions, missed conflicts, prep mistaken for play, unwanted writes and complete workflows. Include negative controls where silence is correct.
- Report paired gains and losses, redundant reads by source, revision and span, necessary refreshes, first useful output and completion median and p95, time to usable artifact, wall time, provider calls, tokens, estimated cost and background maintenance. Include no-memory controls and every interruption.
- Require demonstrated continuity gains and reviewed tradeoffs. Block unauthorized disclosure, stale corrections presented as current, duplicate effects or invented saves. If the design fails, publish the hold and first failing examples. Stop tuning when gains no longer justify the cost.

Deliver in reviewed slices with migration and recovery evidence where required. Verify signed in across restart, surface switch, new chat, correction and World isolation. Publish the comparison, private trace locations and remaining limits. Update the roadmap only when the shipped behavior is verified.
