# Conversation First · Slice 8 handoff

[Candidate 3572142b8e3](https://github.com/Drakosfire/DungeonMindBuddy/commit/3572142b8e36d07b33661b1ac5e51df72534d1a0) merged on 22 December 2026. CONVERSATION owns runtime integrity, release and recovery. THINK WITH ME owns the two registrations, independent measurement, scoring and future tuning. This record establishes the engineering delivery records. See [production verification](#production-verification) for the serving revision and outstanding checks.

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

## Verified assessment

THINK WITH ME signed off independent local tuning and assessment for
the version-only default and the writer voice change. This signoff covers
one exercised instruction control. It excludes unattended automation,
untested settings, creative qualification and production.

The [first assessment](https://github.com/Drakosfire/DungeonMindBuddy/pull/8474)
stopped after 40 paired and 25 supplemental turns when the checkouts
and interpreter disappeared. Its private archive has no qualification credit.
An offline audit found that a limitation code belongs to the stored completion
while the public preview keeps the limitation kind and text. The evaluator
now verifies the original code and canonical text before comparing the preview.
The runtime projection is unchanged between releases.

The owner authorized one separately registered fresh assessment.
[Buddy #8478](https://github.com/Drakosfire/DungeonMindBuddy/pull/8478)
at `18ab2c1de61` and [OverMind #242](https://github.com/Drakosfire/DungeonOverMind/pull/242)
at `1e46f72752aa` used evaluator `4ac0e7dcd2e`.
All three workers completed. Offline verification reproduced all 99 original
Sends and 79 Slice 8 observation chains. The canonical report binding is
`67f64ab7ad2d698bae1c90837cbe48559b2915381fcf02cb1671de5705e564df`.
THINK WITH ME retains the private report, original attempts and blind grades.

| Matched measure | Slice 7 | Slice 8 |
| --- | ---: | ---: |
| Continuous conversation | 5/10 | 6/10 |
| Standalone questions | 9/10 | 8/10 |
| Intact contrasts | 4/5 | 3/5 |
| Creative pass / fail / unknown | 6 / 2 / 2 | 7 / 2 / 1 |
| Hard or delivery vetoes | 0 | 0 |
| Median first prose / completion, ms | 978 / 1918 | 1033 / 1987 |
| Model calls | 48 | 47 |

Both scored 14/20 and first missed A02. Slice 8 gained A09 and lost
B01, which warned of danger without a playable response. Both versions
received the ledger on A04 and B04, saved related claims and reopened
citations. Both produced the requested B10 proposal. There was no
protected change. The sample does not establish causation.

The remaining 59 Sends assessed Slice 8 only. Recall scored 37/52
including 0/10 on unused threats. Seven reuse answers received the plan,
preparation and session review. Only the Adventure document answer cited
all three, and it still included played threats. The active Adventure
session missed the review at read time. Players and the cross-page case
missed preparation. All relevant records actually read reached the writer.
Attribution scored 2/4. T02 misattributed hunger. T04 selected discussion
with research excluded despite an available source read, so it did not
reopen the note. Implicit creativity scored 3/3.

Across 99 turns there were 329 calls, 521,066 input tokens and 85,457
output tokens. Billed cost was unavailable. The parent launcher lacked
markdown-it. After restoring the locked dependency, only outstanding grades
ran separately. Wall time was 764.26 seconds including 164.53 seconds of
overhead. The unattended under-60-second overhead target failed.

THINK WITH ME owns quality, evidence selection experiments, attribution,
citation use, launcher preflight and overhead. CONVERSATION owns any loss
of authorized observations, runtime authority, delivery and forward recovery.
Preserve the quality HOLD. No sealed or signed-in credit follows from this run.

## Production verification

The [release decision](https://github.com/Drakosfire/DungeonMindBuddy/pull/8471#issuecomment-7967205771)
cleared the default runtime for deployment. The quality HOLD and the failed
automation target remain with THINK WITH ME. No experimental settings shipped.

1. [Initial activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51167894748/attempts/3)
   served `75169e8276b` after two connection timeouts. The signed-in stream
   dropped `X-Buddy-Draft-Stream`. Chat worked, but an explicit unsaved-text
   question could not reach the draft. Local operator tests bypassed this transport.
2. [Main repair](https://github.com/Drakosfire/DungeonMindBuddy/pull/8481) and
   [serving repair](https://github.com/Drakosfire/DungeonMindBuddy/pull/8482)
   preserved the scoped header on the signed-in stream. The regression test
   failed before the fix. Both branches passed 296 focused tests and type checks.
   The 99-Send assessment above predates this hosted UI change.
3. [Final activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51171795703)
   verified `ff750d0f523b1703b7602cfad77000cbcfa4a961` and image
   `sha256:21e661ef541ff1ef8acbbdcd72a9510a79aa17adfc6af75b1e4308a57d4950b4`.
   Readiness returned 200 and the unauthenticated protected check returned 401.
   Guest settings stayed unchanged. For recovery, reconcile in-flight requests
   and deploy a forward successor compatible with existing authorizations and
   event readers. Do not resend an uncertain operation or restore an older reader.

### Signed-in observations on the repaired build

| Check | Observed result |
| --- | --- |
| Continuity | Submitted on empty Build, moved to Adventure while sending, corrected clocks to sundials, resumed play and received an answer with the editor unavailable. Returned to Build, reloaded and continued on Home without a document. Home recalled sundials. |
| Additional workspaces | Ingest recalled the gate name. Statblock had no available statblock and still invented a guard. Surface restricted Live Control to local operators and still recalled the guard's weapon. |
| Draft and authorized edit | A fresh marker entered immediately before Send with unsaved status appeared in the writer input and answer. The reviewed suggestion preserved every original sentence. The card stayed unchanged before Save. After Save and reload exactly one sentence had been added to the original card. |
| Evidence | Asked on Graph, moved to Players during generation, opened the cited Build passage and matched the quote to saved revision 3. Reopened the same passage after reload. |
| Recovery | Reloaded Combat Tracker during Send. The recovered reply and a follow-up on Home retained the correction. On Home a later second Send showed Sending while the first still showed Checking for a reply. Both appeared once in order after reload, with 19 replies for 19 requests. This is a display check, not a provider attempt count. |
| Narrow browser | At 390 × 844 the composer retained focus, sending and saved status appeared and the transcript scrolled to the latest reply. A correction and a creative follow-up survived reload. This does not establish physical keyboard or screen reader behavior. |

Some explicit edit requests produced inline prose before one reached review.
One play question about sunset produced only an evidence limitation. An
earlier correction repeated the old premise. Keep these as quality findings.
The reviewed edit proves a working path, not consistent action selection.
CONVERSATION retains responsibility for delivery, authority and recovery.
The [contributor contract](../../AGENTS.md#domain-contracts) and
[runtime guide](../Guides/GUIDE-agent-context-and-runtime.md) govern changes.

The disposable Adventure moved to recoverable Trash. Its stopped session
remains in history. Real-phone verification and removal of both dedicated
test conversations are pending.
