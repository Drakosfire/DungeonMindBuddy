# Jev benchmark baselines

The [Jev and clarify_llm hill-climb plan](jev-clarify-hill-climb.md) owns the next benchmark cycle.

The December 4, 2026 run used `jev-1.14.0` through Buddy’s configured Vercel
AI Gateway. The returned model matched across all calls. It ran 335 standalone
ballots and 30 separately scored synthetic loop cases. Each dispatch batch
allowed up to 16 concurrent calls. Within a retrieval case, rounds remained
serial because each decision depends on the preceding evidence. The run used
384,181 reported input tokens and 95,133 reported output tokens across 411
provider decisions. Billed cost and cache usage were unavailable.

Keep frozen comparison inputs separate from current-runtime qualification.
The following results establish a repeatable model baseline on those inputs.
A captured surface wire does not prove that a live surface still constructs
the same request or performs the downstream action.

## Fresh decision baselines

| Suite | Correct | Input owner and scope |
| --- | ---: | --- |
| Right Action v1 | 92/103 | [Frozen original action menu](right-action-intent.md#frozen-v1). Historical run scored 93/103. |
| Right Action v2 | 87/89 | [Frozen supported actions](right-action-intent.md#v2-supported-action-cohort). Historical run scored 86/89. |
| Short follow-up | 46/54 | [Complete fixture dialogue](right-action-short-followup.md#full-context-benchmark). Original 18 scored 17/18 and the 36 added cases scored 29/36. |
| Build opening with explicit surface | 34/36 | [Frozen scoped request](right-action-intent.md#explicit-build-surface-in-the-ordinary-intent-wire) |
| Build source scope after intent | 5/5 | [Frozen follow-up ballots](right-action-intent.md#build-source-scope-after-intent). The sixth fixture is a host skip control with no ballot. |
| Plan minimal opening | 7/7 | [Scoped Plan request](right-action-intent.md#intent-only-plan-request-experiment) |
| Play runtime opening | 6/7 | [Scoped Play request](right-action-intent.md#play-request-parity) |
| Plan dialogue follow-up | 1/1 | [Held dialogue case](right-action-intent.md#dialogue-follow-ups) |
| Play dialogue follow-up | 1/1 | [Held dialogue case](right-action-intent.md#dialogue-follow-ups) |
| Play destination holdout | 6/8 control, 6/8 treatment | [Wording contrast](right-action-intent.md#play-destination-wording-experiment) |
| Build image editor intent | 2/4 | [Scoped image intent pilot](right-action-intent.md#build-image-intent-pilot) |
| Build direct image action | 4/4 control, 3/4 development treatment, 4/4 held-out treatment | [Frozen image action captures](right_action_intent/build-image-direct-action-jev.json) |

The Build opening misses were a connected-page review classified as creation
clarification and a variant-approval request classified as a page edit. The
supported-action cohort missed a Play edit and a name correction. Preserve
both sets of case IDs when comparing a future prompt or model.

## Fresh synthetic retrieval controller baselines

Use the [existing controller cohort](graph_memory_layer/jev_controller_cohort.py).
Each case passes only if its stopping state and required evidence match the
offline key. No writer, World mutation, or real corpus acquisition was used.

| Controller arm | Passed | Normal acquisition rounds |
| --- | ---: | ---: |
| Explicit requirements | 6/6 | 12 |
| Question only | 4/5 | 14 |
| Challenge before stop | 9/9 | 16 |
| Coverage before stop | 10/10 | 23 |

In the question-only arm, `conflicting_same_time_claims` stopped as
`provisionally_supported`. Keep that false-sufficiency case visible rather than
averaging it into the choice accuracy of the standalone suites.

## Retained workflow baselines and remaining gates

| Family | Retained baseline or next evidence needed |
| --- | --- |
| Surface menu and prompt ablations | [Frozen captures and case-level scores](right-action-intent.md#preserved-baselines). Keep experimental full and scoped variants under their original pins. The fresh table uses selected scoped wires, not every archived arm. |
| Ordinary retrieval, opening batch | [15/15 writer-ready with 72/72 required items](README.md#offline-retrieval-oracle). A fresh run needs a pinned ordinary App and Graph scope, writer stopped at local capture, and exact source readback. |
| Ordinary retrieval, MPNet and Event comparisons | [Ordinary Jev 31/31 writer-ready and 119/119 required witnesses](../Docs/Reports/mpnet-jev-2026-11-28/README.md). [Wandering Forest retained comparison](README.md#wandering-forest-result) records 15/16 witnesses in ordinary Jev writer-visible prose. Each is tied to its own corpus and release. |
| Contextual Build research | [BUILD-CORPUS-RESEARCH-1](plan-authoring-benchmark.md#build-corpus-research-1) records a passing explicit lookup and a failed contextual recheck. A fresh joined run needs the exact published evidence and scores passage delivery and citation reopening. |
| Clarification and edit handoff | [Stafl retrieval continuation](../Docs/Experiments/FIXTURE-Stafl-retrieval-continuation.md) retains local runtime and simulated controls. Actual host admission, zero unwanted reads, and review behavior cannot be inferred from the decision ballots above. |
| Utterance-only and context-effect specifications | [Registered decision protocols](right-action-decision-benchmarks.md). They need independently frozen starter inputs and action labels before a qualified live run. The short-follow-up benchmark now uses full context only. |
| Anchored zero-new-reads | [Registered enforcement protocol](right-action-decision-benchmarks.md#3-anchored-evidence-enforcement). Needs the instrumented ordinary source owners and a disposable data fixture. |
| Private historical route and corpus runs | The [utterance proof](utterance_intent/proof.py), [semantic route proof](utterance_intent/semantic_proof.py), and [live evidence runner](graph_memory_layer/run_jev_live_evidence.py) require their retained private fixture and assessment pairs. Their specifications do not constitute a new baseline on those inputs. |
