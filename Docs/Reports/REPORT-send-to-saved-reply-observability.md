# Buddy Send-to-saved-reply observability study

**Baseline reconstruction.** In the retained source-required Build turn, **32.404 s** elapsed after Jev returned the selected-source decision and before the final evidence-selection request went on the wire. The union of named App intervals covered **16.907 s**. The other **15.497 s** includes source work, App operations outside those named intervals, and host preparation. The trace brackets 4.032 s between the end of the settled retrieval pass and the start of App writer-selection authorization. That is the first gap this study instruments. [Production trace and serving image](https://github.com/Drakosfire/DungeonMindBuddy/pull/5522#issuecomment-7346718180)

## Evidence and clocks

The first reconstruction uses the ordinary signed-in Build turn at `5ef3400eac`, server trace `agent-trace-c1fa80b7b1d9`. All 42 named App rows, 18 retrieval-work rows, five Jev attempts, and 41 ordinary spans survived retention. The browser trace joined to the same turn through the first Jev attempt. Use each clock for differences within that process. The receipt supplies identity correlation. It lacks a measured browser/server clock offset and uncertainty for this turn. The prior signed-in matrix supplies cross-surface coverage and failure controls. [Build receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5522#issuecomment-7346718180) · [Cross-surface receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5502#issuecomment-7337932209)

| Browser marker | Time from Send |
| --- | ---: |
| Request dispatch | 13.9 ms |
| Build context-ready notification | 80.019 s |
| First usable reply in the DOM | 93.151 s |
| Terminal response received | 104.766 s |
| Saved reply in the DOM | 106.452 s |

The browser mark samples the reply DOM before paint. The saved reply and both source citations reopened after reload. The context-ready notification has its own delivery boundary. The verified writer-ready packet has a separate server marker after writer authorization. [Design and marker semantics](../Design/DECISION-action-and-retrieval.md#trace-the-whole-turn-from-send-to-visible-reply) · [Signed-in receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5522#issuecomment-7346718180)

| Jev attempt and purpose | Wire dispatch | Response headers | App acknowledgement | Body consumed |
| --- | ---: | ---: | ---: | ---: |
| 1. Opening intent | 2,256.7 | 3,126.0 | 4,054.4 | 4,058.6 |
| 2. Source-scope decision | 5,891.7 | 6,309.1 | 6,767.1 | 6,769.7 |
| 3. First settled retrieval ballot | 14,477.2 | 14,945.4 | 15,414.3 | 15,415.9 |
| 4. Selected-source ballot | 37,668.4 | 38,233.2 | 38,867.0 | 38,868.5 |
| 5. Final writer evidence selection | 71,272.3 | 71,951.0 | 74,199.6 | 74,201.1 |

Offsets in the last table are milliseconds since the server trace started. The sum of dispatch-to-headers intervals is **2.998 s**. The headers-to-body window includes the existing App acknowledgement, which overlaps named App work. Writer offsets from the same server origin are **86.011 s** verified ready, **87.634 s** transport entry, **89.121 s** headers, **92.959 s** usable preview, **93.631 s** SDK result, **95.836 s** reply captured, and **103.496 s** durable completion. The trace ended at **103.507 s**. [Transport timing owner](../../apps/live_control_server/services/agent_turn_trace.py) · [Evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5522#issuecomment-7346718180)

## Exact ledger between Jev attempts 4 and 5

Read the rows top to bottom. They partition **38,868.5–71,272.3 ms** on the server clock. The settled retrieval pass spans **40,844.2–62,951.0 ms** and overlaps both named and unnamed rows. Counts in App rows are driver SELECTs, mutation-tagged statements and explicit root commits. Those counts include read-only commits. A SELECT tag alone gives no server scan count.

| Start–end, server ms | Elapsed ms | Observed boundary and purpose | SELECT / mutation / commit |
| --- | ---: | --- | ---: |
| 38,868.5–39,308.3 | 439.8 | From response body to recorded selection start. Host work remains unallocated. | Unknown |
| 39,308.3–40,753.3 | 1,445.0 | App records the acknowledged retrieval choice under its current claim. | 23 / 2 / 1 |
| 40,753.3–44,358.2 | 3,604.9 | Selection enters the settled pass 90.9 ms into this row. The next grant follows offer validation and direct-group preparation. The trace lacks their individual times. | Unknown |
| 44,358.2–46,043.2 | 1,685.0 | App grants the selected direct-source reads before I/O. | 23 / 2 / 1 |
| 46,043.2–49,652.5 | 3,609.3 | Direct-source grant to observation. Three article starts and outcomes are visible. Core read, World provenance checks, host verification, and progress recording share the interval. | Unknown |
| 49,652.5–51,597.2 | 1,944.7 | App settles the direct-source outcomes. | 23 / 2 / 1 |
| 51,597.2–52,692.3 | 1,095.1 | Completion progress and next-group staging occur on this call path. The trace records the elapsed gap. | Unknown |
| 52,692.3–54,870.4 | 2,178.1 | App grants the selected section reads. | 23 / 2 / 1 |
| 54,870.4–57,405.0 | 2,534.6 | Section grant to observation. Six reads are visible. Per-member authority, physical I/O, checking and progress remain undivided. | Unknown |
| 57,405.0–59,302.8 | 1,897.8 | App settles the exact section observations in order. | 23 / 2 / 1 |
| 59,302.8–59,440.0 | 137.2 | Section observation to closure start. Host work remains unallocated. | Unknown |
| 59,440.0–62,930.3 | 3,490.3 | App closes the successful final read batch. One full Turn decode and two execution validations are observed inside this operation. | 24 / 2 / 1 |
| 62,930.3–66,982.7 | 4,052.4 | Final 20.7 ms of the settled pass followed by 4,031.7 ms before writer-selection authorization. Catalog construction, stage and SDK request preparation are on the path. Their individual timings are absent at this revision. | Unknown |
| 66,982.7–69,761.8 | 2,779.1 | App authorizes the final evidence-selection request. | 25 / 2 / 1 |
| 69,761.8–69,774.1 | 12.3 | Transition to protected prompt capture. | Unknown |
| 69,774.1–69,938.1 | 164.0 | App records the exact prepared prompt. | 10 / 1 / 4 |
| 69,938.1–69,939.0 | 0.9 | Transition to the SDK entry acknowledgement. | Unknown |
| 69,939.0–71,262.3 | 1,323.3 | App acknowledges entry for the admitted request. | 23 / 2 / 1 |
| 71,262.3–71,272.3 | 10.0 | SDK entry acknowledgement to outbound Jev dispatch. | Unknown |

The source span named `native_source_materialization` totals **6.280 s across the turn**. It is cumulative and includes World checks on the call path. It cannot be added to the source windows or the settled pass. The exact source grants and settlements above come from the [shared source navigator](../../apps/live_control_server/services/corpus_source_navigation.py), the [Core source adapter](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py), and the [shared retrieval driver](../../apps/live_control_server/services/plan_jev_driver.py). The final ballot belongs to the [Build writer-selection driver](../../apps/live_control_server/services/build_jev_writer_selection.py) and its [ordinary harness](../../apps/live_control_server/services/build_jev_harness.py).

## Cross-surface observations and remaining work

The earlier signed-in run at `815e3d08e9` reached saved render on all six controls. The anchored controls recorded zero fresh source settlements. Each source-required turn closed one read batch and reopened a body citation. Two additional turns interrupted before Jev headers and showed a visible failure in Plan at **15.064 s** and Play at **10.574 s**. Their saved turns remained interrupted. The 24,000-byte trace cap omitted ordinary spans in several source cases. [Signed-in matrix and bindings](https://github.com/Drakosfire/DungeonMindBuddy/pull/5502#issuecomment-7337932209) · [Retention work](https://github.com/Drakosfire/DungeonMindBuddy/pull/5503#issuecomment-7338221979)

| Surface | Anchored Send to saved | Source-required Send to saved |
| --- | ---: | ---: |
| Build | 29.013 s | 53.047 s |
| Plan | 20.788 s | 44.113 s |
| Play | 13.365 s | 24.561 s |

1. **Final evidence selection.** Attribute initialization, optional material projection, catalog construction, staging, SDK request preparation, authorization, SDK acknowledgement and response settlement with monotonic offsets. Clip nested App and catalog intervals before attributing exclusive time. The baseline's 4.032 s is only a bracket.
2. **Selected sources, ingress and delivery.** Measure the outstanding boundaries separately at their owning call paths. Include source offer preparation, progress persistence, World binding reads, Core retrieval, actual pre-dispatch browser work, ingress/authentication, and saved-history hydration. Preserve unmatched work as explicitly unallocated until it is traced.
3. **Cost of tracing.** The retained [browser replay](../../evals/README.md#latency-waterfall) reaches the local writer transport sink. Extend the fixed-input comparison through saved render using a deterministic writer response. Compare diagnostics on/off with an independent clock, identical durable behavior, and paired browser/server milestones. Test retention on the longer case and measure the visualizer separately. Report added storage and provider work, paired latency and measurement resolution. No complete overhead comparison has been retained yet.
4. **Production qualification.** Repeat the anchored and source-required matrix on the installed instrumentation revision, with an interrupted or failed case. Record correlation, retention, exclusive work and measured clock uncertainty. Attribute every critical-path interval before closing objective 1.
