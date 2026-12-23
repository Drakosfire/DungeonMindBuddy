# Buddy documentation

Start with the [repository README](../README.md) for the product overview and
local quick start. This page routes you to the owner of a question; a link to a
design or historical report does not by itself mean that every feature it
describes is implemented or deployed.

## Find what you need

| I want to… | Start here |
| --- | --- |
| Find queued product ideas and maintenance | [Product backlog](../Backlog.md) and [maintenance queue](Backlog/MAINTENANCE.md) |
| Find the roadmap that owns a workstream | [Roadmap index](Roadmaps/README.md) |
| Run Buddy locally | [Local Play runbook](Runbooks/RUNBOOK-local-play-dogfood.md) and [frontend guide](../apps/live-control-ui/README.md) |
| Write and run a one-shot on desktop | [Desktop one-shot guide](Guides/GUIDE-desktop-one-shot.md) |
| Plan first-World onboarding and teaching | [Onboarding roadmap](Roadmaps/ROADMAP-first-world-onboarding.md) and [first World design](Design/DESIGN-first-world-onboarding.md) |
| Understand World knowledge and product boundaries | [Campaign and World architecture](Design/ARCHITECTURE-campaign-supergraph.md) |
| Trace Buddy's Graph domain and native API | [Graph domain contributor guide](../src/graph_memory/vnext/README.md) |
| Trace a Buddy API request | [API contributor guide](../apps/live_control_server/README.md) |
| Change Buddy persistence or migrations | [Application-state contributor guide](../src/application_state/README.md) |
| Understand local World storage and recovery | [Local managed-World storage](Guides/GUIDE-local-world-storage.md) |
| Understand source ingestion, evidence and publication | [Source ingestion contributor map](Guides/GUIDE-source-ingestion-and-evidence.md) and [source-to-World authoring contract](Design/DESIGN-source-to-world-authoring-interaction-contract.md) |
| Find the shipped Toolbox and parked Precision work | [Global Rules Lawyer](Roadmaps/ROADMAP-global-rules-lawyer.md) |
| Run, prepare and plan Combat Tracker work | [Combat surface roadmap](Roadmaps/ROADMAP-combat.md) |
| Track concentration and recurring effects in Combat | [Ongoing Effects](Roadmaps/ROADMAP-combat.md#ongoing-effects) |
| Trace Buddy’s extraction passes and their use in the SRD pilot | [Buddy corpus ingestion and the rules pilot](Guides/GUIDE-corpus-ingestion-and-rules-pilot.md) |
| See what a GM can delegate and which actions exist only in the app | [Agent action matrix](Reports/REPORT-agent-actions.md) · [Filterable CSV](Reports/agent-actions.csv) |
| Compose model requests for first and continuing turns | [Canonical philosophy of prompt composition](Design/DESIGN-prompt-composition.md) |
| Implement Jev-first Pi action selection and verify J01 | [Canonical action contract](Design/DESIGN-jev-first-pi.md) and [delivery roadmap](Roadmaps/ROADMAP-jev-first-pi.md) |
| Find Buddy operations and their implementation owners | [Application inventory](Reports/REPORT-buddy-operation-inventory.md) |
| Check which operations Pi can reach and where execution stops | [Pi access audit](Reports/REPORT-pi-operation-access.md) · [Operation matrix](Reports/pi-operation-access.csv) |
| Understand and improve the conversation experience | [Experience and architecture](Design/DESIGN-conversation-experience.md), [product goals](Design/GOALS-conversation-experience.md), and [retired delivery record](Roadmaps/ROADMAP-conversation-experience.md) |
| Design or change Buddy UI | [Buddy design patterns](Guides/GUIDE-buddy-design-patterns.md) |
| Work on shared surfaces and interaction | [Surface contributor map](Guides/GUIDE-surface-contributor-map.md), [interaction architecture](Design/ARCHITECTURE-surface-interaction-layer.md), and [frontend guide](../apps/live-control-ui/README.md) |
| Find the source owner and focused checks for a product capability | [Capability routes](Guides/GUIDE-surface-contributor-map.md#capability-routes) |
| Understand Agent orchestration and context | [Agent context and runtime guide](Guides/GUIDE-agent-context-and-runtime.md), the [context compilation decision](Design/DECISION-agent-context-compilation.md), and the dated [runtime design direction](Design/DECISION-agent-runtime-and-semantic-adjudication.md) |
| Choose verification for a change | [Development and verification guide](Guides/GUIDE-development-verification.md), [agent policy](../AGENTS.md#review-and-verification), and the owning contract |
| Check links in maintained entry points | [Local documentation link check](../scripts/check_docs_links.py) |
| Find the owner, current work, or earlier evidence | [Work and evidence navigation](Guides/GUIDE-work-and-evidence-navigation.md) |
| Decide when Buddy may search or read sources | [Action and retrieval decision](Design/DECISION-action-and-retrieval.md) |
| Find Agent actions and their evidence | [Canonical action catalog](../evals/plan-authoring-benchmark.md#action-catalog) |
| Understand decision and end-to-end benchmark coverage | [Workflow decision benchmark](../evals/plan-authoring-benchmark.md#workflow-decision-benchmark), [coverage matrix](../evals/right-action-coverage.md), and [adventure-to-follow-up benchmark](../evals/adventure-to-follow-up-benchmark.md) |
| Find proposed ingestion and statblock reviews | [Worldbuilding ingestion refinement](Backlog/IDEA-worldbuilding-ingestion-refinement.md) and [statblock dogfood review](Backlog/IDEA-statblock-dogfood-review.md) |
| Use or study hybrid rules retrieval | [Hybrid rules retrieval](Guides/GUIDE-hybrid-rules-retrieval.md) |
| Find experiments, fixtures, or evaluation evidence | [Lab and evaluation guide](../evals/README.md) |
| Find the accepted ingestion baseline and historical retrieval evidence | [Baseline and retrieval history report](Reports/REPORT-ingestion-baseline-and-retrieval-history-2026-11-07.md) |
| Deploy or recover a system | [Production deployment](Runbooks/RUNBOOK-buddy-production-deployment.md), [manual Actions cutover](Runbooks/RUNBOOK-buddy-actions-cutover.md), and [application-state recovery](Runbooks/RUNBOOK-application-state-authority-recovery.md) |

From the repository root, run `uv run python scripts/check_docs_links.py .` to
check the maintained entry points, domain guides, and local Play runbook named
in the script. It checks local targets
and common Markdown fragments; external and root-relative URLs, shortcut
references, non-Markdown fragments, and full GitHub anchor parity are outside
its scope. This opt-in check does not replace the repository's review and
verification standard.

## Current work and historical material

[AGENTS.md](../AGENTS.md) is the repository's operating policy. Current code and the owning
contract establish behavior. Dated plans and reports preserve earlier decisions
and evidence.

The [design source index](Design/INDEX-design-agent-source-set.md) is a dated
curated reference, including a user-managed Project Sources snapshot. Check
its stated refresh dates and reconcile process guidance with current
[AGENTS.md](../AGENTS.md); it is not an independent policy gate. Exported
copies are not a substitute for their current owning documents. The export
preserves copied Markdown paths, which may not resolve from the export directory;
open the canonical document to follow its relative links.

[Roadmaps](Roadmaps/) and their linked issues or PRs own current delivery.
[Plans](Plans/) hold design and checklists. [Reports](Reports/) hold findings and
evidence. Check the owner and exact revision before relying on dated material.

## Hosted deployment

The [production deployment runbook](Runbooks/RUNBOOK-buddy-production-deployment.md)
covers recovery verification, release commands, public edge checks, and the
browser sign-in and sign-out smoke. The
[Compose example](../deploy/production/compose.production.yaml) shows runtime
configuration and persistent paths. Merged code and an observed deployment
are different evidence; consult the actual release before asserting hosted
feature availability.
