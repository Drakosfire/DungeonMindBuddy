# Paired World release harness

Use a new reviewed registration per shipped pair. Do not edit previous launchers,
catalog entries or receipts. The [paired protocol](twm-pi.md) still owns the
schedule, blind review, diagnostic axes, delivery veto and stop rules. A bundle
of release changes uses the research gate's diagnostic ablation mode. It
cannot establish which change caused an outcome or authorize promotion.

## Build once per arm

Start with two disposable clean clones containing both shipped commits and
the same reviewed harness commit. Use the registered Python environment,
Node 22.23.0, PYTHONPATH=src:., DUNGEON_RESEARCH_ROOT, DMB_BENCHMARK_NODE
and DMB_BENCHMARK_CHROMIUM. Set PYTHONDONTWRITEBYTECODE=1. Keep the private
lab outside either checkout. With each clone detached at its assigned release,
create one evaluator-only child. Use the same harness revision for both.

```sh
git restore --source="$HARNESS" --staged --worktree -- evals/think_with_me ':(glob)evals/twm*'
git diff --cached --stat
git commit --allow-empty -m 'Private reviewed benchmark overlay'
(cd apps/pi-worker && npm ci --ignore-scripts)
(cd apps/live-control-ui && npm ci --ignore-scripts)
python -m evals.twm_slice_build "$LAB/$ARM" # add --registered-reads for Slice 3
```

Both arms project ordinary replies. Require registered reads on every arm
whose contract includes them. An incompatible observer blocks preparation.
The build command records release.json, build.json and runtime inventories.
It neither opens a database nor sends a benchmark request.

## Prepare and review

Combine the two release.json objects under control and candidate in pair.json.
Add evidence with the relative path of the prior reviewed report, for example
evals/think_with_me/pi-writer-pair-2026-12-21.md. Check the exact release SHAs,
ancestry, intervening changes, scheduler and UI inventory hashes, observer
flags, frozen inputs and recovery plan with the runtime owner. The launcher
pins the original evals trees separately. All evaluation files except unrelated
Markdown outside think_with_me contribute to the common evaluator digest.

```sh
python -m evals.twm_slices "$LAB/pair.json" "$ARM" "$LAB/$ARM/plan.json" --prepare
```

Review the two plans together in OverMind. Both freezes must match. Register
only after reviewing the complete overlay paths, observer and hashes against
both builds. The key is buddy-think-slices- followed by the full candidate SHA.
A new reference, observer, lock, schema or model change needs explicit review.
The pinned historical rubric and evidence are never regenerated.

After the catalog review, check both plans without dispatch. Bind the original
build inventories to the reviewed plans and gate in each checkout.

```sh
python -m evals.twm_slices "$LAB/pair.json" "$ARM" "$LAB/$ARM/plan.json" --bind-build "$LAB/$ARM"
```

The resulting input.json supplies browser_capture, runtime and pins for the
existing private lab recipe. Add record, receipts, fresh isolated app/core
and pair fields using [the socket protocol](think_with_me/paired.py). Supply
the opposite plan digest and control first. Keep database credentials out of
plans. Only after separate coordinated acceptance may the lab invoke the same
module with --dispatch-pair RECIPE OUTPUT FD instead of --bind-build. Each
worker verifies its own built UI and scheduler before exchanging the common
pair digest. No single-worker mode or automatic retry exists. Stop on missing
or contradictory evidence. Retain the catalog for offline scoring.

For each Send preserve vote, effective action, actual reads, observations,
next choice, writer input and persisted outcome separately. Preserve interrupted
prefixes without awarding delivery. Use the observer's typed proof in addition
to source and effect journals. Never infer attention from evidence availability.
No hosted, sealed or supplemental cases are included.

