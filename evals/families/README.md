# Buddy benchmark families

[Nine-family product results](baselines-674202b.md) · [Pinned product baseline plan](current-674202b.md).

## Find a score or choose a benchmark

From the Buddy root, run `python -m evals.families.scorecard` for the nine
families and their suite names. Append a family code to print a JSON card.
For example, `python -m evals.families.scorecard B01` reports creative
judgments, related families, protocols, evidence, historical cases and
registrations. This command validates the catalog offline. It starts no jobs.

Each of the [42 suite entries](suites.psv) gives the primary family, key,
unit of assessment, fixture or definition, entry point, grading reference
and acceptance check. Paths start in evals. A protocol or supporting module
can be the entry point for a workflow requiring a reviewed launcher. Use the
original pinned checkout for historical work. The date on a score identifies
a report, never a qualification of the current checkout. Scores are manually
transcribed from hash-checked reports. The command cannot regrade private
evidence. A missing comparable baseline remains an explicit gap.

[Meat Mind v1](meat-mind-v1.md) carries a brainstorm into a reviewed creature.
Its six turns remain outside the measured schedules.

### Measurement boundaries · 21 December 2026

- [Creative Partner](../creative_partner/v1/baseline-2026-12-21.md) measures
  supplied context. Keep, Edit and Replace partition 28 responses. Pairs
  and arc endings reuse those replies. Human preference is unmeasured.
- [Paired](../think_with_me/pi-slice-three-pair-2026-12-21.md) covers 20
  original Sends on each release. The ten diagnostic readings per arm and
  five contrasts per arm reuse the same answers. Retain the unknown grade.
- [Supplemental](../think_with_me/pi-read-loop-2026-12-21.md) adds 52 recall,
  four attribution and three bridge Sends on Slice 3 only. Together with the
  paired schedule this preserves 99 original Sends. Reuse failed eight
  positions directly and two through sequence vetoes. Three Adventure demos
  sit outside this schedule. Earlier fixture notes saying unmeasured predate
  this report. Local operator evidence cannot qualify hosted access.
- The separate `pinned_study` section on each card identifies the 674202b
  baseline, including incomplete and failed attempts. Historical metrics
  retain their original meanings. Never average across suites.

### Retirement review

Use the cards instead of choosing an experiment by launcher filename.
Keep the old entry points for replay. No deletion passed dependency review.

| Retain | Reason |
|---|---|
| twm_integrated, twm_pi, twm_world and twm_veto | The frozen products and their activation boundaries differ. twm_slices still imports schema validation from twm_integrated. |
| twm_slice_build and twm_slices | Creative Partner baseline imports the inventory helper. The registered paired harness owns original Send accounting. |
| twm_action, twm_addition, twm_wire and twm_screen | Action comparison still depends on opening construction and wire checks. |
| twm_memory, twm_advice and twm_roles | Distinct interventions with historical evidence and no permission to repeat. |
| Earlier MPNet and mounted variants | Retired from routine selection. Keep raw settings, unmatched rows and original thresholds. |
| Recovery and permission controls | Preserve stopped comparisons and worker-loss controls even when newer runs completed. |


Choose a product question first. Run `python -m evals.families.inventory`
from the repository root to list the nine families. Append a code such as
`B03` for a JSON inventory with provenance and original denominators.
This command reads index metadata only. It never loads model inputs, gold,
sealed fixtures or a provider.

