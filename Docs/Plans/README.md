# Plans (`Docs/Plans/`)

Execution plans, experiments, audits, and design notes for DungeonMindBuddy.

**Current Buddy demonstration:** the bounded DEMO assignment in [`STEWARDS-HANDOFF-demo.md`](STEWARDS-HANDOFF-demo.md) and [`../Roadmaps/ROADMAP-demo.md`](../Roadmaps/ROADMAP-demo.md) owns product execution. Responsibilities come from the named assignment, with no additional merge, runtime, or model authority. The lexical-retrieval plan and checklist below retain their research/rollout history; they do not sequence the DEMO journey.

---

## Lexical retrieval → autonomous demo

| Doc | Role |
| --- | ---- |
| [`PLAN-split-corpus-retrieval-to-autonomous-demo.md`](PLAN-split-corpus-retrieval-to-autonomous-demo.md) | Versioned super-plan (YAML + narrative): split-corpus retrieval through autonomous C1S1–C1S3 demo. |
| [`CHECKLIST-dynamic-lexical-retrieval-rollout.md`](CHECKLIST-dynamic-lexical-retrieval-rollout.md) | Operational tracker (phases A–E, session log). |
| [`archive/2026-05-10/handoffs/HANDOFF-phase-b-route-equivalence-artifact-output.md`](archive/2026-05-10/handoffs/HANDOFF-phase-b-route-equivalence-artifact-output.md) | **Historical** Phase B handoff (merged). Not an active dispatch surface. |
| [`archive/2026-05-09/handoffs/`](archive/2026-05-09/handoffs/) | Older PR merge-readiness / phase handoffs for narrative continuity. |
| [`../Design/DECISION-world-campaign-knowledge-hierarchy.md`](../Design/DECISION-world-campaign-knowledge-hierarchy.md) | Decision anchor (world vs campaign authority). |

---

## Mirathorn evidence-gap / council-room series

| Doc | Role |
| --- | ---- |
| [`HANDOFF-execute-evidence-retrieval-synthesis-experiments.md`](archive/2026-05-10/handoffs/HANDOFF-execute-evidence-retrieval-synthesis-experiments.md) | Hub handoff: evidence → retriever → synthesis experiments; links to wave artifacts. |
| [`HYPOTHESES-evidence-retrieval-synthesis-improvements.md`](archive/2026-05-10/mirathorn-evidence-gap/HYPOTHESES-evidence-retrieval-synthesis-improvements.md) | Hypothesis list paired with the handoff / ledger work. |
| [`archive/2026-05-09/evidence-gap-waves/`](archive/2026-05-09/evidence-gap-waves/) | Per-wave reports (1–5) + [`REPORT-all-waves-comprehensive.md`](archive/2026-05-09/evidence-gap-waves/REPORT-all-waves-comprehensive.md). |
| [`archive/2026-05-09/reports/REPORT-evidence-gap-phases-0-6-findings.md`](archive/2026-05-09/reports/REPORT-evidence-gap-phases-0-6-findings.md) | Phases 0–6 findings (referenced from the hub handoff). |

---

## Hermes campaign authoring foundation (historical)

| Doc | Role |
| --- | ---- |
| [`PLAN-hermes-campaign-authoring-foundation-reset.md`](PLAN-hermes-campaign-authoring-foundation-reset.md) | July 2026 reset plan; historical sequencing, not a current dispatch surface. |
| [`../Design/INDEX-hermes-campaign-authoring-foundation.md`](../Design/INDEX-hermes-campaign-authoring-foundation.md) | Superseded historical index with links to current Agent authority. |
| [`archive/2026-07-15/hermes-campaign-authoring-foundation-reset/`](archive/2026-07-15/hermes-campaign-authoring-foundation-reset/) | Superseded Hermes ladder / design-reset sandbox. |

Many older sentence-routing / session-recap experiment docs were moved under
[`archive/`](archive/) or [`../Experiments/`](../Experiments/). Prefer those
indexed paths over stale root filenames.

---

## Registry & Stage D entity resolution

