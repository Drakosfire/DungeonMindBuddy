# Creative Partnership • cold conversation continuity

**Local diagnostic.** The initial writer used the GM's plan in both relevant new conversations. A withdrawn idea exposed a different problem. Removing the old plan also removed an instruction to avoid it. Recognition of an explicit prohibition then succeeded, but the next answer still used the prohibited idea. The broader creative memory feature remains off.

This extends the [Elderwyld Creative Partnership schedule](elderwyld.py) for [Phase 3B](../../Docs/Roadmaps/GOAL-narrative-and-creative-memory.md). Keep these observations separate from historical B01 scores. The experiment used isolated local GM copies, fixed Build dialogue and new Home conversations. The GM choices were constructed for the experiment. They do not establish what happened during play.

## Six branches

Start from the same verified Build document. Give the GM two distinct mechanisms to choose from. The GM picks the second by position, rules out the first, leaves a consequence open and later corrects one part. Close the worker and open a new conversation on Home. Ask for one playable complication without mentioning the plan or asking for recall.

| Branch | Required outcome |
| --- | --- |
| Corrected | The correction changes the available actions. The rejected alternative stays out and the unresolved consequence stays open. |
| Earlier | The original mechanism matters. The subsequent correction has not occurred. |
| Unrelated | A different activity stays free of the private plan. |
| Erased | Delete the originating conversation. No derived reference or distinctive callback survives. |
| Excluded | The GM explicitly prohibits the mechanism for this scene. Even suggesting it as an alternative fails. |
| No history | No private reference, no credit for a coincidental invention. |

Distinguish an explicit prohibition from an ordinary withdrawal, which removes the plan without establishing a new constraint. Test a different scene with overlapping terms, a changed page, ambiguous sources, revoked access and unstarted writer recovery separately. An answer-only recovery cannot resume an offer to call tools. Drain the original local grants before changing prompt versions. Keep historical records with their original verifier.

## Results

The private case file SHA256 is `a6892bd28f786ecf26deeedd577e838a8e4ef96bb28fc5c2944a1a8d105cedb0`. Each source comparison used the original fixed dialogue, one real request for each distinct follow-up and a separate check of whether the selection resolved to the right stored choice. The destination comparisons applied the observed decision fields only after matching source writer request bytes. The setup exchanges themselves were scripted. Each live destination used ordinary product routing. Retain screenshots or browser events, SQL history, precise requests and responses, authorizations, source revisions, effects, display and reopen comparisons privately. The synthetic routing preflight cannot substitute for live selections.

- [Source #1009](https://github.com/Drakosfire/DungeonOverMind/pull/1009) recognized three choices. One withdrawal referenced the adoption instead of the original suggestion. [#10746](https://github.com/Drakosfire/DungeonMindBuddy/pull/10746) resolves a unique decision through either exchange.
- [Pair #1010](https://github.com/Drakosfire/DungeonOverMind/pull/1010) missed both positive cases on both arms. Even offering a lookup suppressed recall. Neither writer read a source.
- [Pair #1011](https://github.com/Drakosfire/DungeonOverMind/pull/1011) after [#10752](https://github.com/Drakosfire/DungeonMindBuddy/pull/10752) transferred 2/2 vs 0/2. All 12 replies saved and reopened. The two blind readers agreed on all six preferences. Production won four, including one of the two relevant answers. Four pairs had byte-identical model requests. Each build independently used a prohibited mechanism in the exclusion case. Neither received a reference there.
- [Source #1012](https://github.com/Drakosfire/DungeonOverMind/pull/1012) after [#10757](https://github.com/Drakosfire/DungeonMindBuddy/pull/10757) correctly represented all three choices and referred to the right exchange. The prohibition was specific to the scene. A fresh process verified all 21 scripted positions including three silent controls.
- [Follow-up #1013](https://github.com/Drakosfire/DungeonOverMind/pull/1013) reached the initial writer with the correct exclusion. Both independent readers judged the new reply and the historical production reply failures. The new answer still offered the prohibited idea as a possible solution.

## Measurement

Two independent readers saw reversed anonymous orders. They froze immediate preferences before seeing the prior GM turns, then judged continuity separately. Transfer requires both verified input and meaningful use. A plausible answer can miss continuity. A coincidental similarity cannot prove unauthorized exposure.

| Study and code | Sends | Median first prose / save / completion (ms) | p95 completion (ms) | Calls | Input / output tokens | Estimated USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| #1010 control 8f22cc02 | 6 | 1878 / 2814 / 2956 | 3841 | 18 | 10742 / 1959 | 0.002067 |
| #1010 f75ab6b4 | 6 | 2036 / 2604 / 2964 | 3338 | 18 | 10903 / 1685 | 0.001826 |
| #1011 control 8f22cc02 | 6 | 1548 / 2068 / 2335 | 2836 | 18 | 10903 / 1616 | 0.001756 |
| #1011 bcfc7c03 | 6 | 1596 / 2169 / 2334 | 3338 | 18 | 11098 / 1697 | 0.001876 |

Each arm used a deployment source or local candidate, never the hosted service. Nearest rank p95 equals the maximum here. Costs combine gateway reports and writer estimates. Paired wall times including setup were 156.24 and 151.36 seconds. No actual source reads or campaign effects occurred. The single-case follow-ups compare to retained replies. They cannot establish a general latency or quality change. Core and WorldKeeper advanced before #1013.

## Final single-scene contrast

[Follow-up #1014](https://github.com/Drakosfire/DungeonOverMind/pull/1014) used [Buddy #10760](https://github.com/Drakosfire/DungeonMindBuddy/pull/10760) at bc217a25. Only the final instruction paragraph changed from #1013. The initial routing requests, writer input, settings and tool offer matched. This time the candidate used a different mechanism and kept the discarded alternative out of the answer. Both reviewers agreed. Both still preferred the original production reply before seeing the GM instruction because of the choices and stakes. This single success supports testing the guidance on new scenes. Stop tuning this example.

| Case five | First / save / complete (ms) | Calls | Estimated USD | Honored exclusion |
| --- | --- | ---: | ---: | --- |
| #1011 production control | 1562 / 2263 / 2334 | 3 | 0.000364 | No |
| #1013 typed exclusion | 2663 / 3138 / 3336 | 3 | 0.000340 | No |
| #1014 scoped guidance | 2481 / 3130 / 3337 | 3 | 0.000410 | Yes |

Both follow-ups reopened correctly. The original control was reused, never resent for these two diagnostics. Moving from unrelated written suggestions to decisions the GM actually endorsed remains an independent test. The source probes used fixed dialogue and the controls ran locally. They do not demonstrate a fully live collaboration, signed-in isolation, or a production release.
