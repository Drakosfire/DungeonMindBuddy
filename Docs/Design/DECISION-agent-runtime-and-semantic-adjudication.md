---
document_id: dmb-decision-agent-runtime-semantic-adjudication
title: AgentRuntime and Semantic Adjudication — Pi and the decision layer
document_class: design_decision
status: active_direction
version: 2.0
created_at: "2026-09-22"
updated_at: "2026-12-15"
workstream: AGENT-INTERACTION
architecture_authorities:
  - "ARCHITECTURE-surface-interaction-layer.md"
  - "ARCHITECTURE-application-state-layer.md"
  - "ARCHITECTURE-campaign-supergraph.md"
companion_decisions:
  - "DECISION-agent-context-compilation.md"
runtime_contract:
  - "../../apps/live_control_server/services/agent_runtime.py"
selected_components:
  - "Pi / pi-agent-core"
  - "Jev / TypeSafe AI"
---

# AgentRuntime and Semantic Adjudication — Pi and the decision layer

## Status

**Runtime selected · 2026-12-13.** Adopt Pi Agent Core for
Buddy conversation execution. Keep Jev for structured decisions and GenerationEngine
for inference. The [conversation roadmap](../Roadmaps/ROADMAP-conversation-experience.md#pi-and-cross-document-editing)
records rollout evidence through its retirement on 2026-12-15. Framework selection is closed.

The [canonical Jev-first action contract](DESIGN-jev-first-pi.md) specifies decision ownership, tool observations and continuation within this runtime. J01 is the only active experiment. The [roadmap](../Roadmaps/ROADMAP-jev-first-pi.md#j01-experiment) records qualification separately.

## 1. Runtime decision

DungeonBuddy owns the Agent product boundary. A harness implements execution
behind that boundary.

```text
DungeonBuddy AgentRuntime
        │
        ├── Buddy policy
        ├── Buddy ContextAssembler
        ├── Buddy tool contracts
        ├── Buddy trace model
        ├── Buddy surface context
        └── runtime adapter
                  │
                  └── Pi Agent Core worker
                            ├── inference via GenerationEngine
                            └── tools via Buddy's authorized handlers
```

The diagram shows the target state. Keep Pi types inside the adapter.

A runtime adapter may own harness-specific translation and model/tool-loop
mechanics. It must not become the owner of:

- product prompts or domain meaning;
- Surface / APP-STATE / Play Runtime semantics;
- ContextAssembler policy;
- DungeonBuddy tool and capability contracts;
- authorization or World-write policy;
- DungeonBuddy trace semantics;
- durable World knowledge.

Harness-specific request, message, tool, and trace types stop at the adapter
boundary unless a second consumer proves a new Buddy-owned contract is needed.

---

## 2. Ownership around the Agent

The intended split is:

```text
Who decides what the Agent is doing?
    DungeonBuddy

Who assembles product/model context?
    DungeonBuddy ContextAssembler

Who defines capabilities and tool meaning?
    DungeonBuddy

Who executes the model/tool loop?
    replaceable AgentRuntime adapter + harness mechanics

Who executes ordinary one-shot inference?
    GenerationEngine where that consumer has migrated

Who stores/adjudicates durable knowledge?
    DungeonMind

Who turns a semantic World-change intent into a governed transaction?
    WorldKeeper coordinates prepare/confirm
    DungeonMind owns durable publication/outcome/recovery
```

Pi schedules the loop. GenerationEngine executes individual inference calls.
Buddy owns context assembly, tool policy, stopping conditions and product semantics.

DungeonMind remains the authority for identity, assertions, evidence,
revisions/head, scopes/visibility, admission/retrieval, and governed durable
publication. Conversation state and harness memory are never World truth.

---

## 3. Pi direction

Use [Pi Agent Core](https://github.com/earendil-works/pi/tree/v1.10.0/packages/agent)
in a server-side TypeScript worker. Pin the package and compatible Node runtime
in the production image. Start from 1.10.0. Reuse a warm process with isolated
per-invocation state. Exchange bounded, validated messages with the Python host.
Carry cancellation, tool calls, ordered progress, terminal output and failure
explicitly. No direct database access, provider credentials or editor access in Pi.

Pi drives the model/tool loop. Project Buddy's typed conversation through
`transformContext` and `convertToLlm`. Route model requests through the host
transport and retain Jev's structured decision contract. The host validates
the exact provider request, budgets and dispatch authorization before sending.
Use local aliases in model input. Keep operation IDs, revisions and receipts
host-side. Tool handlers independently recheck authority. A Pi hook or proposed
tool call cannot grant permission. End the loop on a committed terminal result
or unresolved effect. Allow observation-driven continuation within the authorized attempt. Disable independent retries and automatic follow-ups after termination.

Extend the [runtime port](../../apps/live_control_server/services/agent_runtime.py)
for the events and callbacks the governed routes actually need. Retire concrete
harness checks as each route moves. A wrapper calling the entire old loop from
one Pi tool would leave two execution owners. Delete the displaced loop.

Buddy owns the turn ledger, objective, evidence and effect receipts. Rebuild
worker input from its frozen state on authorized continuation. Keep
[recovery](../Roadmaps/ROADMAP-conversation-recovery.md) in one place.
[Pi Durable](https://github.com/earendil-works/pi/tree/v1.10.0/packages/durable)
retries interrupted model requests by default, which conflicts with Buddy's
handling of ambiguous dispatch. Exclude its scheduler and session storage,
the coding agent and a second provider stack.

## 4. Semantic adjudication is a different job from generation

A useful class of model work looks more like a semantic predicate than a
creative Agent turn:

```text
Which of these candidates fits?
Does this passage support this claim?
Are these two mentions probably the same entity?
Is this retrieved evidence materially relevant?
Does this evidence contradict the query premise?
Is another retrieval round actually needed?
```

Those decisions can be valuable without giving the deciding model authority to
mutate product state.

Jev already performs structured decisions on governed conversation paths.
Its selections are proposals. Buddy enforces permissions, validates evidence
and binds any mutation to the exact authorized target. The remaining sections
describe possible additional uses, outside the Pi rollout.

## 5. Retrieval adjudication

A future retrieval path may insert bounded semantic judgment after authoritative
DungeonMind retrieval/admission and before ContextAssembler commits scarce
model-facing budget:

```text
DungeonMind
  revision-pinned retrieval + admission
        │
        ▼
retrieved candidates
        │
        ▼
optional semantic adjudicator
  relevant?
  material evidence?
  contradictory evidence?
  redundant / weak?
        │
        ▼
ContextAssembler
        │
        ▼
AgentRuntime
```

Hard rules:

1. DungeonMind visibility/admissibility happens **before** semantic ranking.
2. The adjudicator cannot widen scope or expose inadmissible evidence.
3. Explicit user selections, exact requested objects, and mandatory product
   context cannot be silently erased by a semantic score.
4. Contradictory evidence is a first-class outcome; it must not simply be
   ranked away as “irrelevant.”
5. Every inclusion/demotion decision must be traceable enough to evaluate.
6. Adjudicator failure/unavailability falls back to the existing retrieval and
   ContextAssembler path.

The goal is not “more ranking.” It is **context adjudication**: spend expensive
generative context on evidence that actually matters while preserving the
evidence most likely to falsify a mistaken premise.

---

## 6. Ingestion and identity opportunities

Semantic adjudication may also help the source-to-World write path, but it never
gets merge/publication authority.

### Duplicate/entity alignment

After deterministic candidate generation, a semantic adjudicator may compare a
new mention/object against a small set of plausible existing entities:

```text
incoming entity candidate
        │
cheap exact / alias / lexical / embedding candidates
        │
        ▼
semantic comparison
  different | ambiguous | likely same
  supporting property judgments
        │
        ▼
identity proposal / review
        │
        ▼
governed publication path
        │
        ▼
DungeonMind
```

A strong “likely same” result may trigger a **merge proposal**, never a direct
merge. False merges contaminate every assertion and relationship attached to
both identities; the durable identity decision remains governed.

### Assertion and relationship verification

A generative extractor may propose candidate entities, assertions, or
relationships from a passage. A separate adjudicator may then ask narrow
questions:

```text
Does this passage support this exact assertion?
Does it contradict it?
Does it say nothing about it?
Is this relationship directly supported or merely co-occurrence/inference?
```

That is verification of a candidate, not open-ended extraction.

The preferred architecture is therefore:

```text
generative extraction
  proposes candidates
        │
        ▼
bounded semantic verification
        │
   clear / uncertain
     │        │
     │        └── stronger model or human review
     ▼
GraphContribution / governed proposal path
```

DungeonMind remains the durable authority.

The accepted WorldKeeper seam is:

```text
Buddy / Agent semantic World-change intent
        ↓
WorldKeeper
  semantic interpretation + governed transaction lifecycle
        ↓
DungeonMind
  durable governed knowledge
```

A semantic adjudicator may provide evidence to that lifecycle. It does not
replace it.

---

## 7. Tool and loop opportunities

A semantic decision layer may also help reduce unnecessary generative work:

- **tool/skill preselection** — narrow a large capability roster before exposing
  it to the main model;
- **tool preflight signal** — ask whether a requested capability appears to
  match the user's intent;
- **retrieval sufficiency** — signal whether current evidence is likely enough
  or another bounded read may be useful;
- **candidate escalation** — decide whether an ambiguous ingest/identity case
  should go to a stronger model or human review.

These are signals, not authorization.

Code and Buddy policy still decide:

- whether the tool is enabled;
- whether arguments are valid;
- whether a side effect is permitted;
- whether the loop may continue;
- what hard step/token/time limits apply;
- whether a World change may be prepared or published.

---

## 8. Design thesis: make less of Buddy agentic

The desired direction is not “give the Agent more intelligence until it
understands the whole architecture.”

Prefer:

```text
deterministic code
  exact product state
  authority and validation
  hard workflow transitions

semantic adjudication
  narrow probabilistic judgments over bounded candidates

generative Agent
  open-ended interpretation
  exploration
  candidate generation
  tool choice where genuinely useful
  synthesis
```

This should allow the conversational Agent to become smaller and easier to
replace while ContextAssembler, tool contracts, DungeonMind, GenerationEngine,
and WorldKeeper become stronger precisely because their jobs are narrower.

---

## 9. Evaluation before adoption

No semantic adjudicator should enter an authority path first.

For new semantic tasks, start in shadow mode against approved traffic or recorded dogfood.

### Retrieval shadow metrics

At minimum:

```text
must-have evidence recall
context tokens admitted
irrelevant context admitted
contradictory evidence preserved
final-answer groundedness
adjudicator latency/cost/failure rate
```

A context-saving system that drops the one fact required for the answer is a
regression.

### Identity/write shadow metrics

Record what the adjudicator would have suggested against real reviewed identity
and relationship decisions without changing durable state. Measure false-merge
risk separately from missed-merge rate.

Only after that evidence exists should a later design decide whether the
adjudicator may influence ranking, escalation, or proposal generation.

---

## 10. Scope limits

Pi adoption leaves DungeonMind and WorldKeeper authority unchanged. Keep
existing publication, identity and review rules. A request to edit an authorized
source page can save that page through its document owner. It grants no direct
Graph mutation, identity merge or change to a played edition. The runtime
decision does not expand the scope of GenerationEngine or revive retired routes.