| Family | Where to start | Historical groups | Additional control arms |
|---|---|---:|---:|
| B01 Creative Partnership | [Creative Partner v1](../creative_partner/v1/README.md) · [Think With Me](../think_with_me/README.md) | 2 | 0 |
| B02 Campaign Understanding | [Campaign recall](../think_with_me/campaign-recall.md) | 18 | 0 |
| B03 Evidence and Grounding | [Ordinary retrieval](../README.md#ordinary-retrieval-benchmarks) | 24 | 0 |
| B04 Intent and Agency | [Right Action](../right-action-coverage.md) | 16 | 65 |
| B05 Authoring and Revision | [Act, show and undo](../plan-authoring-benchmark.md#act-show-and-undo) | 6 | 0 |
| B06 World Knowledge | [Graph memory](../graph_memory_layer/README.md) | 5 | 0 |
| B07 GM Workflows | [The Old Mill](../old-mill.md) · [Adventure to follow-up](../adventure-to-follow-up-benchmark.md) · [Festival of Renewal](festival-renewal-v1.md) | 7 | 0 |
| B08 Campaign Ingestion | [Session events](../session_events_extraction_vertical_slice/README.md) | 7 | 0 |
| B09 Reliability and Authority | [Recovery](../../Docs/Roadmaps/ROADMAP-conversation-recovery.md) | 0 | 3 |

The table counts [85 historical groups](../pre-pi-cases.tsv) and
[68 additional control arms](../pre-pi-controls.tsv). It does not count
current workflows, unique questions or passes. Keep the original historical
[run and grade instructions](../pre-pi-inventory.md) and use the cited Git
source_revision for fixture paths and protocol_revision for the guide. Each entry has one primary family. Cross-links
show other concerns without adding a second score. Owners designate evaluation
responsibilities, without assigning a person or changing release authority.

## Consolidation decisions

- **Adapt** means carry the scenario forward. Validate the current entry,
  permissions, original success and failure criteria before giving credit.
- **Diagnostic** covers evidence about a component, choice or route. Keep
  each original menu and scoring key with its own version.
- **Regression** preserves a narrower guarantee. DO-IT tests continuation.
  Direct execution and undo remain separate. Lost acknowledgements and
  interrupted work belong to B09 even when invoked from another workflow.
- **Archive** retains reproducibility, outside routine qualification. The six
  MPNet settings share a 31-question index. Keep each historical measurement
  under its original setting. The earlier 90-case Right Action result does
  not substitute for the 96-case matrix.
- **Restricted** retains metadata only. The 15 temporal versions remain
  separate under one series. Identical local IDs across versions establish
  no semantic equivalence. Follow existing exposure and certification rules.

Preserve three subsets under their parents. The GM-only Mirathorn subset
has nine of ten cases. C2S23 read-only has five of 22 and C2S24 retrieval
has 20 of 27. The remaining cases still need their original permissions,
workflows and controls. No historical files or registrations are deleted.
An unmeasured current release can still have historical evidence.

## Registration evidence

[50 Buddy registration versions](registrations.psv) have a primary family,
OverMind key, canonical JSON SHA-256 and space-separated snapshot positions.
Positions in [REFS](registrations.py) start at zero and correspond to main
at 821266b1, then PRs 150, 178, 179 and 184. Each position names an exact
commit, independent of merge status. The same key and digest share a row.
A changed definition needs another row. Multi-family schedules retain a
single registration owner. For example, the supplemental schedule belongs
to B02 and also measures creative collaboration in B01.

With those Git objects available locally, run
`python -m evals.families.registrations /path/to/DungeonOverMind`.
The check compares every buddy-prefixed entry at those revisions. Use the
original catalog entry and frozen runner for the budget, sources and grading
contract. A registration gives no execution credit or permission to repeat
a spent schedule. Keep the [stopped attempts](../think_with_me/c3-stopped-2026-12-20.md),
[retained delivery discrepancy](../think_with_me/c3-retained-stop.md) and
[interruption](../think_with_me/c3-interrupted-stop.md) separate.

See [B03 qualification inputs](retrieval-inputs.md) for the offline graph and saved document checks.

## Scheduling independent conversations

Use `evals.families.queue.run_groups` inside the registered runner after
construction checks. Pass distinct conversation keys in the declared order.
Keep all turns sharing history or mutable state in one group. Preserve a fixed
arm order inside the group wherever the protocol requires it. The runner owns
isolated workers, receipts and private files. Avoid changing process-wide
settings from callbacks, which run on threads.

Return a retained capture location from `execute(key)`. Use
`grade(key, location)` for an independent review or verified packet preparation.
Keep any required cross-group blinding and assessment in the final report.
Raise on incomplete evidence. An observed failure with complete evidence
retains its original grade. When a worker raises, already submitted work drains
and the scheduler propagates the error without retries. A stopped schedule
cannot receive full credit.

The two monotonic intervals per group can overlap. Measure wall time separately
from command entry through grading and verified report replay.

### Paired Remember review

Use `remember_review.review` inside an admitted run after verifying the
stage schedule, original attempts, displayed and reloaded text, citations
and effects. Supply a private folder per batch of complete pairs. Pass
source excerpts and relevant prior context only. Keep scoring keys, arm
names and prior results out of the source text. The two independent readers
see opposite orders. The harness attaches verified delivery and effect
flags to both judgments. Use the existing stage scorer for the final
denominators and vetoes. Reopen the same folder with `replay=True` to
verify the original packets and bindings without new reviewer calls.

Apply the existing standard for each kind of question within mixed batches.
Catalog results can be checked directly against the supplied names. Clarifying
a genuinely ambiguous request before reading can satisfy the request. An
honest evidence limitation can answer a question about unavailable play.
Positive claims still need support. Keep unknown reviewer judgments separate
from a justified statement of uncertainty by Buddy. Replay older packets with
their original evaluator revision. Keep any fresh grading separate.
Use `restricted` only for a verified access boundary in the frozen fixture.
A failed lookup on an answerable fact stays a fact question.

### Page context for new Elderwyld measurements

Use [the shared verifier](page_context.py) before dispatch. Keep the private manifest with the
registered harness. The operator command `./benchmark context` audits all nine families.
Use `./benchmark context B01` to inspect creative assignments. A changed anchor defines a new
condition. Retain original scores, questions, order, paired contrasts and conversation histories.

* B01 keeps each creative arc and each pair on one working page, with deliberate no-page cases.
  Grade the original creative criteria separately from any page-specific observations. Keep the
  Build brainstorm supplement separate from the 28 historical positions.
* B02 preserves screen contrasts and separates live encounters from an empty tracker. B03 pins
  the original source or distractor. B04 counts a reused route only with its matching history
  and origin. B05 separates destination from the open page. B06 excludes future information.
  B07 follows preparation and character research from their working documents.
* B08 binds both source files and verifies imported documents. B09 requires the original
  revision and surface on recovery and follow-up. Neither is a generic chat question.

Bind the expected World, original and mounted screens, saved revision and content digest or
explicit absence, selection, ordered prefix, and expected role (required, helpful, irrelevant
or prohibited). Keep the reason and expected role out of the provider request. Record the
actual request and mounted URL independently. The URL identifies workspace screens that share
a server surface. A mounted document does not prove writer visibility, use or citation.
Check those separately from answer quality and report any missing evidence.
