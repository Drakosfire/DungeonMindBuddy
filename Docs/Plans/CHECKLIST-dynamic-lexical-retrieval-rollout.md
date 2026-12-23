# Checklist — Dynamic Lexical Retrieval Rollout

**Purpose:** Operational tracker for moving from current ingestion state to dynamic lexical retrieval from ingestion artifacts.
**Decision anchor:** `Docs/Design/DECISION-world-campaign-knowledge-hierarchy.md` (Roadmap section).
**Super plan (canonical, versioned):** `Docs/Plans/PLAN-split-corpus-retrieval-to-autonomous-demo.md` — YAML frontmatter, changelog, and milestone M1–M4; update that file when the execution narrative shifts. (Current doc version **32** after PR #25 canonical `src/session_memory/` lift; prior **M4 refocus** narrative remains in PLAN v31 block.)
**Phase 1 + early Phase 2 PR:** [DungeonMindBuddy#2](https://github.com/Drakosfire/DungeonMindBuddy/pull/2) — **MERGED** to `main` 2026-05-10T02:59Z (merge commit `545cf37`). [PR #1](https://github.com/Drakosfire/DungeonMindBuddy/pull/1) is **closed** (superseded). Canonical `judgment_record` for both is in the super-plan YAML `external_pull_requests`.
**Phase B route-equivalence artifacts PR:** [DungeonMindBuddy#3](https://github.com/Drakosfire/DungeonMindBuddy/pull/3) — **MERGED** to `main` 2026-05-10T05:06Z (merge commit `98c09aaf0fead2aaaf4b3a7c90afcb09bae8026f`): committed JSONL under `evals/sentence_routing_retrieval_falsification/artifacts/lexicon/`, `scripts/build_route_equivalence_manifests.py` (`--write` / `--check`), byte-stable regression `tests/lexicon_phase_b/test_route_equivalence_artifacts_byte_stable.py`, and `_is_campaign_path` fix for relative `Longmont Campaign/...` registry paths.
**Phase C entry shadow consumer PR:** [DungeonMindBuddy#4](https://github.com/Drakosfire/DungeonMindBuddy/pull/4) — **MERGED** to `main` 2026-05-10T16:22Z (merge commit `21e84392da03095377b4de36defb82edfc37c741`): adds `src/lexicon_phase_b/route_equivalence_loader.py`, `evals/sentence_routing_retrieval_falsification/route_equivalence_shadow.py`, and `--route-equivalence-jsonl` (repeatable) CLI flag on `breadcrumb_query_run`. `shadow_route_equivalences` (`dmb_route_equivalence_shadow_v1`) is emitted only when the flag is set; legacy retrieval, grading, and `shadow_token_resolution` are unchanged. Round 2 added harness-boundary safety tests in `tests/test_breadcrumb_query_run_lexicon_records_jsonl.py`.
**Phase C entry provenance hardening PR:** [DungeonMindBuddy#5](https://github.com/Drakosfire/DungeonMindBuddy/pull/5) — **MERGED** to `main` 2026-05-10T21:09Z (merge commit `40be747a87d0eecb4dc1c865f236f3728cf1d4d4`): makes `shadow_route_equivalences.source_paths` workspace-relative POSIX strings rendered at the harness boundary so the field is byte-identical regardless of operator CWD or absolute install path. Adds `_workspace_relative_posix(path, workspace_root)` helper to `route_equivalence_shadow.py`; required `workspace_root: Path` kwarg on `build_route_equivalence_shadow_payload`; harness wires `_HARNESS_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]`. New harness-boundary test `test_route_equivalence_source_paths_are_workspace_relative_and_cwd_invariant` asserts full-payload byte-identity across two operator CWDs. Closes the PR #4 known follow-up; unblocks a byte-stable cohort `shadow_route_equivalences` baseline.
**A/B sprint L2 recall PR:** [DungeonMindBuddy#7](https://github.com/Drakosfire/DungeonMindBuddy/pull/7) — **MERGED** to `main` 2026-05-11T02:59Z (merge commit `0036df30e5f53abd7ba76ab510483a9e1df0d3fa`): additive `breadcrumb_query_run.py` row field `expected_route_substring_breakdown`; `cohort_baseline_run.py` gains `recall_via_equivalence` / aggregate; frozen baseline `artifacts/baselines/cohort_baseline_c1s1_to_c1s3_v2.json` (`dmb_breadcrumb_query_cohort_summary_v2`; v1 removed). `tests/test_breadcrumb_query_run_lexicon_records_jsonl.py` 12 tests; `tests/test_cohort_baseline_run.py` 13 tests. No retrieval flip. Cost $0.
**Phase C exit / A/B L3 PR:** [DungeonMindBuddy#9](https://github.com/Drakosfire/DungeonMindBuddy/pull/9) — **MERGED** to `main` 2026-05-11T04:13Z (merge commit `976512e94df62e42a27d1a41aa876a2561a0cb70`): `breadcrumb_query_run` `--use-route-equivalence-for-ranking` + `ranking_augmented_by_equivalences`; `cohort_baseline_run` `--mode both`, `--write-delta` / `--check-delta`, committed `artifacts/baselines/cohort_l3_ab_delta_c1s1_to_c1s3_v1.json` (`dmb_breadcrumb_query_cohort_l3_delta_v1`); canvas `--skip-<scenario_id>-canvas-refresh` derived from manifest. Default cohort `--check` still v2 baseline byte-stable. **Tight-cohort delta:** baseline `all_ok` 3/3 vs with-equivalence 1/3 (c1s1 + c1s3 regress). Lexicon **25**; breadcrumb harness **12**; cohort **15**. Cost $0.
**L3 per-question deep-dive diagnostics PR:** [DungeonMindBuddy#10](https://github.com/Drakosfire/DungeonMindBuddy/pull/10) — **MERGED** to `main` 2026-05-11T14:54Z (merge commit `c75c3f6b622b35658eafd0a5b1641421b791357e`): `cohort_baseline_run` adds `--write-question-delta` / `--check-question-delta`, committed `artifacts/baselines/cohort_l3_ab_question_delta_c1s1_to_c1s3_v1.json` (`dmb_breadcrumb_query_cohort_l3_question_delta_v1`, `question_count: 44`, summary `regressed:2 improved:0 unchanged_pass:42 unchanged_fail:0`); deterministic emitter `cohort_l3_question_deep_dive_canvas_emit.py` writes `cohort-l3-ab-question-deep-dive.canvas.tsx` with generated markers. Diagnostics-only (no retrieval flip). Lexicon **25**; cohort **17**; emitter **2**. Cost $0.
**Wider-cohort A/B baseline PR:** [DungeonMindBuddy#11](https://github.com/Drakosfire/DungeonMindBuddy/pull/11) — **MERGED** to `main` 2026-05-11T19:39Z (merge commit `eec38807ea1866e63b5997e21558968d7559ea16`): committed `cohorts/natural_v1.json`, `cohort_baseline_natural_v1.json`, `cohort_l3_ab_delta_natural_v1.json`, `cohort_l3_ab_question_delta_natural_v1.json`, and `cohort-l3-ab-question-deep-dive-natural-v1.canvas.tsx`; `cohort_baseline_run` check reruns now forward `--manifest`, and question-delta metadata references the active delta lane path. Wider-cohort summary: `question_count:12`, `regressed:0 improved:1 unchanged_pass:7 unchanged_fail:4`. Lexicon **25**; cohort **19**; emitter **3**. Cost $0.
**Alias-saturation + promotion-gate evidence PR:** [DungeonMindBuddy#12](https://github.com/Drakosfire/DungeonMindBuddy/pull/12) — **MERGED** to `main` 2026-05-11T20:37Z (merge commit `7eface014b3d5824a11d29ad1e91ed67c153711f`): `cohort_l3_alias_saturation_canvas_emit.py`, `tests/test_cohort_l3_alias_saturation_canvas_emit.py`, eval README section, generated `cohort-l3-alias-saturation.canvas.tsx` — **four-file allowlist**. Combined tight+natural question-delta payload: `question_count:56`, `verdict_counts` `regressed:2 improved:1 unchanged_pass:49 unchanged_fail:4`; `promotion_gate_candidate.status:none_found` under the packaged rule. Verification: deep-dive emitter tests **3**, cohort **19**, alias-saturation **3**; retrieval-only invariants (`llm_enabled` / `retrieval_only`) true on both committed cohort summaries. Review `APPROVE` posted as `COMMENTED` (self-review fallback, id `4267219742`). Cost $0.
**C1 holdout `c1s13_v1` A/B baseline + L3 deltas PR:** [DungeonMindBuddy#13](https://github.com/Drakosfire/DungeonMindBuddy/pull/13) — **MERGED** to `main` 2026-05-12T00:48:43Z (merge commit `761bd007af6e47210dc69a1a60b8afc42c751822`; verified head **`fd8c4c6d1affbaa3f8dc45c3ee4c729ee2f228c5`**): **five-file holdout artifact allowlist** — `cohorts/c1s13_v1.json`, frozen **`cohort_baseline_c1s13_v1`**, **`cohort_l3_ab_delta_c1s13_v1`**, **`cohort_l3_ab_question_delta_c1s13_v1`**, **`cohort-l3-ab-question-deep-dive-c1s13-v1.canvas.tsx`**; prerequisite **PR #14** landed records-meta inputs first (**Option‑2 spine**). Allowlist **`fetch`/§4** aligned **5/5**; `test_cohort_baseline_run` **19** passed; deep-dive emitter **3** passed; **`c1s13_v1`** **`--check` / `--check-delta` / `--check-question-delta`** all **OK**. Holdout **`question_delta`** readout **`question_count:25`**, **`regressed:0 improved:0 unchanged_pass:0 unchanged_fail:25`**; baseline asserts **`llm_enabled False`**, **`retrieval_only True`**. **Caveat:** C1S13 **gold-quality** risk may dominate **`unchanged_fail`** buckets until hierarchy-content audit lands — not asserted as retrieval-only regression proof alone. Final review **`APPROVE`** posted **`COMMENTED`** (self‑review fallback, id **`4268385088`**). Cost $0 (retrieval‑only regeneration).
**C1S13 records prerequisite-input PR:** [DungeonMindBuddy#14](https://github.com/Drakosfire/DungeonMindBuddy/pull/14) — **MERGED** to `main` 2026-05-12T00:22:14Z (merge commit `3e1f32a551b3600f77531a0708da18e89a1e5bd1`): adds **`c1s13_norm_smoke.records_meta.jsonl`** and **`c1s13_norm_smoke.records_meta.json`** under `evals/sentence_routing_retrieval_falsification/artifacts/` only — **two-file allowlist**; JSONL/readout probes: **`rows`/`unit_count` 68**, **`records_with_routes` 0**, **`size_bytes` 31286**; no cohort frozen outputs in slice, no harness/gold edits. **PR #13** holdout regeneration **completed** atop this prerequisite (same calendar day merge `761bd007…`). Review `APPROVE` requested, posted `COMMENTED` (self-review fallback, id `4268310498`); PR head verified `4cc593429417ac0f457e7ba10583065069891fbd`. Cost $0.
**C1S13 hierarchy gold audit PR:** [DungeonMindBuddy#15](https://github.com/Drakosfire/DungeonMindBuddy/pull/15) — **MERGED** to `main` **2026-05-12T01:32:31Z** (merge commit **`27b3eea7dd87331758ddd07e5919c5094f6702bd`**): **single-file** — `evals/sentence_routing_retrieval_falsification/gold/breadcrumb_query_natural_c1s13_v1.json` only; corrects **Wolf** / **Mossglade** **`location_hierarchy_equivalences`** vs Stormspire-family mis-attach. **`fetch`/§4 allowlist `1/1`**; §7 **passed** (structural audit, gold probe, temp **`cohort_baseline_run`** to **`/tmp/c1s13_l3_*_post_gold_audit.json`**); temp question-delta readout **`question_count:25`**, **`regressed:0 improved:0 unchanged_pass:0 unchanged_fail:25`**; **`llm_enabled False`**, **`retrieval_only True`**. **Unchanged_fail saturation unchanged** after mapping fix — rubric trust improves **without** promotion signal. Review **`APPROVE`** posted **`COMMENTED`** (self-review fallback, id **`4268511628`**). Cost **`$0`**.
**L3 question-delta failure diagnostics PR:** [DungeonMindBuddy#16](https://github.com/Drakosfire/DungeonMindBuddy/pull/16) — **MERGED** to `main` **2026-05-12T20:24:05Z** (merge commit **`7978cd06151e6104fe064eba2e4c0fed1bb9a8f3`**; verified head **`e110be86a423488d3ddd366af3d35e18f5817650`**): **six-file allowlist** — `cohort_baseline_run.py`, `tests/test_cohort_baseline_run.py`, eval README, regenerated tight/natural/C1S13 `cohort_l3_ab_question_delta_*` JSON. Adds per-question **`failure_diagnostic`** + top-level **`failure_diagnostic_summary`** with closed buckets; round 2 fixes route-loss regression via explicit **`lost_route_substrings`**. **`fetch`/§4 `6/6`**; §7 **passed** (`test_cohort_baseline_run` **22**; canvas compatibility **6**; lexicon+breadcrumb **37**; question-delta regenerate + **`--check-question-delta`** trio **OK**). **Default retrieval unchanged**; **PR #12** **`promotion_gate_candidate:none_found`** still blocks default flip. Review **`APPROVE`** posted **`COMMENTED`** (self-review fallback, id **`4275831033`**). Cost **`$0`**.
**Candidate scene-beat rebenchmark wiring PR:** [DungeonMindBuddy#17](https://github.com/Drakosfire/DungeonMindBuddy/pull/17) — **MERGED** to `main` **2026-05-12T22:14:57Z** (merge commit **`28e98a89e591e7203d0b163d2ab445ac11509995`**; verified head **`32727f69693b66eb10cd4c4be94e3115763f43c4`**): **eleven-path allowlist** — `scene_beat_memory.py`, beat compile helper, `session_memory_query.py` same-beat expansion, breadcrumb harness flags, cohort scene-beat question-delta schema, README + tests. Temp C1S13 scene-beat readout **improved 0 / regressed 0 / unchanged_pass 16 / unchanged_fail 9**; live unit-annotation smoke **~$0.15**. **Default retrieval / committed `cohort_l3_ab_*` unchanged**. Review ids **`4276161552`**, **`4276396966`**, **`4276504774`**, **`4276596681`** (**`COMMENTED`** fallback).
**Scene-beat packet retrieval PR:** [DungeonMindBuddy#18](https://github.com/Drakosfire/DungeonMindBuddy/pull/18) — **MERGED** to `main` **2026-05-13T01:40:16Z** (merge commit **`545bd08892481ef2169deabaa4b1739ea77d46ba`**; verified head **`efd2807d902fbdaac911d762efbdbad82ea2246e`**): **eight-path allowlist** — `session_memory_query.py`, `breadcrumb_query_grader.py`, `breadcrumb_query_run.py`, `cohort_baseline_run.py`, eval README, `tests/test_session_memory_query.py`, `tests/test_breadcrumb_query_run_lexicon_records_jsonl.py`, `tests/test_cohort_baseline_run.py`. Opt-in **`--use-scene-beat-packets`** + cohort scene-beat question-delta emits **`scene_beat_packet_summary`** and per-question packet telemetry; temp C1S13 smoke **`questions_with_packet_units_added` 21**, **`total_packet_units_added` 90**, populated **`packet_beat_ids`**. **Default retrieval / committed `cohort_l3_ab_*` unchanged**; **PR #12** still blocks promotion. Review **`APPROVE`** posted **`COMMENTED`** (self-review fallback). Cost **`$0`**.
**C1S13 question-delta provenance PR:** [DungeonMindBuddy#21](https://github.com/Drakosfire/DungeonMindBuddy/pull/21) — **MERGED** to `main` **2026-05-13T15:23:54Z** (merge commit **`eabd3a83024b9cabe4a07cc22e4f072512730096`**; verified PR head **`075ced328c59de89dfc47eeac7fe2ee7402fa93c`**): **four-path allowlist** — `cohort_baseline_run.py` (`_effective_delta_for_args`), `tests/test_cohort_baseline_run.py`, **`cohort_l3_ab_question_delta_c1s13_v1.json`**, **`cohort_l3_ab_question_delta_natural_v1.json`**. Fixes default **`--delta`** footgun for **`--write-question-delta`** / **`--check-question-delta`** so **`scenario_level_delta_path`** matches each manifest’s scenario-level delta (C1S13 + natural); **`--check-question-delta`** no longer reuses stale JSON pointer. **`test_cohort_baseline_run` 29**; C1S13 + natural + default question-delta **`--check`** OK. **PR #12** **`promotion_gate_candidate:none_found`** unchanged. Cost **`$0`**.
**Route-equivalence default-lane alias safety PR:** [DungeonMindBuddy#22](https://github.com/Drakosfire/DungeonMindBuddy/pull/22) — **MERGED** to `main` **2026-05-13T16:43:34Z** (merge commit **`64b7546dbf72bed6feb911408c7f28cec2d008fd`**; verified PR head **`1de5524e08b2f3b697794c6162a3b7a37e957c86`**): **thirteen-path allowlist** — `breadcrumb_query_run.py` (query-text-gated compact aliases; structural-token guard), `tests/test_breadcrumb_query_run_lexicon_records_jsonl.py`, `tests/test_cohort_baseline_run.py`, eval README, refreshed committed **`cohort_baseline_*`**, **`cohort_l3_ab_delta_*`**, **`cohort_l3_ab_question_delta_*`**. **`test_breadcrumb_query_run_lexicon_records_jsonl` 20**; **`test_cohort_baseline_run` 29**; `build_route_equivalence_manifests.py --check` OK; tight + natural + C1S13 cohort **`--check`** / **`--check-delta`** / **`--check-question-delta`** OK; question-delta summaries **0 regressed / 0 improved** on all three. **PR #12** unchanged. Round 1 **REQUEST_CHANGES** on structural final-segment alias risk; round 2 landed guard + direct test; **APPROVE** posted **COMMENTED**. Cost **`$0`**.
**L3 question deep-dive canvas presentation PR:** [DungeonMindBuddy#20](https://github.com/Drakosfire/DungeonMindBuddy/pull/20) — **MERGED** to `main` **2026-05-13T14:11:45Z** (merge commit **`bb19d22910c4fb8720704ad6469d35165620936e`**; verified PR head **`0f7d93cf26dcbfc71f6bdf771aa6bf543af84673`**): **five-path allowlist** — `cohort_l3_question_deep_dive_canvas_emit.py`, `tests/test_cohort_l3_question_deep_dive_canvas_emit.py`, three generated **`cohort-l3-ab-question-deep-dive*.canvas.tsx`** (Cursor-managed default). Cohort headline + **`failure_diagnostic_summary`**, per-card bucket/reasons/**`support_ratio_delta`**, compact baseline-vs-default must-hit grid for **`regressed`** / **`unchanged_fail`**, default-open **`unchanged_fail`**. Presentation-only — no cohort JSON, gold, or retriever changes. **`test_cohort_l3_question_deep_dive_canvas_emit` 3**; **`test_cursor_canvas_paths` 4**; three emitter regeneration runs OK; HANDOFF §7 heredoc smoke line-split in `review_external_pr.py verify` — parent **`python -c`** smoke on PR head OK. **PR #12** **`promotion_gate_candidate:none_found`** unchanged. Review **`APPROVE`** posted **`COMMENTED`** (self-review fallback, id **`4282442311`**). Cost **`$0`**.
**Cohort default baseline promotion PR:** [DungeonMindBuddy#19](https://github.com/Drakosfire/DungeonMindBuddy/pull/19) — **MERGED** to `main` **2026-05-13T03:20:11Z** (merge commit **`75996c52cb074f8c46d8e8615a422605e566c963`**; verified PR head **`010898348b9905b3917f56dc6a2235c3ec119411`**): **nine-path allowlist** — `cohort_baseline_run.py`, `tests/test_cohort_baseline_run.py`, `c1s13_holdout_l3_deep_dive_canvas_emit.py`, `tests/test_c1s13_holdout_l3_deep_dive_canvas_emit.py`, eval README, three committed **`cohort_baseline_*.json`**, two **`cohort_l3_ab_scenario_report_c1s13_v1_*.json`**. Default **`--write`/`--check`** is **equivalence-augmented**; legacy baseline behind **`--mode baseline`**; refreshed committed baselines + C1S13 scenario reports; holdout deep-dive emitter promoted-vs-legacy labels. **`test_cohort_baseline_run` 25**; **`test_c1s13_holdout_l3_deep_dive_canvas_emit` 2**; promoted **`--check`** trio + C1S13 **`--check-delta`** / **`--check-question-delta`** OK; legacy **`/tmp/`** smoke OK. **PR #12** **`promotion_gate_candidate:none_found`** still blocks **alias-saturation production promotion**; harness default ranking flags unchanged from PR #18. Review **`APPROVE`** posted **`COMMENTED`** (self-review fallback). Cost **`$0`**.
**Phase B producer provenance PR:** [DungeonMindBuddy#8](https://github.com/Drakosfire/DungeonMindBuddy/pull/8) — **MERGED** to `main` 2026-05-11T03:45Z (merge commit `adeb060911be35f4f477cb15eaf701ab7d409fbf`): committed `route_equivalence_longmont_c*_v1.jsonl` at **`schema_version` `0.3.0`** with **`route_equivalence_manifest_hash`**, **`producer_registry_path`** (workspace-relative POSIX), **`producer_registry_sha256`**; `build_route_equivalence_manifest` preimage per PLAN §6.2; loader + lexicon tests extended. No harness, cohort runner, shadow, gold, or baseline edits. Cost $0.
**A/B sprint L1 cohort baseline PR:** [DungeonMindBuddy#6](https://github.com/Drakosfire/DungeonMindBuddy/pull/6) — **MERGED** to `main` 2026-05-11T01:49Z (merge commit `9af4741a635125d3403d66a9f266564f25bad746`): `cohort_baseline_run.py`, manifest `cohorts/c1s1_to_c1s3_v1.json`, frozen curated baseline at ship time `artifacts/baselines/cohort_baseline_c1s1_to_c1s3_v1.json` (superseded as `--check` anchor by PR #7 v2), `tests/test_cohort_baseline_run.py`. L1 had no harness/shadow/producer/gold edits; PR #7 additively extended `breadcrumb_query_run.py` for L2 only.
**Status model:** keep exactly one phase marked as active at a time.

---

## Reanchor Block (fill first each session)

- [x] **Active phase:** `B` (Phase C **entry** PR #4–#5; **exit** L3 harness landed PR #9 — gated ranking flag + delta runner; **promotion** to default retrieval still open)
- [x] **Last green artifact (path):** PR #22 **default-equivalence alias safety** (2026-05-13): **`breadcrumb_query_run.py`** query-text-gated compact ranking aliases + **`_is_structural_route_alias`** guard; refreshed committed **`cohort_baseline_*`**, **`cohort_l3_ab_delta_*`**, **`cohort_l3_ab_question_delta_*`** + eval README; **`test_breadcrumb_query_run_lexicon_records_jsonl` 20**; **`test_cohort_baseline_run` 29**; producer **`--check`** + cohort **`--check`** / **`--check-delta`** / **`--check-question-delta`** OK on tight, natural, C1S13; question-delta **0 regressed / 0 improved** each. Stacked on PR #21 question-delta provenance + PR #19 default baseline. Cost **$0**.
- [x] **Open promotion-decision artifact:** **PR #12** alias-saturation canvas reports **`promotion_gate_candidate.status:none_found`** — the packaged alias-count threshold rule found **no** candidate; that is **prior measurement evidence**, not a red committed **`--check`** / **`--check-delta`** / **`--check-question-delta`** failure. It still leaves **alias-saturation / broader production-default** promotion **undecided** until criteria change or new evidence appears. **Separately:** C1S13 holdout **9/25** retrieval failures remain under falsification readouts — scene-beat expansion did not move failures; question-delta rows carry machine-classified failure buckets for triage.
- [x] **Blocker type:** `promotion/evidence-gap` (**not** ingestion-path missing-files)
- [x] **Next command to run:** **`PLAN-split-corpus…` § `execution_state.next_gate_command`** (full invariant shell + narrative). **Human/plan fork:** **promotion acceptance criteria** vs **wider falsification cohorts** vs **further gold audit/normalization** — corpus memory lane is unblocked for pilots C1S1–3, C1S13, C2S20.

---

## C1S13 immediate falsification/patch plan (9 fails; lexical pair first)

**Anchor artifact:** `evals/sentence_routing_retrieval_falsification/artifacts/baselines/cohort_l3_ab_question_delta_c1s13_v1.json` (`question_count: 25`; `failure_diagnostic_summary`: `missing_lexical_handle: 2`, `retriever_support_gap: 7`, `passed: 16`).

### Lane 1 — `missing_lexical_handle` (2), scope first

- [ ] **Target rows:** `morgue_combat_mechanical_prep`, `bonogo_poison_bite_sequence`.
- [ ] **Observed common failure:** `baseline_missing_route_substrings == ["sewer_meat_monster"]` and `with_equivalence_missing_route_substrings == ["sewer_meat_monster"]`; baseline and equivalence both unchanged.
- [ ] **Falsification check 1 (data presence):** confirm C1S13 records carry `Longmont Campaign/Campaign 1/NPCs/sewer_meat_monster/` route rows (already observed once; re-run in scripted probe before patch).
- [ ] **Falsification check 2 (query-side handle):** log route-token alias expansion for both questions and verify whether any compact alias that can hit "sewer monster" appears; if absent, classify as query-handle gap; if present, classify as ranking/score gap.
- [ ] **Patch candidate (narrow):** in `evals/sentence_routing_retrieval_falsification/breadcrumb_query_run.py`, extend compact alias emission for route-id tails to include guarded two-token noun phrases (for this case, equivalent of `sewer monster`) while preserving structural-token deny rules from PR #22.
- [ ] **Verification commands (must pass):**
  - `uv run pytest tests/test_breadcrumb_query_run_lexicon_records_jsonl.py -q`
  - `uv run python -m evals.sentence_routing_retrieval_falsification.cohort_baseline_run --manifest evals/sentence_routing_retrieval_falsification/cohorts/c1s13_v1.json --check-question-delta`

### Lane 2 — `retriever_support_gap` (7), grouped by root cause

- [ ] **Group A — low-context support + missing must-hits (3):** `stormspire_activity_arrival`, `meat_storage_strongholds_locations`, `shepherd_break_of_dawn_hook` (`context_support_ratio` below `min_context_support_ratio` and missing phrase-level must-hits).
- [ ] **Group B — route present, detail-level recall incomplete (3):** `wolf_killer_disambiguation`, `elite_guards_city_guards_disambiguation`, `necromancer_question_identity_trap` (route substrings matched; key disambiguating details still missing).
- [ ] **Group C — location roster/query-mode path (1):** `stormspire_who_shows_up_location_entity_list` (`missing_location_entity_summary` + `query_mode_mismatch`; ratio barely above threshold but entity roster incomplete).
- [ ] **Falsification check A/B:** per-group top-hit diff from baseline vs equivalence to confirm no ranking movement (`topk_units_swapped_*`/`full_units_swapped_*` empty) and classify as retrieval-support ceiling rather than alias regression.
- [ ] **Patch surfaces by group:**
  - Group A/B: `src/agent/session_memory_query.py` retrieval scoring and packet assembly (`--use-scene-beat-packets`) to improve support-unit capture, not alias count.
  - Group C: location-entity-list detection/aggregation path in `src/agent/session_memory_query.py` (`_is_location_entity_list_question` / location roster assembly).
- [ ] **Verification sequence:** rerun C1S13 question-delta check after each isolated patch; require bucket-count movement before taking next patch.

### Decision rule for this slice

- [ ] Do **not** reopen alias-saturation promotion logic in this slice; success condition is concrete movement on the 2 lexical-handle rows first, then measurable reduction of 7 support-gap rows by grouped root-cause work.

---

## Phase A — Deterministic guardrails

**Goal:** structural drift fails before LLM tuning.

- [x] Registry authority split gate green (`hub_path` campaign authority, `setting_hub_path` world fallback).
- [x] Remote manifest campaign IDs normalized (`longmont-cN` for campaign rows).
- [x] Location hierarchy contract encoded in relevant gold scenarios (structural).
- [x] Alignment audit target green:
  - `uv run python scripts/audit_world_campaign_alignment.py` -> `World/Campaign alignment audit: PASS` (2026-05-10).

**Evidence**

- Last green audit log: `World/Campaign alignment audit: PASS\nChecked 1 manifest(s) and 5 breadcrumb natural gold file(s).` (`uv run python scripts/audit_world_campaign_alignment.py`, 2026-05-10).
- Remaining A-phase violations: none for the audit's structural contract.

**Flagged follow-up (not a Phase A blocker):**

- Content quality of `location_hierarchy_equivalences` in `evals/sentence_routing_retrieval_falsification/gold/breadcrumb_query_natural_c1s13_v1.json`: **PR #15** corrected **Wolf** / **Mossglade** mis-mappings; other rows should still be reviewed when expanding scenarios. The structural audit only checks form (non-empty, key intersections), not full semantic coverage. Tracked in `Backlog.md` under "C1S13 hierarchy content audit". Do not block Phase B on this.

---

## Phase B — Dynamic lexical artifact generation

**Goal:** lexical match inventory derives from ingestion outputs.

- [x] Lexical artifact schema defined and documented (`src/lexicon_phase_b/schemas.py::RouteEquivalenceRecord`, **`schema_version` `0.3.0`** on committed JSONL after PR #8; `0.2.0` lineage via PR #2).
- [x] Generator consumes ingestion outputs with route/provenance fields (`src/lexicon_phase_b/route_equivalence_manifest.py::build_route_equivalence_manifest` reads `_npc_registry.json` via `src/contracts/npc_registry.py`).
- [x] Generation is deterministic for fixed inputs (byte-stable output) — `tests/lexicon_phase_b/test_route_equivalence_artifacts_byte_stable.py`; command: `uv run pytest tests/lexicon_phase_b/test_route_equivalence_artifacts_byte_stable.py -q` -> `10 passed` (post-PR #8 `main`, 2026-05-11).
- [x] Artifact output path standardized and documented — canonical dir `evals/sentence_routing_retrieval_falsification/artifacts/lexicon/`; documented in `evals/sentence_routing_retrieval_falsification/README.md` under `Route equivalence manifests (Phase B)`.

**Evidence**

- Schema + builder: `src/lexicon_phase_b/schemas.py`, `src/lexicon_phase_b/route_equivalence_manifest.py`.
- Committed artifacts: `evals/sentence_routing_retrieval_falsification/artifacts/lexicon/route_equivalence_longmont_c1_v1.jsonl`, `route_equivalence_longmont_c2_v1.jsonl` (PR #3).
- CLI: `scripts/build_route_equivalence_manifests.py` (`--write`, `--check`, `--out-dir`).
- Tests: `tests/lexicon_phase_b/test_route_equivalence_manifest.py`, `test_route_id_path_shapes.py`, `test_route_equivalence_record_defaults.py`, `test_route_equivalence_entity_kind_inference.py`, `test_route_equivalence_artifacts_byte_stable.py` (byte match + real-registry path-shape assertions).
- Lexicon suite: `uv run pytest tests/lexicon_phase_b/ -q` -> `25 passed` (post-PR #8 `main` at `adeb060`, 2026-05-11).
- Token-resolution regression guard: `uv run pytest tests/test_token_resolution_resolver.py tests/test_token_resolution_contracts.py tests/test_benchmark_lexicon_seeds.py -q` -> `28 passed` (unchanged surface).
- Determinism check: `uv run python scripts/build_route_equivalence_manifests.py --check` -> `OK` both artifacts (2026-05-10).

**Evidence (producer provenance — PR #8, merge commit `adeb060911be35f4f477cb15eaf701ab7d409fbf`)**

- Schema + builder: `src/lexicon_phase_b/schemas.py` (`RouteEquivalenceRecord` defaults `0.3.0`; required `producer_registry_path`, `producer_registry_sha256`, `route_equivalence_manifest_hash`); `src/lexicon_phase_b/route_equivalence_manifest.py` (`_manifest_hash_preimage`, `build_route_equivalence_manifest` assigns same manifest hash to every edge after registry path/sha256 materialization); `src/lexicon_phase_b/route_equivalence_loader.py` admits `0.3.0`.
- Committed artifacts: `evals/sentence_routing_retrieval_falsification/artifacts/lexicon/route_equivalence_longmont_c1_v1.jsonl`, `route_equivalence_longmont_c2_v1.jsonl` — one distinct `route_equivalence_manifest_hash` per file; workspace-relative `producer_registry_path`; lowercase hex64 `producer_registry_sha256`.
- Tests: `tests/lexicon_phase_b/test_route_equivalence_manifest.py` gains `test_manifest_hash_preimage_changes_on_semantic_mutation`; `test_route_equivalence_artifacts_byte_stable.py` extended (per-file hash constancy + byte match); loader + record-defaults updated.
- Parent §7 on PR head `91fb12ee`: lexicon **25**; byte-stable **10**; loader **6**; manifest **4**; record defaults **1**; `build_route_equivalence_manifests.py --check` OK both; breadcrumb harness **12**; cohort **13**; `cohort_baseline_run --check` OK v2; JSONL probes: `manifest_hashes 1`, `schema 0.3.0`, `c1_registry_sha256_distinct 1`, `producer_registry_path corpus/eldyrwild-markdown/Longmont Campaign/Campaign 1/_npc_registry.json`.
- Review: APPROVE -> COMMENTED self-review (`4260634217`). Non-blocking follow-up: tighten preimage-sensitivity test to hold registry bytes constant (PR inline comment).

---

## Phase C — Retriever wiring (existing retriever, dynamic source)

**Goal:** retriever uses generated lexical artifact as primary source.

**Status:** **entry landed** (PR #4). **Exit — gated wiring landed** (PR #9): `--use-route-equivalence-for-ranking` augments ranking from loaded equivalence records; **default** path unchanged (v2 baseline byte-stable). **Promotion** (default flip, static seeds fallback-only) **not** landed — delta shows tight-cohort regressions under the flag; **PR #12** adds alias-saturation / `threshold_scan` evidence showing `promotion_gate_candidate: none_found` for the packaged rule (promotion still blocked, now with explicit scan output).

- [x] **Entry:** harness consumes generated artifact behind explicit flag, shadow-only; per-scenario `shadow_route_equivalences` (`dmb_route_equivalence_shadow_v1`) emitted alongside `shadow_token_resolution` (PR #4).
- [x] **Entry safety:** byte-identity-when-flag-unset and load-failure-emits-error tested at the harness boundary, not just the loader (PR #4 round 2; the round-1 gap that became the rubric bullet "test the boundary that owns the rubric").
- [x] **Exit (gated):** harness wires equivalence-derived `query_token_aliases` into retrieval when `--use-route-equivalence-for-ranking` is set (**PR #9**); cohort `--mode both` + committed L3 delta JSON; canvas skip argv derived from `scenario_id`.
- [ ] Static/hand-seeded lexical source moved to fallback mode only.
- [ ] Deterministic test proves retrieval runs with generated-only lexical source.
- [x] Failure mode diagnostics distinguish "missing lexical handle" vs retriever bug (**PR #16** — committed question-delta `failure_diagnostic` buckets + `failure_diagnostic_summary`; default retrieval unchanged).

**Evidence (entry — PR #4, merge commit `21e84392`)**

- New code: `src/lexicon_phase_b/route_equivalence_loader.py` (pure JSONL → `RouteEquivalenceRecord` loader, exported via `src/lexicon_phase_b/__init__.py`); `evals/sentence_routing_retrieval_falsification/route_equivalence_shadow.py` (per-scenario `dmb_route_equivalence_shadow_v1` payload builder); `--route-equivalence-jsonl` (repeatable) CLI flag on `evals/sentence_routing_retrieval_falsification/breadcrumb_query_run.py`.
- Loader tests: `tests/lexicon_phase_b/test_route_equivalence_loader.py`. `uv run pytest tests/lexicon_phase_b/ -q` -> `17 passed` on post-PR #4 `main`.
- Harness-boundary tests added round 2 in `tests/test_breadcrumb_query_run_lexicon_records_jsonl.py`:
  - `test_route_equivalence_flag_is_additive_only_at_harness_boundary` — runs `breadcrumb_query_run` twice (with and without the flag) via subprocess and asserts byte-identity for all non-`shadow_route_equivalences` fields.
  - `test_route_equivalence_load_failure_emits_error_payload_and_run_survives` — points the flag at a missing path, asserts a structured `error_payload` is emitted on every scenario row and the run does not raise.
- `uv run pytest tests/test_breadcrumb_query_run_lexicon_records_jsonl.py -q` -> `10 passed` on post-PR #4 `main`.
- Determinism check unchanged: `uv run python scripts/build_route_equivalence_manifests.py --check` -> `OK` for both manifests.

**Evidence (provenance hardening — PR #5, merge commit `40be747a`)**

- New helper: `evals/sentence_routing_retrieval_falsification/route_equivalence_shadow.py::_workspace_relative_posix(path, workspace_root)` — renders `path.resolve().relative_to(workspace_root.resolve()).as_posix()` with a defensive `ValueError -> path.name` fallback.
- API change: `build_route_equivalence_shadow_payload` now requires a `workspace_root: Path` kwarg (no default). Caller audit: only two code call sites (the harness and the four updated unit tests); both passed in-PR.
- Harness wiring: `evals/sentence_routing_retrieval_falsification/breadcrumb_query_run.py` defines `_HARNESS_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]` and forwards it to the payload builder.
- New harness-boundary test in `tests/test_breadcrumb_query_run_lexicon_records_jsonl.py`: `test_route_equivalence_source_paths_are_workspace_relative_and_cwd_invariant` spawns `breadcrumb_query_run` from `_REPO_ROOT` and from `_REPO_ROOT / "tests"` via `uv run --directory _REPO_ROOT …`, asserts both runs return exit 0, and compares the **full** `shadow_route_equivalences` payload (not just `source_paths`) for byte-identity. Smoke step in §7 also prints the expected workspace-relative POSIX list.
- `uv run pytest tests/test_breadcrumb_query_run_lexicon_records_jsonl.py -q` -> `11 passed` on post-PR #5 `main` (10 -> 11 from the new test).
- `uv run pytest tests/lexicon_phase_b/ -q` -> `22 passed` (unchanged from main; PR #5 did not touch producer-side).
- Determinism check unchanged: `uv run python scripts/build_route_equivalence_manifests.py --check` -> `OK` for both manifests.

**Evidence (A/B sprint L1 — PR #6, merge commit `9af4741a`)**

- New harness: `evals/sentence_routing_retrieval_falsification/cohort_baseline_run.py` — `--write` / `--check`, drives `breadcrumb_query_run --retrieval-only` with `--skip-*-canvas-refresh` and repeatable `--route-equivalence-jsonl` from the cohort manifest.
- Manifest: `evals/sentence_routing_retrieval_falsification/cohorts/c1s1_to_c1s3_v1.json` (`dmb_breadcrumb_query_cohort_manifest_v1`; scenarios `c1s1`, `c1s2`, `c1s3`).
- Frozen baseline: `evals/sentence_routing_retrieval_falsification/artifacts/baselines/cohort_baseline_c1s1_to_c1s3_v1.json` (`dmb_breadcrumb_query_cohort_summary_v1`).
- Tests: `tests/test_cohort_baseline_run.py` -> `9 passed` on post-PR #6 `main`; includes `test_cohort_baseline_run_write_is_byte_identical_across_cwds` (subprocess CWD harness on full curated JSON).
- `uv run python -m evals.sentence_routing_retrieval_falsification.cohort_baseline_run --check` -> `OK` committed baseline path.
- Parent §7 on PR head `06280c87`: fresh `--write` to `/tmp/...` was **BYTE-IDENTICAL** to committed baseline via `diff -u`; `git status --short (no stray canvas file churn)` empty.

**Evidence (A/B sprint L2 — PR #7, merge commit `0036df30`)**

- Harness: additive `expected_route_substring_breakdown` on each natural-benchmark row in `evals/sentence_routing_retrieval_falsification/breadcrumb_query_run.py` (reuses `hits_cover_expected_routes`); new harness test `test_expected_route_substring_breakdown_is_consistent_with_violations`.
- Cohort runner: `evals/sentence_routing_retrieval_falsification/cohort_baseline_run.py` — `_normalize_substring_to_slug`, `_equivalence_can_rescue`, `_compute_recall_via_equivalence`, `_aggregate_question_breakdowns`; schema `dmb_breadcrumb_query_cohort_summary_v2`; default baseline `artifacts/baselines/cohort_baseline_c1s1_to_c1s3_v2.json` (v1 removed).
- Tests: `uv run pytest tests/test_cohort_baseline_run.py -q` -> `13 passed`; combined with lexicon + breadcrumb harness -> `47 passed`; `cohort_baseline_run --check` -> `OK` v2 path; tight cohort smoke: all `recall_via_equivalence: null`, aggregate `min/mean/max: null`.
- `uv run pytest tests/test_breadcrumb_query_run_lexicon_records_jsonl.py -q` -> `12 passed` on post-PR #7 `main`.

**Evidence (Phase C exit / A/B L3 — PR #9, merge commit `976512e94d`)**

- Harness: `breadcrumb_query_run.py` — `--use-route-equivalence-for-ranking`; when set with loaded records, deep-copies scenario and appends equivalence-derived strings to `query_spec.query_token_aliases` before `natural_retrieval_bundle`; row field `ranking_augmented_by_equivalences`.
- Cohort: `cohort_baseline_run.py` — `--mode baseline|with-equivalence|both`; `--write-delta` / `--check-delta`; `run_one_scenario` emits `--skip-<scenario_id>-canvas-refresh` from manifest row (no hardcoded c1s1/c1s2/c1s3 triple).
- Committed delta: `evals/sentence_routing_retrieval_falsification/artifacts/baselines/cohort_l3_ab_delta_c1s1_to_c1s3_v1.json` — `schema_id` `dmb_breadcrumb_query_cohort_l3_delta_v1`; per-scenario `baseline_all_ok` vs `with_equivalence_all_ok`; `delta_summary` includes `scenarios_regressed: 2`, `with_equivalence_all_ok_count: 1`, `baseline_all_ok_count: 3` (tight cohort).
- Tests: `test_use_route_equivalence_for_ranking_flag_is_additive_only_at_harness_boundary`; `test_run_one_scenario_skip_flag_is_derived_from_scenario_id`; `test_mode_both_write_delta_schema`; `uv run pytest tests/test_cohort_baseline_run.py -q` -> `15 passed`; combined lexicon + both harness files -> `52 passed` arithmetic check on post-PR #9 `main`.
- Regression: `cohort_baseline_run --check` OK v2; `cohort_baseline_run --check-delta` OK committed delta; byte-identity default `--write --baseline` vs `cohort_baseline_c1s1_to_c1s3_v2.json` (use boolean `--write` + `--baseline <path>`, not `--write <path>`).
- Review: APPROVE -> COMMENTED self-review (`4260705957`). Cost $0.
- **Evidence (L3 per-question deep-dive diagnostics — PR #10, merge commit `c75c3f6b62`)**
- Harness/cohort: `cohort_baseline_run.py` adds deterministic per-question contract `--write-question-delta` / `--check-question-delta`; committed artifact `artifacts/baselines/cohort_l3_ab_question_delta_c1s1_to_c1s3_v1.json` (`schema_id` `dmb_breadcrumb_query_cohort_l3_question_delta_v1`) with `question_count: 44` and summary buckets (`regressed:2`, `improved:0`, `unchanged_pass:42`, `unchanged_fail:0`).
- Canvas emitter: new `cohort_l3_question_deep_dive_canvas_emit.py` writes `cohort-l3-ab-question-deep-dive.canvas.tsx`; marker smoke confirms `BEGIN GENERATED` / `END GENERATED`.
- Tests: `uv run pytest tests/test_cohort_baseline_run.py -q` -> `17 passed`; `uv run pytest tests/test_cohort_l3_question_deep_dive_canvas_emit.py -q` -> `2 passed`; plus lexicon 25 and breadcrumb harness 12 as unchanged lanes.
- Review: single round; APPROVE -> COMMENTED self-review (`4264759583`). Cost $0 (retrieval-only + pytest).

**Evidence (L3 question-delta failure diagnostics — PR #16, merge commit `7978cd06`)**

- Harness/cohort: `cohort_baseline_run.py` adds `_classify_question_delta_failure` with per-question `failure_diagnostic` and top-level `failure_diagnostic_summary`; regenerated committed `cohort_l3_ab_question_delta_c1s1_to_c1s3_v1.json`, `cohort_l3_ab_question_delta_natural_v1.json`, and `cohort_l3_ab_question_delta_c1s13_v1.json`.
- Tests: `uv run pytest tests/test_cohort_baseline_run.py -q` -> `22 passed`; `uv run pytest tests/test_cohort_l3_question_deep_dive_canvas_emit.py tests/test_cohort_l3_alias_saturation_canvas_emit.py -q` -> `6 passed`; lexicon + breadcrumb harness -> `37 passed`; `--check-question-delta` trio OK on tight/natural/C1S13 manifests.
- Readout: tight summary `regressed:2 improved:0 unchanged_pass:42 unchanged_fail:0`; natural `regressed:0 improved:1 unchanged_pass:7 unchanged_fail:4`; C1S13 `regressed:4 improved:2 unchanged_pass:12 unchanged_fail:7`; failure buckets populated on all three artifacts.
- Review: round 1 REQUEST_CHANGES on route-loss count comparison (`4275322528`); round 2 APPROVE -> COMMENTED self-review (`4275831033`). Cost $0.

---

## Phase D — Holdout validation

**Goal:** prove new-session retrieval works without session-specific tuning.

- [ ] Holdout recap/session selected (not used to tune lexical rules).
- [ ] Full chain run: ingest -> lexical artifact generation -> retrieval benchmark.
- [ ] Required route/context gates pass on holdout.
- [ ] No session-specific prompt/gold hardcoding added for holdout.

**Evidence**

- Holdout run artifact(s): `...`
- Pass/fail summary: `...`
- One failure sample + one success sample noted: `...`

---

## Phase E — All-sessions operational run

**Goal:** campaign-wide ingest + retrieval validation is repeatable.

- [ ] Backfill run plan defined for Campaign 1 and Campaign 2 session sets.
- [ ] Cohort summaries emitted with gate and cost telemetry.
- [ ] CI/manual gate command documented and runnable.
- [ ] "How to run from scratch" section documented in one canonical place.

**Evidence**

- Cohort summary artifact path(s): `...`
- Operational run command(s): `...`
- Final readiness verdict: `...`

---

## Cost & Drift Notes (update each cohort)

- Previous cohort cost baseline: `...`
- Current cohort cost: `...`
- Regression flag (`>=1.5x`): `yes | no`
- Notable drift notes: `No new cost-bearing cohort run in this checklist update; this was a structural audit + registry-hardening pass.`

---

## Session Log (append newest first)

### 2026-05-14 (UTC) — twenty-sixth entry, PR #25 Prime-Agent PR-A — canonical `src/session_memory/` package

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (`M2: in_progress`, `M3: complete`, `M4: not_started`).
- **Structural layering:** deterministic breadcrumb → session-memory record pipeline (`capture`, `breadcrumb_smoke`, `breadcrumb_normalize`) now lives under **`src/session_memory/`**; **`evals/sentence_routing_retrieval_falsification/`** copies are **compatibility shims** re-exporting from `src`. Landed commit **`c71d438989a223a201de55b56e4cb423eae59ccf`**.
- **Production scripts:** **`scripts/materialize_session_memory.py`** and **`scripts/rebuild_breadcrumb_from_session_memory.py`** import from **`src.session_memory`** (no direct `evals` imports in materialize).
- **Verification:** `uv run pytest tests/test_session_memory_canonical_location.py` + capture/smoke/natural/session_memory_query + breadcrumb harness slices **green**; **`materialize_session_memory.py --all-blessed --check`** OK; default **`cohort_baseline_run --check`** OK.
- **Super-plan:** [PLAN-split-corpus-retrieval-to-autonomous-demo.md](PLAN-split-corpus-retrieval-to-autonomous-demo.md) bumped to **v32** with changelog + `integration_notes` bullet; handoff **`https://github.com/Drakosfire/DungeonMindBuddy/commit/45d1e37ff31d99e499af0ec23b0ac73d5f0d2d9f`** ([GitHub PR #24](https://github.com/Drakosfire/DungeonMindBuddy/pull/24)).
- **Cost:** **`$0`** (no LLM cohort).

### 2026-05-13 (UTC) — twenty-fifth entry, C1S13 nine-failure falsification/patch plan staged

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (`M2: in_progress`, `M3: complete`).
- Added an explicit **C1S13 immediate falsification/patch plan** section to this checklist, anchored to committed `cohort_l3_ab_question_delta_c1s13_v1.json` evidence (`missing_lexical_handle:2`, `retriever_support_gap:7`, `passed:16`).
- Plan shape is deliberate: **two `sewer_meat_monster` lexical-handle rows first**, then seven support-gap rows grouped by mechanism (low-support, detail recall, location-entity query-mode path), with concrete code surfaces and verification commands.
- Reanchor semantics unchanged: PR #12 `promotion_gate_candidate:none_found` remains a promotion-decision artifact, not a committed benchmark red gate.
- **Cost:** **`$0`** (documentation/planning update only; no new cohort run in this entry).

### 2026-05-13 (UTC) — twenty-fourth entry, Reanchor wording (PR #12 `none_found` is artifact, not benchmark red)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (`M2: in_progress`, `M3: complete`).
- Doc sync only: Reanchor bullet relabeled **Current blocking red gate** → **Open promotion-decision artifact**; clarified that **`promotion_gate_candidate.status:none_found`** reflects the packaged alias-threshold scan (no candidate), **not** a failing committed cohort check. C1S13 **9/25** holdout falsification remains a separate signal from PR #12.
- PLAN **v30**: changelog + Current state snapshot bullets aligned with the same distinction.
- **Cost:** **`$0`**.

### 2026-05-13 (UTC) — twenty-third entry, PR #22 merged + atomic doc-sync (default-equivalence alias safety baseline)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (`M2: in_progress`, `M3: complete`).
- What turned green: [PR #22](https://github.com/Drakosfire/DungeonMindBuddy/pull/22) **MERGED** to `main` (merge commit **`64b7546dbf72bed6feb911408c7f28cec2d008fd`**, **2026-05-13T16:43:34Z**; verified PR head **`1de5524e08b2f3b697794c6162a3b7a37e957c86`**): **thirteen-path allowlist** — `breadcrumb_query_run.py`, `tests/test_breadcrumb_query_run_lexicon_records_jsonl.py`, `tests/test_cohort_baseline_run.py`, `evals/sentence_routing_retrieval_falsification/README.md`, refreshed committed **`cohort_baseline_*`**, **`cohort_l3_ab_delta_*`**, **`cohort_l3_ab_question_delta_*`**.
- Review-loop tooling notes: round 1 **REQUEST_CHANGES** on `_compact_aliases_for_route_id` possibly emitting structural final segments for malformed route IDs (COMMENTED self-review fallback). Round 2 added **`_STRUCTURAL_ROUTE_ALIAS_TOKENS`** / **`_is_structural_route_alias`** + **`test_compact_aliases_for_route_id_blocks_structural_segments`**; **APPROVE** posted **COMMENTED** (review id **4283581214**).
- Pre-merge verification: `test_breadcrumb_query_run_lexicon_records_jsonl` **20** passed; `test_cohort_baseline_run` **29** passed; `build_route_equivalence_manifests.py --check` OK; tight + natural + C1S13 cohort **`--check`** / **`--check-delta`** / **`--check-question-delta`** OK; question-delta readouts **0 regressed / 0 improved** on all three manifests.
- **Cost:** **`$0`** (deterministic harness + cohort slice).
- PLAN v29 **`github-pr-22`** + integration note + `next_gate_command` narrative; delivery evidence archived **`https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46`**; Reanchor **Last green** → PR #22; super-plan pointer **version 29**.
- What stayed open: **PR #12** **`promotion_gate_candidate:none_found`** unchanged; alias safety removes default-lane ranking regressions but does not assert equivalence **helps** vs neutral.
- Next single action: same strategic fork — promotion acceptance criteria vs wider falsification cohorts vs further gold audit — with default equivalence lane now **query-text-gated** at the harness.

### 2026-05-13 (UTC) — twenty-second entry, PR #21 merged + atomic doc-sync (question-delta `scenario_level_delta_path`)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (`M2: in_progress`, `M3: complete`).
- What turned green: [PR #21](https://github.com/Drakosfire/DungeonMindBuddy/pull/21) **MERGED** to `main` (merge commit **`eabd3a83024b9cabe4a07cc22e4f072512730096`**, **2026-05-13T15:23:54Z**; verified PR head **`075ced328c59de89dfc47eeac7fe2ee7402fa93c`**): **four-path allowlist** — `cohort_baseline_run.py`, `tests/test_cohort_baseline_run.py`, **`cohort_l3_ab_question_delta_c1s13_v1.json`**, **`cohort_l3_ab_question_delta_natural_v1.json`**.
- Pre-merge verification: `test_cohort_baseline_run` **29** passed; C1S13 + natural + default **`--check-question-delta`** OK; re-review round added natural committed regeneration after first-round natural **`MISMATCH`**.
- **Cost:** **`$0`** (deterministic cohort harness slice).
- **Review:** operator merge after **REQUEST_CHANGES** resolved (natural baseline included).
- PLAN v28 **`github-pr-21`** + integration note; **`github-pr-20`** judgment note updated (no longer “pending PR #21”); PR #21 delivery evidence archived **`https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46`**; `next_gate_command` narrative gains PR #21 merge line + cohort test count **29**.
- What stayed open: **PR #12** **`promotion_gate_candidate:none_found`** unchanged.
- Next single action: same strategic fork — promotion acceptance criteria vs wider falsification cohorts vs further gold audit — with question-delta pointers now manifest-consistent on C1S13 and natural.

### 2026-05-13 (UTC) — twenty-first entry, PR #20 merged + atomic doc-sync (L3 deep-dive canvas presentation)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (`M2: in_progress`, `M3: complete`).
- What turned green: [PR #20](https://github.com/Drakosfire/DungeonMindBuddy/pull/20) **MERGED** to `main` (merge commit **`bb19d22910c4fb8720704ad6469d35165620936e`**, **2026-05-13T14:11:45Z**; verified PR head **`0f7d93cf26dcbfc71f6bdf771aa6bf543af84673`**): **five-path allowlist** — `cohort_l3_question_deep_dive_canvas_emit.py`, `tests/test_cohort_l3_question_deep_dive_canvas_emit.py`, three generated **`cohort-l3-ab-question-deep-dive*.canvas.tsx`** (Cursor-managed default).
- Pre-merge verification: `test_cohort_l3_question_deep_dive_canvas_emit` **3** passed; `test_cursor_canvas_paths` **4** passed; three emitter regeneration module runs exit **0**; C1S13 canvas smoke via one-line **`python -c`** (HANDOFF §7 heredoc line-split in `review_external_pr.py verify`).
- **Cost:** **`$0`** (presentation-only; no LLM cohort run).
- **Review:** **APPROVE** posted **`COMMENTED`** (self-review fallback, id **`4282442311`**).
- PLAN v27 **`github-pr-20`** + integration note; PR #20 delivery evidence archived **`https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46`**; `next_gate_command` narrative gains PR #20 merge line.
- What stayed open: **PR #12** **`promotion_gate_candidate:none_found`** unchanged; **PR #21** handoff remains for C1S13 **`scenario_level_delta_path`** data fix (separate from canvas presentation).
- Next single action: same strategic fork — promotion acceptance criteria vs wider falsification cohorts vs further gold audit — with L3 review canvases now carrying headline + diagnostic presentation.

### 2026-05-13 (UTC) — twentieth entry, PR #19 merged + atomic doc-sync (cohort default baseline promotion)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (`M2: in_progress`, `M3: complete`).
- What turned green: [PR #19](https://github.com/Drakosfire/DungeonMindBuddy/pull/19) **MERGED** to `main` (merge commit **`75996c52cb074f8c46d8e8615a422605e566c963`**, **2026-05-13T03:20:11Z**; verified PR head **`010898348b9905b3917f56dc6a2235c3ec119411`**): **nine-path allowlist** — `cohort_baseline_run.py`, `tests/test_cohort_baseline_run.py`, `c1s13_holdout_l3_deep_dive_canvas_emit.py`, `tests/test_c1s13_holdout_l3_deep_dive_canvas_emit.py`, eval README, three committed **`cohort_baseline_*.json`**, two **`cohort_l3_ab_scenario_report_c1s13_v1_*.json`**.
- Pre-merge verification: `test_cohort_baseline_run` **25** passed; `test_c1s13_holdout_l3_deep_dive_canvas_emit` **2** passed; promoted-default cohort **`--check`** on tight/natural/C1S13 OK; C1S13 **`--check-delta`** / **`--check-question-delta`** OK; legacy **`--mode baseline`** write/check to **`/tmp/cohort_baseline_c1s13_legacy_smoke.json`** OK; **`c1s13_holdout_l3_deep_dive_canvas_emit`** module run OK.
- **Cost:** **`$0`** (retrieval-only deterministic slice).
- **Review:** **APPROVE** posted **`COMMENTED`** (self-review fallback).
- PLAN v26 **`github-pr-19`** + integration note; PR #19 delivery evidence archived **`https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46`**; `next_gate_command` gains holdout emitter + pytest hook.
- What stayed open: **PR #12** **`promotion_gate_candidate:none_found`** still blocks **alias-saturation production promotion**; cohort harness default lane is now **equivalence-on by policy** — do not conflate the two forks in narrative.
- Next single action: same strategic fork — promotion acceptance criteria vs wider falsification cohorts vs further gold audit — with cohort default baseline now encoding equivalence summaries.

### 2026-05-13 (UTC) — nineteenth entry, PR #18 merged + atomic doc-sync (scene-beat packet retrieval)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (`M2: in_progress`, `M3: complete`).
- What turned green: [PR #18](https://github.com/Drakosfire/DungeonMindBuddy/pull/18) **MERGED** to `main` (merge commit **`545bd08892481ef2169deabaa4b1739ea77d46ba`**, **2026-05-13T01:40:16Z**; verified head **`efd2807d902fbdaac911d762efbdbad82ea2246e`**): **eight-path allowlist** — `session_memory_query.py`, `breadcrumb_query_grader.py`, `breadcrumb_query_run.py`, `cohort_baseline_run.py`, eval README, three test modules.
- Pre-merge verification: `test_session_memory_query` OK; `test_breadcrumb_query_run_lexicon_records_jsonl` + `test_cohort_baseline_run` OK; `materialize_session_memory.py --all-blessed --check` OK; cohort `--check` + C1S13 `--check-question-delta` OK; HANDOFF §7 **heredoc** blocks executed manually (automation line-split); temp **`/tmp/cohort_l3_scene_packet_question_delta_c1s13_v1.json`** shows **`scene_beat_packet_summary`** with **`questions_with_packet_units_added` 21**, **`total_packet_units_added` 90**, populated **`packet_beat_ids`**, and **`stormspire_activity_arrival`** packet fields (**`beat_id`**, **`score`**, **`first_pass_unit_ids`**, **`packet_unit_ids`**).
- **Cost:** **`$0`** (retrieval-only deterministic slice).
- **Review:** **APPROVE** posted **`COMMENTED`** (self-review fallback).
- PLAN v25 **`github-pr-18`** + integration note; PR #18 delivery evidence archived **`https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46`**.
- What stayed open: default-equivalence ranking flip still blocked (**PR #12** **`promotion_gate_candidate:none_found`**); packet lane proves telemetry, not promotion by itself.
- Next single action: same fork as prior — promotion acceptance criteria vs wider falsification cohorts vs further gold audit — now with packet contribution readouts on temp scene-beat question-delta.

### 2026-05-12 (UTC) — eighteenth entry, PR #17 merged + atomic doc-sync (candidate scene-beat rebenchmark wiring)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (`M2: in_progress`, `M3: complete`).
- What turned green: [PR #17](https://github.com/Drakosfire/DungeonMindBuddy/pull/17) **MERGED** to `main` (merge commit **`28e98a89e591e7203d0b163d2ab445ac11509995`**, **2026-05-12T22:14:57Z**; verified head **`32727f69693b66eb10cd4c4be94e3115763f43c4`**): **eleven-path allowlist** — `scene_beat_memory.py`, beat compile helper, `session_memory_query.py` same-beat expansion, breadcrumb harness flags, cohort scene-beat question-delta schema, README + tests.
- Pre-merge verification: scene-beat + session-memory tests **12**; breadcrumb harness **13**; cohort tests **23**; corpus memory **`--all-blessed --check` OK**; cohort **`--check`** + C1S13 **`--check-question-delta` OK**; temp scene-beat question-delta smoke OK.
- **Load-bearing readout:** temp C1S13 scene-beat question-delta summary **improved 0 / regressed 0 / unchanged_pass 16 / unchanged_fail 9**; beat-enriched meta **`record_count` 63**, **`records_with_beat_id` 62**, **`beat_count` 12**; failure buckets **`passed` 16**, **`missing_lexical_handle` 2**, **`retriever_support_gap` 7**.
- **Cost:** live unit-annotation smoke **~$0.15** (within prior C1S13 annotation envelope); default retrieval / committed **`cohort_l3_ab_*`** lanes **$0**.
- **Review:** final round **REQUEST_CHANGES** on stale PR-body paste only; merged by operator request after verify green; review ids **`4276161552`**, **`4276396966`**, **`4276504774`**, **`4276596681`** (**`COMMENTED`** fallback).
- PLAN v24 **`github-pr-17`** + integration note; PR #17 delivery evidence archived **`https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46`**.
- What stayed open: default-equivalence ranking flip still blocked (**PR #12** **`promotion_gate_candidate:none_found`**); static-seed fallback-only mode; generated-only retrieval proof test.
- Next single action: use committed failure buckets + negative scene-beat readout to decide promotion acceptance criteria vs wider falsification cohorts vs further gold audit/normalization.

### 2026-05-12 (UTC) — seventeenth entry, corpus session-memory promotion (pilot breadcrumbs + `_session_memory`)

- What turned green: blessed pilot breadcrumbs and committed session-memory indexes under `corpus/eldyrwild-markdown/Longmont Campaign/Campaign {1,2}/Session Recaps/{_breadcrumbed,_session_memory}/`; `scripts/materialize_session_memory.py --all-blessed --check` OK; cohort manifests `c1s1_to_c1s3_v1`, `c1s13_v1`, `natural_v1` reference corpus JSONL; frozen baselines refreshed; eval `artifacts/*_norm_smoke.records_meta.*` duplicates retired.
- C1S13 before/after: eval `c1s13_norm_smoke` meta **`records_with_routes` 0** / cohort baseline **0/25** pass → corpus memory meta **`records_with_routes` 56** / frozen baseline **16/25** pass; question-delta summary **regressed 4 / improved 2 / unchanged_pass 12 / unchanged_fail 7** (was **unchanged_fail 25** saturation on routeless records).
- Verification: `uv run pytest tests/test_corpus_writer.py tests/test_cohort_baseline_run.py tests/lexicon_phase_b/ tests/test_breadcrumb_query_run_lexicon_records_jsonl.py -q` **118 passed**; cohort `--check` on `c1s1_to_c1s3_v1`, `c1s13_v1`, `natural_v1` OK; C1S13 `--check-delta` / `--check-question-delta` OK. Cost **$0**.

### 2026-05-12 (UTC) — seventeenth entry, PR #16 merged + atomic doc-sync (L3 question-delta failure diagnostics)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (`M2: in_progress`, `M3: complete`).
- What turned green: [PR #16](https://github.com/Drakosfire/DungeonMindBuddy/pull/16) **MERGED** to `main` (merge commit **`7978cd06151e6104fe064eba2e4c0fed1bb9a8f3`**, **2026-05-12T20:24:05Z**; verified head **`e110be86a423488d3ddd366af3d35e18f5817650`**): **six-path allowlist** — `cohort_baseline_run.py`, cohort tests, eval README, regenerated tight/natural/C1S13 question-delta JSON. Adds per-question **`failure_diagnostic`** + top-level **`failure_diagnostic_summary`** with closed buckets; round 2 fixes route-loss regression via explicit **`lost_route_substrings`**.
- Pre-merge verification: `test_cohort_baseline_run` **22**; canvas compatibility **6**; lexicon + breadcrumb harness **37**; question-delta regenerate + **`--check-question-delta`** trio **OK**; readout covers all three committed artifacts.
- **Cost:** **`$0`** (retrieval-only + pytest).
- **Review:** round 1 REQUEST_CHANGES (`4275322528`); round 2 APPROVE posted **`COMMENTED`** (self-review fallback, id **`4275831033`**).
- PLAN v23 **`github-pr-16`** + integration note; PR #16 delivery evidence archived **`https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46`**.
- What stayed open: default-equivalence ranking flip still blocked (**PR #12** **`promotion_gate_candidate:none_found`**); static-seed fallback-only mode; generated-only retrieval proof test.
- Next single action: use committed failure buckets to decide promotion acceptance criteria vs wider falsification cohorts vs further gold audit/normalization.

### 2026-05-12 (UTC) — sixteenth entry, PR #15 merged + atomic doc-sync (C1S13 hierarchy gold audit)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (`M2: in_progress`, `M3: complete`).
- What turned green: [PR #15](https://github.com/Drakosfire/DungeonMindBuddy/pull/15) **MERGED** to `main` (merge commit **`27b3eea7dd87331758ddd07e5919c5094f6702bd`**, **2026-05-12T01:32:31Z**): **single gold file** — **`breadcrumb_query_natural_c1s13_v1.json`**; **`fetch`/§4 allowlist `1/1`**; §7 **passed**; temp holdout question-delta readout **`question_count: 25`**, **`unchanged_fail: 25`** / **`regressed`/`improved`/`unchanged_pass` each `0`**; **`llm_enabled False`**, **`retrieval_only True`**. **Wolf/Mossglade** hierarchy mappings **corrected**; **unchanged_fail saturation unchanged**. **`APPROVE`** **`COMMENTED`** (review id **`4268511628`**). Cost **`$0`**.
- PLAN v22 **`github-pr-15`** + **`execution_state`**: promotion still **blocked** (PR #12 **`none_found`** + holdout buckets); PR #15 delivery evidence archived **`https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46`** with merge/review banner.
- **Next fork:** **promotion criteria** vs **wider falsification** vs **further gold work** — optional **frozen `c1s13_v1` artifact refresh** only if scoped when readout should move.

### 2026-05-12 (UTC) — fifteenth entry, PR #13 merged + atomic doc-sync (C1 holdout `c1s13_v1` closed-loop)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (`M2: in_progress`, `M3: complete`).
- What turned green: [PR #13](https://github.com/Drakosfire/DungeonMindBuddy/pull/13) **MERGED** to `main` after prerequisite [PR #14](https://github.com/Drakosfire/DungeonMindBuddy/pull/14) (merge **`761bd007af6e47210dc69a1a60b8afc42c751822`**, **`2026-05-12T00:48:43Z`**; verified head **`fd8c4c6d1affbaa3f8dc45c3ee4c729ee2f228c5`**): **five-path** **`c1s13_v1`** holdout slice per archived handoff; **`fetch`/allowlist 5/5**; **`test_cohort_baseline_run`** **19**, **`test_cohort_l3_question_deep_dive_canvas_emit`** **3**; **`cohort_baseline_run`** **`--check` / `--check-delta` / `--check-question-delta`** OK on **`c1s13_v1`** manifests; **`question_count` 25** with **`unchanged_fail` 25** / **`regressed`/`improved`/`unchanged_pass` each 0**; **`llm_enabled False`**, **`retrieval_only True`**. **`unchanged_fail` caveat retained** (**gold-quality** / hierarchy-audit ambiguity). **`APPROVE`** posted **`COMMENTED`** (review id **`4268385088`**). Cost **`$0`**.
- PLAN v21 **`github-pr-13`** + integration note **`execution_state`**: promotion still **`none_found`** (PR #12) **and** saturated holdout fail buckets — **`next_gate_command`** bundles **`c1s13_v1`** checks; **`https://github.com/Drakosfire/DungeonMindBuddy/commit/b646c5adf30b533d64ccce82576eaad557befb0f`** + **`https://github.com/Drakosfire/DungeonMindBuddy/commit/b646c5adf30b533d64ccce82576eaad557befb0f`** archived under **`https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46`** with merge/review banners.
- **Next fork:** **gold audit** on **`breadcrumb_query_natural_c1s13_v1`** vs **`promotion` acceptance-rule rewrite** vs **wider retrieval falsification manifests** — not another prerequisite-ingest unblock.

### 2026-05-12 (UTC) — fourteenth entry, PR #14 merged + atomic doc-sync (C1S13 records prerequisite unblock)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (`M2: in_progress`, `M3: complete`).
- What turned green: [PR #14](https://github.com/Drakosfire/DungeonMindBuddy/pull/14) **MERGED** to `main` (merge commit `3e1f32a551b3600f77531a0708da18e89a1e5bd1`, 2026-05-12T00:22:14Z). Ships **exactly two** prerequisite artifacts: `evals/sentence_routing_retrieval_falsification/artifacts/c1s13_norm_smoke.records_meta.jsonl` + `.json`; doc-sync anchored readout **`rows`/`unit_count` 68**, **`records_with_routes` 0**, **`size_bytes` 31286**; **no** Python/gold/cohort‑frozen JSON/canvases in this merge commit slice.
- **Unblock outcome for PR #13:** **`c1s13_norm_smoke.records_meta.jsonl`** path exists on `main`; **PR #13** holdout artifacts **merged** same calendar day (see fifteenth session log entry / merge `761bd007…`).
- **Cost:** **`$0`** (ingestion records commit only).
- **Review:** APPROVE requested; posted **`COMMENTED`** (self‑review fallback, id **`4268310498`**); PR head verified `4cc593429417ac0f457e7ba10583065069891fbd`.
- PLAN v20: prepend `github-pr-14`, integration note + `execution_state.next_gate_command` reanchor toward PR #13 handoff/`verify 13`; CHECKLIST PR history + Reanchor + this session log synced; archived `https://github.com/Drakosfire/DungeonMindBuddy/commit/b24d792877ae0c646c65da16e6495974dce4f545` under `https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46`.
- Harness/promotion readouts unchanged vs PR #12: tight‑cohort equivalence ranking regressions + `promotion_gate_candidate.status:none_found` still constrain default‑flip narratives.

### 2026-05-11 (UTC) — thirteenth entry, PR #12 merged + atomic doc-sync (alias-saturation / promotion-gate evidence)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (`M2: in_progress`, `M3: complete`).
- What turned green: [PR #12](https://github.com/Drakosfire/DungeonMindBuddy/pull/12) **MERGED** to `main` (merge commit `7eface014b3d5824a11d29ad1e91ed67c153711f`, 2026-05-11T20:37:15Z). Ships four-path slice: `cohort_l3_alias_saturation_canvas_emit.py`, `tests/test_cohort_l3_alias_saturation_canvas_emit.py`, eval README touch, generated `cohort-l3-alias-saturation.canvas.tsx`.
- **Load-bearing readout:** single run over committed tight + natural question-delta JSON gives `question_count:56`, `verdict_counts` `regressed:2 improved:1 unchanged_pass:49 unchanged_fail:4`, `promotion_gate_candidate.status:none_found` — explicit negative threshold scan under current rule (not "missing analysis"). Tight scenario-regression + wider per-question headlines unchanged from PR #9/#11.
- **Verification bundle:** deep-dive emitter tests **3**; `test_cohort_baseline_run` **19**; alias-saturation **3**; retrieval-only invariants true on `cohort_baseline_c1s1_to_c1s3_v2.json` + `cohort_baseline_natural_v1.json`.
- **Cost:** `$0` (retrieval-only + pytest).
- **Review:** intended `APPROVE`, posted as `COMMENTED` (self-review fallback, id `4267219742`); PR head verified `00659b29d84dbbae57cc8ccd2567d925454a6b9c`.
- PLAN v19: `github-pr-12` + integration notes + `next_gate_command` extended; delivery evidence recorded under `https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46`.
- **Next decision:** revise promotion rule, widen cohort / evidence, or document acceptance — default flip still unsupported by the packaged gate.

### 2026-05-11 (UTC) — twelfth entry, PR #11 merged + atomic doc-sync (wider cohort natural_v1)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (`M2: in_progress`, `M3: complete`).
- What turned green: [PR #11](https://github.com/Drakosfire/DungeonMindBuddy/pull/11) **MERGED** to `main` (merge commit `eec38807ea1866e63b5997e21558968d7559ea16`, 2026-05-11T19:39:14Z). Adds committed wider-cohort manifest + artifacts: `cohorts/natural_v1.json`, `cohort_baseline_natural_v1.json`, `cohort_l3_ab_delta_natural_v1.json`, `cohort_l3_ab_question_delta_natural_v1.json`, and `cohort-l3-ab-question-deep-dive-natural-v1.canvas.tsx`.
- Boundary contract tightened: `cohort_baseline_run.py` check reruns now forward non-default `--manifest` for `--check-delta` and `--check-question-delta`; question-delta metadata `scenario_level_delta_path` now reflects active lane path.
- **Load-bearing readout:** natural-v1 per-question summary `question_count:12`, `regressed:0`, `improved:1`, `unchanged_pass:7`, `unchanged_fail:4`; retrieval-only lane confirmed (`llm_enabled False`, `retrieval_only True`). Tight-cohort regression signal remains (2/3 scenarios regressed with flag on).
- **Cost:** `$0` (retrieval-only + pytest; no LLM calls).
- PLAN v18: `github-pr-11` added with rubric bullets for manifest-aware boundary checks + wider-cohort deterministic anchors. Handoff `https://github.com/Drakosfire/DungeonMindBuddy/commit/d69c3adef4fbefcadf8a4feea4095ac5cf9de87d` archived under `https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46`.
- Next single action: run alias-saturation analysis and define explicit promotion criteria for default-flip decision.

### 2026-05-11 (UTC) — eleventh entry, PR #10 merged + atomic doc-sync (L3 question deep-dive diagnostics)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (M3 remains **`complete`**; promotion gate still open).
- What turned green: [PR #10](https://github.com/Drakosfire/DungeonMindBuddy/pull/10) **MERGED** to `main` (merge commit `c75c3f6b622b35658eafd0a5b1641421b791357e`, 2026-05-11T14:54:48Z). Adds deterministic per-question artifact `cohort_l3_ab_question_delta_c1s1_to_c1s3_v1.json` (`dmb_breadcrumb_query_cohort_l3_question_delta_v1`, `question_count: 44`) plus emitter `cohort_l3_question_deep_dive_canvas_emit.py` -> `cohort-l3-ab-question-deep-dive.canvas.tsx`.
- **Load-bearing readout:** per-question summary in committed artifact is `regressed: 2`, `improved: 0`, `unchanged_pass: 42`, `unchanged_fail: 0`; this makes route-vs-support regressions inspectable without changing scoring behavior.
- **Cost:** `$0` (pytest + retrieval-only checks + emitter run; no new LLM calls).
- PLAN v17: `github-pr-10` added with rubric bullets; `next_gate_command` includes emitter tests + `--check-question-delta`; current-state snapshot + PR table + primary files + workstream checklist updated.
- Handoff `https://github.com/Drakosfire/DungeonMindBuddy/commit/b6126edaa5d9d30d37fe456054e2cb58ec61785f` archived under `https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46` with completion banner.
- Next single action: run wider-cohort (`c1s13_v1` / `natural_v1`) baseline + per-question delta to test whether tight-cohort L3 regression pattern generalizes before any default promotion discussion.

### 2026-05-11 (UTC) — tenth entry, PR #9 merged + atomic doc-sync (Phase C exit L3 + v16 PLAN)

- Phase moved: **`stayed B`**. `milestone_progress.M3` -> **`complete`** on super-plan (Phase C exit harness landed; promotion items still open in CHECKLIST).
- What turned green: [PR #9](https://github.com/Drakosfire/DungeonMindBuddy/pull/9) **MERGED** to `main` (merge commit `976512e94df62e42a27d1a41aa876a2561a0cb70`, 2026-05-11T04:13:54Z). L3: ranking flag, cohort delta modes, derived canvas skip argv, committed `cohort_l3_ab_delta_c1s1_to_c1s3_v1.json`. **Cherry-pick:** local PR #8-only doc-sync commit `02bbcc0` replayed as `458b53e` onto `origin/main` before this v16 batch so GitHub `main` and PLAN narrative align.
- **Load-bearing readout:** tight cohort A/B shows **baseline 3/3** `all_ok` vs **with-equivalence 1/3** — c1s1 + c1s3 regress (`context_support_below_threshold`, `semantic_verdict:fail_incomplete`). Do not default the flag without wider cohort / alias work.
- **Cost:** `$0` (pytest + retrieval-only cohort + delta `--check`).
- PLAN v16: `github-pr-9` + four NEW `rubric_when_we_judge` bullets; `next_gate_command` adds `--check-delta`; A/B sprint + Phase 5 narrative updated; L3 checklist row `[x]`. Handoff `https://github.com/Drakosfire/DungeonMindBuddy/commit/8f3e15ff53a1a843a4172a715c14a209d65f65b7` archived under `https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46`. Checklist Reanchor + Phase C + session log synced.
- Next single action: **wider cohort** manifest/baseline for `c1s13_v1` / `natural_v1` and/or **alias-saturation** analysis; optional harness tests (multi-`scenario_id` skip; delta two-CWD).

### 2026-05-11 (UTC) — ninth entry, PR #8 merged + doc sync (producer JSONL 0.3.0 provenance)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (M2/M3 still `in_progress`).
- What turned green: [PR #8](https://github.com/Drakosfire/DungeonMindBuddy/pull/8) **MERGED** to `main` (merge commit `adeb060911be35f4f477cb15eaf701ab7d409fbf`, 2026-05-11T03:45:24Z). Producer lane: committed route-equivalence JSONL at **`schema_version` `0.3.0`** with **`route_equivalence_manifest_hash`**, **`producer_registry_path`**, **`producer_registry_sha256`**; preimage algorithm matches PLAN §6.2; no edits to `breadcrumb_query_run.py`, `cohort_baseline_run.py`, `route_equivalence_shadow.py`, gold, or cohort baselines.
- Review: §7 all green on PR head `91fb12ee1b09e03b6653148124e5a2f8816dbcdc`; APPROVE -> COMMENTED self-review (`4260634217`). `merge 8` fast-forward clean.
- **Cost:** `$0` (pytest + producer CLI + probes only).
- PLAN v15: `github-pr-8` + five `rubric_when_we_judge` bullets (canvas skip carry-forward; §6.2 preimage; per-file constancy; path+sha256 tie; sensitivity-test preimage-input discipline). Handoff `https://github.com/Drakosfire/DungeonMindBuddy/commit/458b53e564c0d21795b66d8ef09bb8913503d1ee` archived under `https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46`.
- Next single action: **wider cohort** manifest work and/or **derive canvas `--skip-*` from scenario_id** before expanding the cohort manifest (rubric carry-forward).

### 2026-05-11 (UTC) — eighth entry, PR #7 merged + doc sync (A/B sprint L2 recall)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged.
- What turned green: [PR #7](https://github.com/Drakosfire/DungeonMindBuddy/pull/7) **MERGED** to `main` (merge commit `0036df30e5f53abd7ba76ab510483a9e1df0d3fa`, 2026-05-11T02:59:47Z). L2: `dmb_breadcrumb_query_cohort_summary_v2`, baseline `cohort_baseline_c1s1_to_c1s3_v2.json`, per-row breakdown + recall fields; no retrieval flip.
- Review: §7 green on PR head `2bc6ad9e`; APPROVE -> COMMENTED self-review (`4260504200`). `merge 7` fast-forward clean.
- **Cost:** `$0` (retrieval-only).
- PLAN v14: `github-pr-7` + four rubric bullets; narrative PR 6.5 -> PR #7; producer lane -> **PR #8**. Handoff `https://github.com/Drakosfire/DungeonMindBuddy/commit/5d276eb72df157f339c1fc8d609e4d5ed5e3d52b` archived under `https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46`.

### 2026-05-11 (UTC) — seventh entry, PR #6 merged + doc sync (A/B sprint L1 cohort baseline)

- Phase moved: **`stayed B`**. `milestone_progress` unchanged (M2/M3 still `in_progress`).
- What turned green: [PR #6](https://github.com/Drakosfire/DungeonMindBuddy/pull/6) **MERGED** to `main` (merge commit `9af4741a635125d3403d66a9f266564f25bad746`, 2026-05-11T01:49:53Z). A/B Benchmarking Sprint **L1**: `cohort_baseline_run.py`, cohort manifest `cohorts/c1s1_to_c1s3_v1.json`, frozen curated baseline `artifacts/baselines/cohort_baseline_c1s1_to_c1s3_v1.json`, `tests/test_cohort_baseline_run.py`. No edits to `breadcrumb_query_run.py`, `route_equivalence_shadow.py`, producer JSONL, gold, or grader.
- Review-loop tooling notes: single round; `fetch 6 --extract-rubric` allowlist/denylist both `pass` (exactly four §4 paths). `verify 6 --parse-counts` at head `06280c87`: lexicon 22, breadcrumb harness 11, manifest `--check` OK, cohort 9 + CWD harness 1, cohort `--check` OK, `--write` smoke BYTE-IDENTICAL vs committed baseline, working tree clean (canvas emit smoke). APPROVE demoted to COMMENTED (self-review fallback, review id `4260316552`). `merge 6` -> `ff_pull_ok: true`, no stash.
- Pre-merge verification (verbatim): same as verify JSON tails — aggregate on smoke output `total_questions: 44`, `all_scenarios_all_ok: True`.
- **Cost:** `$0` cohort slice (retrieval-only; no LLM).
- What stayed open: L2 recall metric (PR 6.5); PR #7 producer `manifest_hash`; Phase C **exit** retriever wiring; broader Phase B entity-candidate / lexical-handle artifacts.
- Next single action: author **PR 6.5 / L2** handoff *or* dispatch **PR #7** producer lane in parallel per PLAN queue.
- Handoff `https://github.com/Drakosfire/DungeonMindBuddy/commit/ad5ddf24c342dffea6fe348f83dfe5211ef49128` archived to `https://github.com/Drakosfire/DungeonMindBuddy/commit/50abe5ebedee5b237c7f4807d326793652be2e46` with completion banner.

### 2026-05-10 (UTC) — sixth entry, PR #5 merged + doc sync (workspace-relative `source_paths`)

- Phase moved: **`stayed B, with Phase C entry hardening landed`**. No `milestone_progress` change in the super-plan (M3 stays `in_progress`); the slice closes the PR #4 follow-up and is the precondition for the cohort-baseline slice.
- What turned green: [PR #5](https://github.com/Drakosfire/DungeonMindBuddy/pull/5) **MERGED** to `main` (merge commit `40be747a87d0eecb4dc1c865f236f3728cf1d4d4`, 2026-05-10T21:09Z). `shadow_route_equivalences.source_paths` is now workspace-relative POSIX strings rendered at the harness boundary, so the field is byte-identical regardless of operator CWD or absolute install path. New helper `_workspace_relative_posix(path, workspace_root)` in `route_equivalence_shadow.py`; required `workspace_root: Path` kwarg on `build_route_equivalence_shadow_payload`; harness wires `_HARNESS_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]`. New harness-boundary test `test_route_equivalence_source_paths_are_workspace_relative_and_cwd_invariant` spawns the harness from two operator CWDs via subprocess and asserts full-payload byte-identity (not just `source_paths` equality).
- Review-loop tooling notes: single round of review (commit `ec1f55fa`). Diff exactly matched §4 allowlist (3 files, 87 +/4 -); §5 denylist clean (no producer-side, prompt, gold, schema, or builder edits). `scripts/review_external_pr.py fetch 5 --extract-rubric` parsed 7 §9 bullets and 6 §7 commands. `scripts/review_external_pr.py verify 5 --parse-counts` ran §7 against PR head with a clean stash + restore (`stashed: false`, no overlap). APPROVE was demoted to a `COMMENTED` verdict banner under the standard self-review fallback (review id `4259919574`). `scripts/review_external_pr.py merge 5` reported `ff_pull_ok: true`, `overlap_files: []`, `stashed: false` — local main fast-forwarded cleanly past the ~50 unrelated dirty files. NEW rubric bullet captured in `external_pull_requests[github-pr-5].rubric_when_we_judge`: provenance fields in shadow diagnostics are rendered at the harness boundary, with CWD-invariance tested by spawning a subprocess from at least two different CWDs and asserting full-payload equality (not just the field under test).
- Pre-merge verification (verbatim, against PR head `ec1f55fa`): `uv run pytest tests/lexicon_phase_b/ -q` -> `22 passed`; `uv run pytest tests/test_breadcrumb_query_run_lexicon_records_jsonl.py -q` -> `11 passed`; `uv run pytest tests/test_breadcrumb_query_run_lexicon_records_jsonl.py::test_route_equivalence_source_paths_are_workspace_relative_and_cwd_invariant -q` -> `1 passed`; `uv run python scripts/build_route_equivalence_manifests.py --check` -> `OK` both manifests; smoke run + `python -c "import json; …; print(r[0]['shadow_route_equivalences']['source_paths'])"` printed the expected workspace-relative POSIX list verbatim.
- Known follow-up (not blocking merge): the original handoff §9 bullet #6 quoted "17 passed" for `tests/lexicon_phase_b/`; actual count at both `main` and PR head is `22 passed`. Stale rubric copy from when the handoff was authored — the substantive claim ("producer-side untouched") is true (no diff in those paths). Surfaced in the verdict body, not gated.
- What stayed open: Phase C **exit** (retriever rewiring + promotion gate); broader Phase B remainder (entity-candidate + lexical-handle artifacts); sibling lane — producer-side `manifest_hash` + provenance fields on `route_equivalence_longmont_c*_v1.jsonl` (could ship in parallel with the cohort-baseline lane since file scopes don't overlap).
- Next single action: dispatch the **cohort `shadow_route_equivalences` baseline** for C1S1-C1S3 — now byte-stable-able after PR #5; would establish a regression contract identical to the one PR #3 holds for source artifacts.

### 2026-05-10 (UTC) — fifth entry, PR #4 merged + doc sync (Phase C entry)

- Phase moved: **`B → still B, with Phase C entry landed`**. `milestone_progress.M3: not_started -> in_progress` in the super-plan; retriever wiring (Phase C **exit**) remains gated.
- What turned green: [PR #4](https://github.com/Drakosfire/DungeonMindBuddy/pull/4) **MERGED** to `main` (merge commit `21e84392da03095377b4de36defb82edfc37c741`, 2026-05-10T16:22Z). Shadow consumer wired into `breadcrumb_query_run` behind `--route-equivalence-jsonl`, emitting `shadow_route_equivalences` (`dmb_route_equivalence_shadow_v1`) alongside the existing `shadow_token_resolution` lane. Loader at `src/lexicon_phase_b/route_equivalence_loader.py`; shadow module at `evals/sentence_routing_retrieval_falsification/route_equivalence_shadow.py`. Two harness-boundary safety tests landed in round 2 (`test_route_equivalence_flag_is_additive_only_at_harness_boundary`, `test_route_equivalence_load_failure_emits_error_payload_and_run_survives`).
- Review-loop tooling notes: round 1 (commit `e36b5a1`) had loader-level tests but no harness-boundary tests for the safety contract, and was REQUEST_CHANGES'd via `scripts/review_external_pr.py post --review-md ...` (demoted to COMMENT due to GitHub self-review policy; verdict surfaced in the body banner). Round 2 (commit `a5f3c1c`) closed the gap; APPROVE was likewise demoted to COMMENT. The new rubric bullet "test the boundary that owns the rubric" was added to `.cursor/rules/external-agent-pr-loop.mdc` and to `external_pull_requests[github-pr-4].rubric_when_we_judge`.
- Pre-merge verification: `uv run pytest tests/lexicon_phase_b/ -q` -> `17 passed`; `uv run pytest tests/test_breadcrumb_query_run_lexicon_records_jsonl.py -q` -> `10 passed`; `uv run python scripts/build_route_equivalence_manifests.py --check` -> `OK` both manifests.
- Known follow-up (not blocking merge): `shadow_route_equivalences.source_paths` stores `Path.__str__` of the resolved input, which is machine-dependent (absolute vs corpus-relative depends on operator CWD). Capture as part of the manifest-hash / provenance lane.
- What stayed open: Phase C exit (retriever rewiring + promotion gate); broader Phase B remainder (manifest hash / provenance fields, entity-candidate + lexical-handle artifacts).
- Next single action: run `breadcrumb_query_run --route-equivalence-jsonl ...` against C1S1–C1S3 records to capture cohort `shadow_route_equivalences` baseline (Phase 4 diagnostics expansion).

### 2026-05-10 (UTC) — fourth entry, PR #3 merged + doc sync

- Phase moved: **`stayed B`**.
- What turned green: [PR #3](https://github.com/Drakosfire/DungeonMindBuddy/pull/3) **MERGED** to `main` (merge commit `98c09aaf0fead2aaaf4b3a7c90afcb09bae8026f`, 2026-05-10T05:06Z). Checklist Evidence/Reanchor lines synced to post-merge reality (remove stale “determinism pending”; add `--check` + full `tests/lexicon_phase_b/` counts).
- What stayed open: broader Phase B beyond route-equivalence JSONL (manifest hash / provenance lane, entity-candidate + lexical-handle artifacts per super-plan). Phase C retriever wiring not started.
- Next single action: wire breadcrumb / token-resolution harness to consume `route_equivalence_longmont_c*_v1.jsonl` behind an explicit flag, with deterministic tests (checklist Phase C).

### 2026-05-10 (UTC) — third entry, route-equivalence artifacts

- Phase moved: **`stayed B`**.
- What turned green: canonical Phase B route-equivalence outputs now committed at `evals/sentence_routing_retrieval_falsification/artifacts/lexicon/route_equivalence_longmont_c1_v1.jsonl` and `route_equivalence_longmont_c2_v1.jsonl`; deterministic regression landed at `tests/lexicon_phase_b/test_route_equivalence_artifacts_byte_stable.py`.
- Evidence command excerpts: `uv run python scripts/build_route_equivalence_manifests.py --check` -> `OK ...c1...` / `OK ...c2...`; `uv run pytest tests/lexicon_phase_b/test_route_equivalence_artifacts_byte_stable.py -q` -> `6 passed`.
- Next single action: begin Phase C retriever wiring against generated artifacts while keeping benchmark seeds as fallback.

### 2026-05-10 (UTC) — second entry, late

- Phase moved: **`A -> B`**.
- What turned green: re-verified `uv run python scripts/audit_world_campaign_alignment.py` -> `PASS` on current `main`. The three C1S13 location-context scenarios (`stormspire_activity_arrival`, `meat_storage_strongholds_locations`, `mossglade_residency_vs_association`) already carry non-empty `location_hierarchy_equivalences`; the prior session log claim that they were missing was stale. Phase A structural gates are all green.
- What stayed red: nothing on Phase A. Flagged as content-quality follow-up (not a phase blocker): two of the three C1S13 scenarios have hierarchy children that look copy-pasted from a different parent. Captured in `Backlog.md`.
- Next single action: stand up Phase B canonical artifact output + byte-stable regression test for `build_route_equivalence_manifest` against committed Campaign 1 / Campaign 2 `_npc_registry.json` files (archived handoff contract: `https://github.com/Drakosfire/DungeonMindBuddy/commit/4a93166753793039d8c25492b541a811437dd2ed`; shipped PR #3).

### 2026-05-10 (UTC) — first entry, early

- Phase moved: `stayed A`
- What turned green: PR #2 **MERGED** to `main` (merge commit `545cf37`, 2026-05-10T02:59Z); PR #1 closed as superseded. Phase 1 contract (`RouteEquivalenceRecord`) and early Phase 2 builder (`build_route_equivalence_manifest`) land with collision-safe `tests/lexicon_phase_b/` layout, `entity_kind == "unknown"` filter, `source_type` lineage docstring, and tested directory- vs file-shaped `hub_path` slug derivation.
- Pre-merge verification: `uv run pytest tests/lexicon_phase_b/ tests/test_token_resolution_resolver.py tests/test_token_resolution_contracts.py tests/test_benchmark_lexicon_seeds.py -q` -> 28 passed; `uv run python scripts/audit_world_campaign_alignment.py` -> PASS.
- What stayed red (corrected in next entry): the prior log re-stated the C1S13 hierarchy gate as red; live re-verification shows it is structurally green. Correction logged above.
- Next single action: archive the Phase A handoff and write a narrow Phase B handoff for canonical artifact output + byte-stable regression.

### 2026-05-09

- Phase moved: `stayed A`
- What turned green: `doc state sync after integration` (PR #1 status moved from parked to `integrated_on_main_pr_open` in the canonical super-plan + this checklist).
- What stayed red: `location hierarchy contract encoding` in C1S13 natural gold, and pending follow-up to validate/fix directory-style `hub_path` route-id derivation.
- Next single action: `close remaining Phase A hierarchy gate, then run targeted manifest route-id validation against live _npc_registry.json path shapes.`

### 2026-05-08

- Phase moved: `stayed A`
- What turned green: `registry authority split` and `manifest campaign-id normalization` checks.
- What stayed red: `location hierarchy contract encoding` in C1S13 natural gold (`location_hierarchy_equivalences` missing in three scenarios).
- Next single action: `patch C1S13 natural gold with explicit hierarchy equivalence mappings, then rerun uv run python scripts/audit_world_campaign_alignment.py`.

