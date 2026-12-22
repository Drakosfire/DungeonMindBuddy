# Conversation First · Slice 8 handoff

[Candidate 3572142b8e3](https://github.com/Drakosfire/DungeonMindBuddy/commit/3572142b8e36d07b33661b1ac5e51df72534d1a0) merged on 22 December 2026. CONVERSATION owns runtime integrity, release and recovery. THINK WITH ME owns the two registrations, independent measurement, scoring and future tuning. This record establishes the engineering handoff. Production and closure require their own evidence.

## Reviewed product

The [Slice 7 comparison](https://github.com/Drakosfire/DungeonMindBuddy/compare/d3408baead2326ab8c679ceef0c7877db7bf9fbd...3572142b8e36d07b33661b1ac5e51df72534d1a0) changes ten product files. The serving entry selects the World runtime before work-specific defaults. Local operator experiments can observe requests and vary bounded settings. The production UI, scheduler and locked dependencies match Slice 7. The model quality results from Slice 7 retain their original disposition.

| Binding | Value |
| --- | --- |
| Slice 7 | `d3408baead2326ab8c679ceef0c7877db7bf9fbd` |
| Slice 8 | `3572142b8e36d07b33661b1ac5e51df72534d1a0` |
| Candidate apps tree | `bff3126064352da43d56eb5ac7a592034ea986d3` |
| Candidate src tree | `7a7b454ed5d0428c52e48b4f7e591e83092bf0c8` |
| Candidate evals before independent adaptation | `ccb28eb36778a4f26f6dace1115fa880fea2774b` |
| GenerationEngine | `0b37528eb774f8ed410b68fc55c76023339ddffd` |
| uv.lock SHA-256 | `90a9c7455175d9bdfc758028a0361791310a3c21444bab842434b8800bdba1b0` |
| Worker SHA-256 | `ad4d1d0975585296bce67c276c60966ad1eb58c0650c6154e192418510a94db5` |
| UI inventory SHA-256, 236 files | `787705843ac77e78dc76bec6bc1232cd1857fde1d2eddb21b79c72b840209ff4` |
| Version-only profile SHA-256 | `d90d50968f6294915fa3b31bef11603ca7e1cec4b762995d9d98ee208d365652` |
| Paired logical seed SHA-256 | `8011b49d7d0b25fb626a7165146ad08260397155718d6245b8212580cca76dab` |
| Empty templates SHA-256 | `280f0ff3040b564ba32dc55e3ef36d815ecc036012c6b143874445836c7c23a0` |
| App and Core | `20261220_0293` and `0029_deletion_decision` |

## Reproduce without a retained lab

Use a clean checkout of each product, a separate locked Python environment and Node 22.23.0. From the checkout root run

```sh
uv sync --frozen
export PYTHONPATH="$PWD/src:$PWD"
(cd apps/pi-worker && npm ci --ignore-scripts && npm test)
sha256sum apps/pi-worker/dist/worker.mjs
(cd apps/live-control-ui && npm ci && node tests/buildConversationHost.mjs)
```

The last line of the UI build gives a private directory. Hash each regular file by relative path. Hash the UTF-8 JSON map with sorted keys, two-space indentation and one trailing LF. Reject symlinks, extra files and missing files. Follow the [experiment guide](../Guides/GUIDE-world-experiment.md) to create and release cloned databases, inspect the validated defaults, run the dry checks and verify private observations. Never serialize credentials. Keep the raw observations, synthetic outputs and database identifiers private.

Use the historical reader for Slice 7. On Slice 8 install only `{"version":"world_experiment_v1"}` plus a private observation callback for default runs. No installation is used in production. Jev 1.14.0 makes opening and relevance decisions. GPT-6 Luna handles review and ordinary writing. See the guide for effort, input ordering, three-pair opening limit, optional tools and budget units. Opening history settings affect Jev only. Alternative model IDs and arbitrary endpoints are unsupported. The first accepted native lookup spends a read opportunity. A budget stop cannot prove a read. Retain the actual result and its appearance in the next inference.

## Evidence available at handoff

- [Provider and effect checks](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51152667697) and [inventory, Pi and browser checks](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51152667301) passed on the reviewed PR. Locally 340 World shell and 33 worker cases passed.
- The focused mounted selection passed 77 cases, plus ten passage and roster checks. The parity case compared actual opening and writer request bytes and saved prose on Build, Adventure document, Adventure session and Home with synthetic providers. The unobserved arm had no local experiment. This establishes parity on those direct inputs only.
- The count covers unavailable capabilities, draft handling, stale targets, revoked access, worker loss, recovery and the opening and budget controls. See [the fault matrix](../Roadmaps/ROADMAP-conversation-first.md#fault-matrix) for further signed-in work. Browser component tests cannot demonstrate physical input.
- Earlier broad agent-turn service checks failed on both original and changed code with legacy request fixtures and database setup assumptions. The focused tests and hosted checks do not establish a passing full backend suite.
- THINK WITH ME independently rebuilt paired and empty templates, matched both recipe digests and checked the private sample chains. This preliminary check used an installed interpreter. It establishes neither a fresh full benchmark nor an independent live edit.

## Independent acceptance and release

1. Run one isolated paired proof with only writer_voice changed. Require an exercised change, unchanged upstream inputs and offers, exact request differences, first visible and saved text, reload, no effects and offline replay. Reject missing evidence, configuration or authority drift.
2. Separately admit the matched 40 then the 59 supplemental Sends once. Bind both evaluator overlays and report every outcome including interruptions, independent blind grades, timing, usage, costs if available and unmeasured values. No sealed transfer. Keep any failures for their owner.
3. The previous production activation [published and served e4da52152e1](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50918397297). Verify the live parent again before release. The main successor check refused the divergent release history. A dedicated reviewed serving-branch port is required. New durable event types require a compatible reader after the first write. Use the [forward-only activation procedure](../Runbooks/RUNBOOK-buddy-actions-cutover.md#forward-only-activation-on-the-current-app-schema) and a compatible forward successor. Never point an older reader at new durable turns. Resolve active holds and verify recovery before activation.

## Independent tuning proof

THINK WITH ME ran the [two-Send proof](https://github.com/Drakosfire/DungeonMindBuddy/pull/8470)
at `a69b8dd6c15` with [separate registration](https://github.com/Drakosfire/DungeonOverMind/pull/234)
at `4d3f40d6ad5d`. Receipt `2a8a74fbaba33b4b63fcc93d` completed.
Both arms used the same executable and fixed prefix. Each made two provider
calls. The opening request matched byte for byte. Only the configured
writer voice changed in the second request. Both answers appeared, saved
and reopened without a domain effect. Independent offline replay passed.
The private verified request digest list has SHA256
`8a5364760decd388776081e318db06dc4f9bc143f5abfbb1d0521a2e21eb9ab3`.
One direct pair establishes that the local instruction control works.
It cannot establish a quality change or a latency advantage.

## Serving comparison

[Port #8471](https://github.com/Drakosfire/DungeonMindBuddy/pull/8471)
preserves the last serving parent. All 66 carried files match the reviewed
product and tests. The only differences under apps, src and the two Python
dependency files from the main candidate are UI contributor instructions
and unrelated comments and docstrings. Independent review found no product
drift. The release branch passed 246 focused Python tests, 77 mounted cases,
508 browser component tests and 33 worker tests. The ordinary UI and worker
hashes matched the candidate.

The [host App rehearsal](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50701739518)
covered the current App schema. The [forward-only workflow](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50879236342)
succeeded with the same deployment helpers. No migration, WorldGraph or
managed file layout change is included. Finish or reconcile outstanding
Sends on the predecessor before switching. A changed prompt cannot reclaim
an old authorization with different request bytes. Publish without automatic
activation and use the separate forward-only deployment after clearance.