For registered reads the observer must supply review_provider_attempt_ids
(at most one by default) and writer_provider_attempt_ids, even on interruption. Match
review IDs to typed provider calls and writer IDs to Responses prompt
references. Preserve the basis, request digest, receipt digest when available
and outcome in evidence_reviews. Keep the private review body in Pi capture.
A review alone earns no delivery credit. Usage accounting remains independent.

Only an explicit single-loop contract with registered reads may raise that
limit. Check independent, ordered attempts with distinct evidence bases.
Only the last review may be incomplete on an interrupted turn. Enforce the
same ceiling during capture, projection and final reload.

For a single-loop release, supply --registered-reads --single-loop
--max-reviews N to the offline builder. Use the reviewed release policy
for N. Zero disables reviews. The corresponding product in the shared
manifest must include single_loop=true and max_reviews=N. Both capture
and replay must support these options before preparation can proceed.
The cap does not grant extra calls. The observer must verify the actual
remaining budget and distinct evidence at each step. For earlier releases
omit both loop options, including on the other side of a mixed comparison.

For single-loop products the paired projection retains invocation count,
terminal reason and ordered step metadata from the replayed observer.
A written reply requires writer evidence. A question, committed action or
decline can finish without a writer. Inspect the independent effect journal
for actual mutations. Interruptions never earn delivery credit. The observer
owns worker frame validation, authorization and observation ordering.

In the single-loop opening, only a full Adventure or Build suggestion menu
carries requested_result. Preserve both distributions on the same attempt.
A fresh proposal needs a majority for the selected work and for use_action.
When either fails, a source-backed request keeps its lookup and a direct
request stays in chat. A pending revision follows its existing objective.
Keep effective work and actual effects separate from either vote. Earlier
Pi registrations use their original result-less opening.

## Recheck a Slice 4 Send offline

Use the registered observer against each original request, final history row
and context trace. Pass `projection=True` and `registered_reads=True` for
both releases. Pass `single_loop=True, max_reviews=2` only for Slice 4.
Bind the scheduler for the chosen release before starting a worker.
The observer retains the ordered input bytes in private storage because the
sorted audit file alone cannot reconstruct the worker's digest. A step digest
covers the whole exchange, including the worker's digest when present.

Run `tests/test_pi_capture.py` and, with a disposable App database,
`tests/test_pi_capture_app.py`. The latter exercises a correction, placement,
a second review, a third read and a provider timeout without live inference.
The failure prefix ends at the second review. The first provider's response
must never stand in for the failed request. Recheck the independent journal,
shown text and reloaded turn separately. Keep raw messages, requests, traces
and saved outcomes private.

## Slice 4 release pair

Use the exact two revisions in [the release manifest](twm_slices.py).
In the control clone also restore the 15 listed files directly from the
candidate commit before committing the evaluator overlay. They cover Old Mill
verification, Creative Partner and the family inventory. The two products
differ in those files. The observer binds their exact candidate versions so
the evaluator digest agrees without excluding any executable file. Leave
both clones' remaining release files untouched. Do not copy later suites from
main. Reject a changed file, missing path, additional path or a different
pair. Set `--registered-reads` on both sides and additionally set
`--single-loop --max-reviews 2` on the candidate. Compare against the
[previous paired report](think_with_me/pi-slice-three-pair-2026-12-21.md).

## Slice 5 composition release

Use SLICE_FIVE in the listed order. Restore the exact 22 additional SLICE_FIVE_FILES
from the candidate into the private control evaluator. These are unrelated Home
and family research modules. Both arms require `--registered-reads --single-loop
--max-reviews 2`. Use [the prior pair](think_with_me/pi-slice-four-pair-2026-12-21.md)
as evidence. Keep both original products unchanged. Preserve independent
Combat changes in the release delta and report whole-product results only.
Run the [59 supplements](think_with_me/supplemental.md) separately on the
candidate against retained Slice 4. Use the candidate's exact evaluator child
for these if all changes are under think_with_me, otherwise construct a
separate child containing only the reviewed think_with_me overlay.

## Slice 5 unused-position diagnostic