| Doc | Role |
| --- | ---- |
| [`AUDIT-Stage-D-Entity-Resolution-Discovery.md`](../Design/AUDIT-Stage-D-Entity-Resolution-Discovery.md) | Stage D discovery audit (contracts, NC3, open questions). |
| [`archive/2026-05-09/reports/REPORT-Stage-C-Cross-Campaign-Generalisation.md`](archive/2026-05-09/reports/REPORT-Stage-C-Cross-Campaign-Generalisation.md) | Cross-campaign Stage C synthesis (cited from audit / backlog). |

---

## Guides, naming, and pipelines

| Doc | Role |
| --- | ---- |
| [`GUIDE-multi-session-document-splitting.md`](../Guides/GUIDE-multi-session-document-splitting.md) | Multi-session document splitting guide. |
| [`NAMING-benchmark-vs-runtime.md`](../CONVENTION-Benchmark-and-Runtime-Naming.md) | Naming conventions: benchmark vs runtime. |
| [`FLOW-npc-power-skill-pipeline.md`](../Guides/FLOW-npc-power-skill-pipeline.md) | NPC power-increase skill pipeline flow. |

---

## Vertical slice design (benchmark)

| Doc | Role |
| --- | ---- |
| [`DESIGN-lysandra-statblock-vertical-slice-benchmark.md`](../Design/DESIGN-lysandra-statblock-vertical-slice-benchmark.md) | Lysandra statblock vertical slice benchmark design. |

---

## Entity audit artifacts (data + notes)

| Path | Role |
| ---- | ---- |
| [`entity_profiles/`](../data/entity-audit/entity_profiles) | JSON entity profile examples. |
| [`entity_audit_manifest.tsv`](../data/entity-audit/entity_audit_manifest.tsv) | Entity audit manifest (TSV). |
| [`entity_definitions_batch_sanity.md`](../data/entity-audit/entity_definitions_batch_sanity.md) | Batch sanity notes for entity definitions. |

---

## Stubs (stable old paths)

| Doc | Role |
| --- | ---- |
| [`mirathorn_event-sourced_slice_8eab1beb.plan.md`](mirathorn_event-sourced_slice_8eab1beb.plan.md) | Stub: superseded Cursor plan → [`archive/2026-05-09/mirathorn_event-sourced_slice_8eab1beb.plan.md`](archive/2026-05-09/mirathorn_event-sourced_slice_8eab1beb.plan.md) + [`../Design/DESIGN-layered-canon-vertical-slice.md`](../Design/DESIGN-layered-canon-vertical-slice.md). |

---

## Archive (historical handoffs, reports, notes)

Material moved out of this directory root lives under [`archive/`](archive/).
[Completed Agent trace handoffs](archive/2026-12-22/agent-trace/README.md) link
their original notes to the exact merges. The May 2026 archive uses this layout:

| Subfolder (under `archive/2026-05-09/`) | Contents |
| --------------------------------------- | -------- |
| [`handoffs/`](archive/2026-05-09/handoffs/) | One-shot `HANDOFF-*.md`. |
| [`reports/`](archive/2026-05-09/reports/) | Dated `REPORT-*.md`. |
| [`reviews/`](archive/2026-05-09/reviews/) | `REVIEW-*.md` audits. |
| [`operational-notes/`](archive/2026-05-09/operational-notes/) | e.g. `PROCESSING-*.md`. |
| [`evidence-gap-waves/`](archive/2026-05-09/evidence-gap-waves/) | Mirathorn wave 1–5 + rollup. |

Older batch: [`archive/2026-04-07/`](archive/2026-04-07/) (Phase 6 corpus-question handoffs). Narrative for `2026-05-09`: [`archive/2026-05-09/README.md`](archive/2026-05-09/README.md).

---

## Policy (when adding or moving docs)

1. Prefer **`git mv`** when archiving (preserves history).
2. After a move, update **in-repo** links in the same change (grep `Docs/Plans/HANDOFF-`, `Docs/Plans/REPORT-`, `Docs/Plans/REVIEW-`, `Docs/Plans/PROCESSING-`, and relative `../../../Docs/Plans/...` from eval trees).
3. Leave a **stub** at the old path only when external bookmarks require a stable filename (see stub row above).
4. After adding a new root plan doc, **add one row** under the right section in this README so the index stays complete.
