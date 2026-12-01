# Proposal: a bounded recovery loop for Buddy

**Status: proposed, not implementation authority.** Design baseline: Buddy main
`04b36a283803c00601ac1e9d6baadca0b5136b64`; serving observation for the Stafl
incident was `ebf542fa23a71a537d7c3b8b45fba56302669722`. This proposal extends
the user-facing consequences of [action and retrieval](DECISION-action-and-retrieval.md);
it does not change that decision or authorize a new event ledger, executor,
deployment, or bypass of an action owner. The [action catalog](../../evals/plan-authoring-benchmark.md#action-catalog)
owns fulfillment and evidence status. Cross-repository authority changes require
the DungeonOverMind owner to adopt the contract.

## Problem and evidence

Buddy can identify a limitation but terminate the whole reply, including work
that could still be useful. The original Stafl incident exposed a missing
current-page writing destination and a split-decision retry failure. The user
later confirmed that the Stafl request completed and populated the page. That
confirms the observed workflow, not general failure recovery or every possible
source outcome. The agent should use the active page and existing placement
tools to resolve a destination when they can; ask only when the available
capabilities cannot establish the requested target.

The current recovery lane owns turn orchestration, request preservation,
effect reconciliation and user-visible continuation. Retrieval implementation
and rollout are outside the lane; use its existing owner boundary without
claiming changes there. The canonical per-turn request reader and writer were
deployed, and [#5311](https://github.com/Drakosfire/DungeonMindBuddy/pull/5311)
merged a bounded Build automatic continuation on main. Its serving ports and
release candidate exist, but production activation and signed-in recovery
acceptance remain open. This is one owner-specific retry, not a general recovery
loop or durable no-progress budget. A focused mounted diagnostic observed three
refused grant checks over three user-triggered mounts, no successor dispatch,
and the exact original retained. That observation is not an unattended loop or
proof of deployed behavior.

Other documented patterns show why a single catch-and-retry is insufficient:

* [#4829](https://github.com/Drakosfire/DungeonMindBuddy/pull/4829) found a known initial controller failure classified as unverified because the retry owner did not recognize the pending record. Unknown provider outcomes remain fenced.
* [#4885](https://github.com/Drakosfire/DungeonMindBuddy/pull/4885) separated an unsupported reminder from an answerable source question. Its signed-in smoke still over-retrieved and lacked a visible citation; synthetic success did not prove the product outcome.
* [#1127](https://github.com/Drakosfire/DungeonMindBuddy/pull/1127) restored locked controls only after matching terminal history to the exact request; a transport error alone did not prove settlement.
* [#4407](https://github.com/Drakosfire/DungeonMindBuddy/pull/4407) and the action catalog distinguish a lost Save acknowledgement from an unsent draft. A second Save cannot be inferred safe from a missing response.
* [#4918](https://github.com/Drakosfire/DungeonMindBuddy/pull/4918) permits a qualified partial answer for a specific unobserved source condition; it does not turn unknown or denied evidence into a verified fact.

These examples are historical witnesses, not a current incident inventory or
proof that all surfaces recover. The catalog also records a clarification that
rendered and accepted an answer but did not complete the subsequent suggestion.
Coverage after reopen and real-provider, signed-in recovery remains incomplete.

## Proposed loop

The turn coordinator asks the existing owner for a **typed disposition** at a
checkpoint: what was requested, what has been durably observed, what remains,
which effects may already exist, and which next operations are authorized. This
is a host-side projection of existing owner records, not model-supplied authority
or a replacement source of truth. Principal, World, target, revision, source
access, claim and receipt checks are repeated at their owning boundaries.

1. **Reconcile first.** Read the exact turn, operation and effect owner. If an
   outcome is unknown, inspect its receipt or status using that owner's contract.
   If it cannot be established, retain the request and present a check/recovery
   action. Never initiate a new effect on that uncertainty. An effect owner may
   permit bounded replay of the exact original idempotent command, as Build Save
   does after a lost acknowledgement: verify its command identity, serialized
   payload, principal, target, revision, authorization, owner-specific stale-state
   and replay limits before dispatch. The owner must return the existing receipt
   or establish a single effect; a changed command is not an exact replay. If
   those guarantees cannot be established, hold for reconciliation. A known-not-sent
   read or settled non-mutating question may be retried under its own admission rules.
2. **Partition the work.** Preserve the user's requested action and distinguish
   required from optional dependencies. If a separately requested answer is
   authorized and supported, complete it while explicitly reporting the blocked
   action. Do not silently turn an explicit edit, publish, roll or Save into a
   different action or claim it happened. Ask a focused question when the
   destination or preference is genuinely required.
3. **Continue from admitted progress.** Reuse settled, still-authorized evidence
   and exact citations after freshness/access checks; resume only the outstanding
   work. Partial evidence produces a qualified partial answer only when it supports
   one. Denial, staleness and unavailability remain distinct; no hidden fallback,
   fabricated citation or broader search scope is allowed.
4. **Expose a truthful next step.** Return a completed answer, clarification,
   reviewable proposal, partial result with its gap, or a recoverable hold with
   the precise available action. Preserve the request, newer draft, prior attempts
   and any pending effect. A UI may release a local lock only after exact durable
   correlation, not merely on a timeout or 503.
5. **Bound continuation.** An authorized receipt check, proven-unsent retry or
   resume from a settled checkpoint may start as a bounded attempt before its
   result exists. Bind it to the original owner and operation identity; account for
   attempts and elapsed time across process restart and concurrent workers. Its
   settlement must advance a durable outcome, obtain a distinct needed witness,
   resolve an explicit user choice, or lead to a truthful hold when its budget is
   exhausted. Repeated unknown results cannot reset the budget. Detect equivalent
   states and stop when no progress is possible. Cancellation stops new dispatch and reconciles in-flight work; it
   is not proof that an external operation had no effect. Exact numeric limits
   need workload measurements and an explicit owner before implementation.

The model may help explain a limitation or choose among already admitted
read-only alternatives. It cannot grant a capability, decide whether an effect
committed, relax a receipt check, select an unauthorized source, or manufacture
a successful result. Host identifiers and receipts remain outside model-visible
input in accordance with the ecosystem prompt boundary.

## Scenario evaluation and falsification

This is a design exercise, not a test result. Each row is an acceptance claim
to exercise through the ordinary owner and app, with negative controls.

| Case | Required outcome | Essential negative control |
| --- | --- | --- |
| Current-page writing destination | Use the active page and offered placement capabilities when they establish the requested target; ask only when they cannot. The user confirmed the Stafl request populated its page. | A changed, unavailable or genuinely ambiguous target cannot authorize a write. Preserve the original request and distinguish historical retry evidence from current workflow success. |
| Unavailable reminder plus a source question | Answer the supported question with reopened citation and state that scheduling did not occur. | A denied source does not become a factual answer; action-only request causes no unnecessary read. |
| Source partial, missing or revoked | Use still-authorized evidence with a specific gap, or ask for a source; preserve conflicting evidence. | Revocation or stale revision cannot be reused; no automatic scope widening. |
| Provider timeout before dispatch versus unknown dispatch | A proven unsent question can retry within limits; unknown outcome is reconciled first. | Missing acknowledgement alone cannot authorize a second effect or assert failure. |
| Save committed but response lost | Resolve the original receipt or use the owner's bounded exact idempotent replay; show the saved revision and preserve newer typing. | Changed payload, authority, target or stale state cannot replay; repeated recovery makes no second commit. |
| Interrupted client with a different durable turn ID | Correlate exact bound request and settled history, release only its lock. | Another conversation, changed envelope or newer pending request remains protected. |
| Repeated recovery attempts or exhausted budget | Stop with a partial result or precise gap; user can choose a next step. | Restart, concurrent workers and repeated unknown outcomes cannot reset attempt or elapsed budgets; no hidden scope expansion or false completion. |
| Unseen Play roll or Combat action with uncertain acknowledgement | Query that action owner's receipt and preserve the existing state. | Never reroll, start combat twice, or infer a receipt from chat text. |
| Clarification after reload | Preserve question, answer and pending work; continue only the selected action. | A stale answer or changed target does not resume an unrelated action. |

## Delivery and verification sequence

These are candidate **serial** slices, not activated assignments. Each requires
an owner-authored pinned handoff, a fresh collision scan, exact parent and lease,
and a reviewable PR. No successor is dispatched before its predecessor's stated
gate. Retrieval implementation and rollout are outside this assignment.

1. **Settle the existing Build continuation.** Complete its reader-fence and
   compatible forward-recovery qualification, deploy the reviewed serving
   candidate, and verify the ordinary signed-in workflow. Preserve the original
   request and prove the owner result; a merge or image publication alone is not
   acceptance.
2. **Adopt a durable recovery budget.** Design and qualify a Buddy-owned episode
   boundary that accounts for attempts, elapsed time and owner-verified progress
   across concurrent workers and restarts. Exercise the refused-grant reload
   witness, admission races, unknown effects and cancellation without weakening
   the existing request, target or receipt owners. Reader and rollback planning
   precede any durable producer.
3. **Extend the shared disposition.** Apply the accepted contract to independently
   useful Plan and Play continuation and to distinct failure classes. Preserve
   user intent and currently authorized evidence; do not create a second source
   or mutation authority.
4. **Reconcile effects and remove superseded paths.** Integrate Save, publication,
   roll and other effect owners separately using lost-acknowledgement and stale-CAS
   controls. Remove redundant recovery scaffolding only after its replacement,
   rollback compatibility and remaining consumers are verified.

For each slice, fix the baseline, scenarios, sources, scoring and resource
limits; use focused owner checks and the catalog's ordinary workflow benchmarks.
Measure completion, useful partial outcomes, repeated dispatch, unauthorized
effects, preserved drafts and citation reopening. Include new held-out subjects
and workflows, real providers where the claim requires them, and report cost,
failures and incomplete observability. Component tests do not prove a signed-in
outcome. Deployment follows the existing release gates; no schema, provider,
production data or deployment change is authorized by this proposal.

Open design decisions: which host owner computes the projection; how it records
progress without duplicating durable state; bounded per-operation limits and
operator controls; how incomplete acquisition journals appear; and how to make
safe recovery discoverable without presenting a retry while work is still running.
These require owner review and failure-injection evidence before activation.
