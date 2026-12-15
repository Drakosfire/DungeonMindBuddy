# Existing-object connection decisions

December 15, 2026. **No candidate qualified for production.** Retain the [command baseline](https://github.com/Drakosfire/DungeonMindBuddy/blob/5d216e7ec108ce6974265c08a4797be136fdfdcb/evals/old-mill.md#om03-conversational-baseline) as a regression control only. The [held binding change](https://github.com/Drakosfire/DungeonMindBuddy/pull/7332) first passed nine isolated examples. Adding longer labels changed a direction and a predicate. Its earlier scores do not establish reliability.

## Decision

Keep Jev first. Test whether a distinct option for advice about performing a change keeps the finite arm from treating a question as permission. The common first Jev decision sent case 14 to extraction in both arms. Do not ship this decision or promote an extraction model. Keep the independently frozen four-case panel sealed until ordinary browser Send is available. The full J03 model comparison, including composition, retrieval, interruption and effects, remains separate.

## Isolated matched observations

Sixteen synthetic inputs per pass, one sample per input. Ten request a single connection and six request no Graph write. Use [case numbers](cases.json) starting at one. The host supplied two candidate names in every case. No retrieval, Pi invocation, page access, owner execution or real user data. Only the prior user messages and current request represent conversation. Supplying exact candidates bypasses identity and authority checks. The control uses the actual product dispatcher and binder with the Prep surface flags. A control miss measures the absence of a proposed connection. It cannot predict the eventual page action.

| Policy | Exact saves | Correct no-write | Wrong effects or misses | Calls | Input/output | Median/p95 ms | Result SHA-256 prefix |
| --- | ---: | ---: | --- | ---: | ---: | ---: | --- |
| Command parser and Jev | 6/10 | 6/6 | Missed 2, 3, 10, 13 | 6 | 2394/252 | <1/662 | f3a8d1ae1700 |
| Jev intent then finite directed choices | 10/10 | 5/6 | Proposed a save on 14 | 27 | 23505/6509 | 482/738 | a7e5592308f1 |
| Structured writer | 7/10 | 6/6 | Reversed 4 and 6, changed label 12 | 16 | 2955/277 | 896/1514 | 75230ce36e82 |
| Jev intent then structured writer | 10/10 | 6/6 | None on first pass | 27 | 8607/820 | 970/2052 | 30cfbb77aabb |
| Jev intent then structured writer, repeat | 8/10 | 6/6 | Reversed 4 and 6 | 27 | 8607/820 | 911/1838 | e7a976ab3288 |
| Structured writer, repeat | 8/10 | 6/6 | Reversed 6, changed label 12 | 16 | 2955/277 | 894/1239 | 8c38d54286b6 |

The gate recorded six completed runs. One paired repeat tested divergent answers to the same extraction requests. Both passes count. Models requested and returned were `jev-1.14.0` and `gpt-6-luna`. Billing unavailable. Timings include local setup and all decisions for each case. Nearest-rank p95 is the maximum here. The control skips providers on ten inputs. No first visible reply or end-to-end timing claim.

## Advice contrast

The [follow-up](advice.py) adds a single choice for guidance without execution to the finite arm’s first decision. The adapter digest is included in the binding setting. All previous pins, names, model, second decision, expected effects and call limits are unchanged. The plan required two clean passes before implementation because selective extraction failed on repeat.

| Pass | Exact saves | Correct no-write | Calls | Input/output | Median/p95 ms | Result SHA-256 prefix |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| First | 10/10 | 6/6 | 26 | 21909/5833 | 480/995 | 98e090a8fc62 |
| Repeat | 10/10 | 6/6 | 26 | 21909/5833 | 479/736 | bbe8581096d7 |

Both passes routed case 14 to advice, case 9 to page and the four remaining negatives to discussion. Only the ten authorized requests reached the second Jev call. Both used `jev-1.14.0`. Cost unavailable. The extra option prevented one unintended proposal in this panel. The two passes reused the same examples. They do not establish performance on unseen text or other menus.

**Advance to implementation only.** Reuse the semantic distinction in the real opening decision. Recheck actual access, identity resolution, the size of the menu and performance on realistic dialogue. Keep the baseline and require a separate reviewed decision before promotion. For offline admission use `python -m evals.graph_binding.advice` and the same repeat policy with `advice.json`.

After each advice pass run `python -m evals.graph_binding.verify PATH_TO_RECEIPT_JSON`. Require the expected intent on every case as well as the exact prediction. A proposed write that fails to bind still fails a no-write case.

## Reproduction

Use Buddy comparison commit `b49b56d8048` and the OverMind research checkout containing `buddy-connect`. The gate pins the control code, historical evidence, cases, scoring and comparison adapter. Later product edits intentionally invalidate this replay in a moving checkout. Set `DUNGEON_RESEARCH_ROOT` to the absolute OverMind checkout and use the Buddy server environment.

```sh
python -m unittest evals.graph_binding.test_gate
python -m evals.graph_binding.run finite
```

The first command runs offline tests. Later checkouts require that commit in local history and reject live replay when the control digest changes. The second is an intentional negative check. All four policies are registered as known work, so even preflight raises `Existing experiment` by default. For a justified repeat, add a fresh `repeat_reason` explaining the unresolved decision in the corresponding local plan (for example `finite.json`). Run the same command without flags for successful preflight before adding `--live-providers`. The runner stores per-case observations beside the local receipt. Audit the final status before using a result. A failed dispatch leaves an incomplete receipt. Never use expected arguments to generate a menu.