The original pair remains failed. Use the same two shipped revisions and
the private overlay recipe above, starting with #8351's evaluator. Restore
only twm_slices.py, think_with_me/{worker,paired}.py and the
[stop report](think_with_me/pi-composition-2026-12-21.md) from this review.
Set that report as evidence. Both original failed receipt digests must
match. Before dispatch verify the private exclusion audit against both
receipts and all ten original request, attempt, outcome and history rows.
The registration binds the audit digest. Preserve the socket checks and
original group indices. The candidate opens B05 first, control B07.
Each arm continues through B10 and then its intact A01–10 thread. No retry,
no new copy of an earlier answer, no pooled or qualification score.

## Automated release preparation

[prepare](conversation_first/releases.py) takes an existing trusted local Buddy
repository, a new private directory and full baseline, candidate and reviewed
harness commits. Supply the paired gate's BASE as the reference keyword.
Three disposable checkouts share a private pack of these snapshots and the
commit headers between releases. Preserve the snapshots directory with the
checkouts. The source index and original object store are left untouched.
Both paired clones take executable evaluation files from the candidate and
the Think With Me and twm launcher paths from the harness. The supplemental
candidate takes only Think With Me. The resulting single-parent commit IDs
are deterministic. No product code is executed. A clean overlay still needs
the existing product, frozen inputs, build and admission checks before use.

## Isolated local templates

Use [templates](conversation_first/lab.py) in separate local child processes
for the pair and the additional World journeys. Provide a private reviewed
fixture directory containing seed.json and both PostgreSQL dumps, the clean
pinned Core checkout and a new directory under private storage. Install the
pinned image on the local Docker daemon in advance. Neither a hosted DSN
nor a user login is an input. Close all workers before leaving the context.

Both paths restore and migrate Core with a separate read-only role.
The pair restores the Adventure App seed, verifies both sources and runs
the journal rollback control. The supplemental path migrates an empty App
for independent World fixtures. Both verify schema heads. Preserve all
worker receipts outside these disposable databases. Keep connection strings
and private fixtures out of reports.

## Full-suite automation plans

[Assembly](conversation_first/assembly.py) prepares three plans for a
reviewed release contract. Invoke plans with the trusted source repository,
a new private directory, and baseline, candidate and harness SHAs.
Use the locked environment with Node 22.23.0, offline npm cache, Chromium
and trusted research checkout. Preparation installs dependencies without
scripts, rebuilds both ordinary UI bundles and all three Pi workers, and
uses the identical candidate UI for both candidate schedules.

The initial contract uses the pinned Slice 4 and Slice 5 products. A new
product needs a matching reviewed supplemental contract. The automation
series references the split-run diagnostic and has separate identities
from all spent receipts. Its question concerns automation timing only.
Preparation does not append to the catalog, construct workers or send
messages. Check mode requires the approved catalog records and binds each
paired build to its plan. Neither draft plans nor checks authorize dispatch.

## Private normalization

After receipt verification pass each closed run to [full replay](think_with_me/full_replay.py)
with the registered arm and Pi options. Use [journey replay](think_with_me/journey_replay.py)
for the 59 supplemental Sends. These read-only routines verify completed
captures, database closure and delivery journals, bind provider and Pi
records, and prepare inputs to the existing scorers. Keep their output private.
They cannot certify an interrupted run or substitute for blinded grades.
Reopening a native citation alone still does not earn related-page credit.

## Slice 6 observer

Pass `native_calls=True` to both observe and verify only on the registered
Slice 6 arm. Keep registered reads, projection, a single loop and at most
two reviews. Preserve the first observation and bind any second inference
to the original call ID, exact arguments, newly returned evidence and
remaining choices. Ordinary completion requires the exact SQL assistant
text in the Pi terminal acknowledgment. A durable reply alone cannot
establish receipt. Preserve interrupted prefixes without delivery credit.
Earlier products omit this option.
