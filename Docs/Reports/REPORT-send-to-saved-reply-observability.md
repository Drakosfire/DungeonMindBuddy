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

## Deployed writer-selection timing

The signed-in Build replay at `a7916d0835`, trace `agent-trace-4762af38c58e`, saved its reply in **117.595 s** and reopened both citations. The verified writer packet was ready **85.688 s** from server trace start. The new marks account for **2,869.2 of 2,883.2 ms** between the end of the settled pass and the start of App authorization. This leaves **14.0 ms** in transitions between measured stages. The two live turns used the same question and variable provider output. [Deployment and correlated trace](https://github.com/Drakosfire/DungeonMindBuddy/pull/5526#issuecomment-7347882040)

| Phase before App authorization | Time in this replay |
| --- | ---: |
| Initialize writer selection | 2,701.6 ms |
| Stage the request | 4.2 ms |
| Prepare the SDK request | 80.8 ms |
| Host portion of authorization before App begins | 82.6 ms |
| Between measured stages | 14.0 ms |

The first catalog took **2.1 ms inside initialization**. All four catalog constructions took **5.9 ms** across the turn. Initialization still needs a split among the terminal proof, frozen opening request read, semantic state and question construction. App authorization, protected prompt capture and SDK-entry acknowledgement are separately bracketed in the receipt. The log retained all **33** work rows, **42** App rows and **5** Jev attempts. It retained **37 of 49** ordinary spans. [Phase offsets and retention](https://github.com/Drakosfire/DungeonMindBuddy/pull/5526#issuecomment-7347882040)

## Measured cost of encoding trace records

Twenty-four alternating local pairs isolated retention projection and UTF-8 JSON encoding using fixed metadata and the same clock. The retained Build shape encoded **37,202 bytes** in a median **1.009 ms**. A synthetic pressure case repeated the same rows to the App and retrieval count limits and took **106.956 ms**. It retained 72 of 96 App rows, zero of 64 retrieval-work rows, and zero ordinary spans. The synthetic case measures a potential cost under pressure. The ordinary browser-facing cost and the visualizer-open cost still require their own pairs. [Encoding probe and results](https://github.com/Drakosfire/DungeonMindBuddy/pull/5526#issuecomment-7347882040)

## Cross-surface observations and remaining work

The earlier signed-in run at `815e3d08e9` reached saved render on all six controls. The anchored controls recorded zero fresh source settlements. Each source-required turn closed one read batch and reopened a body citation. Two additional turns interrupted before Jev headers and showed a visible failure in Plan at **15.064 s** and Play at **10.574 s**. Their saved turns remained interrupted. The 24,000-byte trace cap omitted ordinary spans in several source cases. [Signed-in matrix and bindings](https://github.com/Drakosfire/DungeonMindBuddy/pull/5502#issuecomment-7337932209) · [Retention work](https://github.com/Drakosfire/DungeonMindBuddy/pull/5503#issuecomment-7338221979)

| Surface | Anchored Send to saved | Source-required Send to saved |
| --- | ---: | ---: |
| Build | 29.013 s | 53.047 s |
| Plan | 20.788 s | 44.113 s |
| Play | 13.365 s | 24.561 s |

The table below reconciles the eight retained server traces through writer-ready, or through trace end on interruption. `Other measured` is the union of exclusive retained host phases and headers-to-body time outside App and the Jev wire window. It excludes the `runtime_dispatch` and `runtime_to_admission` umbrellas. Named App windows include work performed by callbacks inside those windows. App and the Jev wire windows have zero overlap in these retained cases. Headers-to-body time can overlap App and is counted once. Values are rounded from the server offsets. [Trace IDs and browser outcomes](https://github.com/Drakosfire/DungeonMindBuddy/pull/5502#issuecomment-7337932209)

| Case | Server cutoff | First Jev dispatch | Named App | Jev wire | Other measured | Unallocated | Ordinary spans retained |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Build anchored | 19.097 s | 2.156 s | 13.558 s | 0.867 s | 0.573 s | 4.099 s | 21/21 |
| Build source | 43.583 s | 5.579 s | 29.336 s | 1.734 s | 0.552 s | 11.961 s | 0/33 |
| Plan anchored | 15.682 s | 7.202 s | 8.199 s | 0.913 s | 1.367 s | 5.203 s | 22/22 |
| Plan source | 32.685 s | 4.832 s | 17.713 s | 1.380 s | 0.552 s | 13.040 s | 6/32 |
| Play anchored | 6.384 s | 4.428 s | 2.935 s | 0.282 s | 0.588 s | 2.578 s | 27/27 |
| Play source | 17.503 s | 5.129 s | 7.855 s | 0.748 s | 1.075 s | 7.825 s | 23/35 |
| Plan interrupted | 13.185 s | 4.554 s | 4.046 s | 5.433 s | 0.339 s | 3.367 s | 21/21 |
| Play interrupted | 10.102 s | 4.207 s | 1.863 s | 5.065 s | 0.688 s | 2.486 s | 25/25 |

The interrupted rows use the interval from wire entry to the interruption where no headers arrived. A successful prior attempt also contributes to Plan's wire total. All three anchored traces retained their ordinary spans and still have unallocated time. The source cases have both retention losses and boundaries that lacked individual measurements. [Interrupted turns and trace retention](https://github.com/Drakosfire/DungeonMindBuddy/pull/5502#issuecomment-7337932209)

The same six completed traces separate the writer's transport and App settlement. The named App union is clipped to ready through durable completion. It is part of elapsed time and can overlap the writer phases.

| Case | Ready to writer dispatch | Writer dispatch to SDK result | Ready to durable completion | Named App within ready to durable |
| --- | ---: | ---: | ---: | ---: |
| Build anchored | 1.121 s | 2.649 s | 8.490 s | 5.641 s |
| Build source | 0.859 s | 2.247 s | 7.923 s | 0.855 s |
| Plan anchored | 0.569 s | 0.922 s | 3.471 s | 2.380 s |
| Plan source | 2.768 s | 1.595 s | 9.627 s | 6.682 s |
| Play anchored | 0.600 s | 1.562 s | 6.037 s | 3.750 s |
| Play source | 0.636 s | 2.170 s | 6.014 s | 3.673 s |

The Build source trace dropped two App rows after writer-ready, so its 0.855 s is the visible App contribution. Server completion and browser saved render use separate clock origins in this matrix. [Writer correlations and saved-render marks](https://github.com/Drakosfire/DungeonMindBuddy/pull/5502#issuecomment-7337932209)

1. **Final evidence selection.** Split the 2.700 s of initialization outside its catalog. Clip nested App and catalog intervals before attributing exclusive time.
2. **Selected sources, ingress and delivery.** Join selection validation, grant-group preparation, source materialization and App progress rows to the shared source grants and outcomes. A grant-group span includes the existing App grant and claim-lock wait. A materialization span includes the World checks and Core work until their owner emits narrower timing. Measure browser preparation, ingress/authentication and saved-history hydration at their respective owners. Preserve unmatched work as explicitly unallocated until it is traced.
3. **Cost of tracing.** The retained [browser replay](../../evals/README.md#latency-waterfall) reaches the local writer transport sink. Extend the fixed-input comparison through saved render using a deterministic writer response. Compare diagnostics on/off with an independent clock, identical durable behavior, and paired browser/server milestones. Test retention on the longer case and measure the visualizer separately. Report added storage and provider work, paired latency and measurement resolution. No complete overhead comparison has been retained yet.
4. **Production qualification.** Repeat the anchored and source-required matrix on the installed instrumentation revision, with an interrupted or failed case. Record correlation, retention, exclusive work and measured clock uncertainty. Attribute every critical-path interval before closing objective 1.
