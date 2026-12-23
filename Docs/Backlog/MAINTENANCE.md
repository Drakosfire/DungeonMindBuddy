# Buddy maintenance follow-up queue

This queue holds the maintenance items explicitly transferred out of the root product backlog. A transfer keeps an item open; it does not imply completion, priority, or authorization to implement. The component owner remains responsible for the technical boundary.

## Existing implementation lanes

The open PR and its owning roadmap or issue own pending changes, review, and
holds. Recheck the exact head and dependencies before adopting an older draft.
These paths still have work in review and are outside the document cleanup:

| Boundary | Existing owner |
| --- | --- |
| Local pytest and isolated benchmark database admission | [#5252](https://github.com/Drakosfire/DungeonMindBuddy/pull/5252), [#5256](https://github.com/Drakosfire/DungeonMindBuddy/pull/5256), [#5259](https://github.com/Drakosfire/DungeonMindBuddy/pull/5259) |
| Conversation citation recovery and host-side tool metadata | [#5269](https://github.com/Drakosfire/DungeonMindBuddy/pull/5269), [#5257](https://github.com/Drakosfire/DungeonMindBuddy/pull/5257), [#1764](https://github.com/Drakosfire/DungeonMindBuddy/pull/1764) |
| Production compatibility and isolated release rehearsals | [#4559](https://github.com/Drakosfire/DungeonMindBuddy/pull/4559), [#4507](https://github.com/Drakosfire/DungeonMindBuddy/pull/4507), [#4359](https://github.com/Drakosfire/DungeonMindBuddy/pull/4359), [#4356](https://github.com/Drakosfire/DungeonMindBuddy/pull/4356) |
| CI qualification and independent shadow evidence | [CI delivery roadmap](../Roadmaps/ROADMAP-ci-delivery.md), [#2288](https://github.com/Drakosfire/DungeonMindBuddy/pull/2288), [#2298](https://github.com/Drakosfire/DungeonMindBuddy/pull/2298), [#2302](https://github.com/Drakosfire/DungeonMindBuddy/pull/2302) |

## Open follow-ups

| Candidate | Component owner | Evidence and next check |
| --- | --- | --- |
| Prove full-turn acquisition coverage in the Shepherd evaluator | Buddy retrieval evaluator | Shepherd replays 801 and 803 on the retained App clone recorded zero calls in monitored discovery and materialization paths, with one saved-body read for open-page validation. The timed replay completed in 5.11 seconds. Extend coverage from request admission through worker closure, report discovery and materialization separately, and validate the expanded capture with a no-search Shepherd request and a source-required control. Keep uncovered paths unknown and preserve the existing clone data. This is follow-up to the shipped Build fix and carries no Plan release dependency. See [the negative-retrieval evaluator guide](../../evals/negative_retrieval/README.md) and [fixture validation PR #5039](https://github.com/Drakosfire/DungeonMindBuddy/pull/5039). |
| Give retained PDF shortcuts a browser storage lifecycle | Buddy Build frontend | [#3380](https://github.com/Drakosfire/DungeonMindBuddy/pull/3380) shipped removal and passed 19 focused tests. In a synthetic Chrome run with 50 selected-World shortcuts and 200 reads per scenario, scans averaged 0.034, 0.104 and 0.518 ms across 100, 1,000 and 5,000 storage keys. A simulated World-scoped lookup averaged about 0.01 ms and serialized 50 entries in 9,991 ASCII bytes. Revisit indexing when representative profiles show a user-visible preview delay or report quota pressure. Any storage change must preserve legacy shortcuts and cross-tab updates and verify World isolation. |

### Bounded retirement audit: non-World Plan proposals

Assess whether the old `/api/live/plan-document-edit/propose` producer and
its client wrapper can be retired. [#2104](https://github.com/Drakosfire/DungeonMindBuddy/pull/2104)
contains the earlier proposal and tests, but is not an accepted current-source
deletion plan.

At the 2026-11-24 source inspection, the non-World wrapper had no other
in-repository callers. The separate World proposal endpoint still had a Plan
conversation caller, and existing tests covered historical proposal readback
and retries. Repository search cannot rule out external clients or establish
the contents and recovery needs of real retained histories.

Before proposing retirement, re-anchor and verify in-repository and outside
callers, route exposure and compatibility expectations; trace historic
non-World and World proposal data, recovery, retry and replay; and prove the
World endpoint, current authoring and retained histories remain intact at their
owning boundaries. Decide the intended response for a retired endpoint and
keep any unresolved evidence explicit. This is an audit, not authorization to
delete routes, data or tests.

### Operational follow-ups

Linked issues own status and next actions. The pinned links preserve the exact original rows and measurements; they are evidence, not parallel queues.

| Follow-up | Component owner | Next decision and evidence |
| --- | --- | --- |
| Make the README synthetic recap example runnable | Buddy contributor onboarding | Finish exact Plan recap readback before publishing the synthetic walkthrough; the draft procedure stays in [#3413](https://github.com/Drakosfire/DungeonMindBuddy/pull/3413). [Owning issue #3534](https://github.com/Drakosfire/DungeonMindBuddy/issues/3534) · [Prior evidence](https://github.com/Drakosfire/DungeonMindBuddy/blob/6b2d4844fd4e0045f55042c3c88dce5c00be583b/Backlog.md#L80) |
| Run legacy statblock dogfood against a disposable session copy | Buddy local dogfood | Run the supported disposable browser rehearsal; keep tracked seed data unchanged. [Owning issue #3573](https://github.com/Drakosfire/DungeonMindBuddy/issues/3573) · [Prior evidence](https://github.com/Drakosfire/DungeonMindBuddy/blob/6b2d4844fd4e0045f55042c3c88dce5c00be583b/Backlog.md#L81) |
| Decide the remaining local dogfood reset-tool lifecycle | Buddy Combat and local dogfood | [#3983](https://github.com/Drakosfire/DungeonMindBuddy/pull/3983) retired the obsolete checker only. Retain the reset tool while the disposable rehearsal in [#3573](https://github.com/Drakosfire/DungeonMindBuddy/issues/3573) uses it; decide any later retirement after caller and replacement coverage are established. |
| Verify exact World admission through the hosted proxy | Buddy frontend and hosted auth | Confirm exact admission and measure it through the target proxy after public release; the local route/client slices already landed. [Owning issue #3541](https://github.com/Drakosfire/DungeonMindBuddy/issues/3541) · [Prior evidence](https://github.com/Drakosfire/DungeonMindBuddy/blob/6b2d4844fd4e0045f55042c3c88dce5c00be583b/Backlog.md#L83) |
| Verify hosted theme notice delivery | Buddy statblock UI maintainers, with release-owner acceptance | The [theme provenance record](../../apps/live-control-ui/src/statblocks/render/statblock-theme/README.md) documents the original Buddy SVG replacing the JPEG whose image-specific permission was unresolved. Four unchanged fonts embed Solbera and Ners / CC BY-SA 4.0. Home links a built font notice; [#4062](https://github.com/Drakosfire/DungeonMindBuddy/issues/4062) still owns verifying notice delivery on the actual selected deployed release. Source replacement alone does not close original finding38 or claim deployment. |
| Provide a shared WorldGraph readiness snapshot | DungeonMind WorldGraph maintainers | Buddy integrates only after the upstream snapshot contract is published. [Owning issue #187](https://github.com/Drakosfire/DungeonMind/issues/187) · [Prior evidence](https://github.com/Drakosfire/DungeonMindBuddy/blob/6b2d4844fd4e0045f55042c3c88dce5c00be583b/Backlog.md#L88) |
| Recheck four retained verifier allocations after their Graph work lands | Buddy CI tooling, with Buddy Graph frontend sign-off | Preserve unique verification evidence and require Graph owner disposition before disposing of any checkout. [Owning issue #3540](https://github.com/Drakosfire/DungeonMindBuddy/issues/3540) · [Prior evidence](https://github.com/Drakosfire/DungeonMindBuddy/blob/6b2d4844fd4e0045f55042c3c88dce5c00be583b/Backlog.md#L90) |
| Confirm permitted frontend skips | Buddy CI tooling | Decide whether the browser-dependent Build case belongs in release qualification. [Owning issue #3610](https://github.com/Drakosfire/DungeonMindBuddy/issues/3610) · [Prior evidence](https://github.com/Drakosfire/DungeonMindBuddy/blob/6b2d4844fd4e0045f55042c3c88dce5c00be583b/Backlog.md#L91) |
| Measure repeated PDF OCR process and page rendering costs | GenerationEngine private OCR maintainers; Buddy Build integration owner | Original cost profiling is complete and the serving implementation is retained. [#3577](https://github.com/Drakosfire/DungeonMindBuddy/issues/3577) owns the separate candidate HTTP lifecycle, quality and integration qualification before any rollout. Do not repeat the original profiling or treat a retained-model microbenchmark as production qualification. |
| Bound saved document list reads for large Worlds | Buddy application state and Plan/Build | Finish the Plan picker migration without breaking exact document selection. [Owning issue #3551](https://github.com/Drakosfire/DungeonMindBuddy/issues/3551) · [Prior evidence](https://github.com/Drakosfire/DungeonMindBuddy/blob/6b2d4844fd4e0045f55042c3c88dce5c00be583b/Backlog.md#L94) |
| Decide whether to index deployed conversation library pagination | Buddy application-state owner | Measure the deployed pagination query before adding an index. [Prior evidence](https://github.com/Drakosfire/DungeonMindBuddy/blob/6b2d4844fd4e0045f55042c3c88dce5c00be583b/Backlog.md#L104) |
| Decide retention of the relocated entity audit and manifest | Buddy documentation and recap evaluation | Retain tested entity profiles; decide retention for the adjacent report and manifest only. [Owning issue #3536](https://github.com/Drakosfire/DungeonMindBuddy/issues/3536) · [Prior evidence](https://github.com/Drakosfire/DungeonMindBuddy/blob/6b2d4844fd4e0045f55042c3c88dce5c00be583b/Backlog.md#L109) |
| Check ownership of the standalone hub timeline rebuilder | Buddy recap evaluation and private evidence-storage owner | Retain the documented lab CLI and verified exact replay. [#3575](https://github.com/Drakosfire/DungeonMindBuddy/issues/3575) owns the unique ignored input: select a private durable locator and verify its digest and 19-row replay before any relocation or deletion. Operator confirmation is not a new gate for retaining the useful CLI. |
| Revisit Graph descriptor batching if live traces show recurring multi-ID fallback | Buddy local Graph review | Revisit batching only if live traces show recurring multi-ID fallback. [Prior evidence](https://github.com/Drakosfire/DungeonMindBuddy/blob/6b2d4844fd4e0045f55042c3c88dce5c00be583b/Backlog.md#L113) |
| Verify event-driven frontend reload before changing the polling default | Buddy local tooling | Prove non-local filesystem hot reload before changing the polling default. [Owning issue #3611](https://github.com/Drakosfire/DungeonMindBuddy/issues/3611) · [Prior evidence](https://github.com/Drakosfire/DungeonMindBuddy/blob/6b2d4844fd4e0045f55042c3c88dce5c00be583b/Backlog.md#L125) |
| Reproduce the Old Bath House extraction failure | Buddy Build extraction | [#3531](https://github.com/Drakosfire/DungeonMindBuddy/pull/3531) owns the database-backed extraction fix; the Old Bath House is the acceptance example, not a duplicate ticket. Retain the exact committed-revision and stale-source checks from [#2389](https://github.com/Drakosfire/DungeonMindBuddy/pull/2389). |

### Repository retirement decisions

The shipped demolition and verification record is [pinned here](https://github.com/Drakosfire/DungeonMindBuddy/blob/6b2d4844fd4e0045f55042c3c88dce5c00be583b/Backlog.md#L46-L73). Unresolved decisions remain with their owners; resolved entries point to their disposition below. This inventory does not authorize deleting code, paths, or artifacts.

- **Design Agent export:** [#2406](https://github.com/Drakosfire/DungeonMindBuddy/pull/2406) retired the standing role. The [source manifest](../Design/INDEX-design-agent-source-set.md) records the repository mirror and the separately managed Project Sources snapshot. Verify both sets of consumers before retiring the mirror.
- **Retired Graph/Combat routes:** coordinate with #2405 and the API owners; verify outside callers, the HTTP 410-to-404 boundary and replacement coverage. #2710 retired only the CLI probe.
- **Static Combat importer and viewer:** retain until World-owned import covers saved inputs or the operator retires them; verify seeding and fixtures.
- **Standalone Graph demo:** resolved as historical-only lab retention in [#4014](https://github.com/Drakosfire/DungeonMindBuddy/issues/4014), below; no pending retirement or current-lock qualification is implied.
- **Extraction lab outputs:** preserve the production recap runner, pinned restores, active-provider evidence and unique inputs. The exact original record contains the storage sizes, restore evidence and downstream references.
- **Corpus and adopted World evidence:** preserve exact bytes, provenance and replay proof. [#3579](https://github.com/Drakosfire/DungeonMindBuddy/issues/3579) records verified recovery and retirement of one checkout duplicate; it does not authorize changes to other evidence.
- **Legacy import CI:** retain until the contract retires or replacement coverage proves parity, idempotence and rollback.

## Resolved dispositions — 2026-12-11

- **Local World binary attachment profiling:** [#3548](https://github.com/Drakosfire/DungeonMindBuddy/issues/3548) closed as completed. The [profiling record](https://github.com/Drakosfire/DungeonMindBuddy/blob/ea9726ca8e9730f2cea0f7cb323bf190f0c7bf62/Backlog-DONE.md) preserves 14 MiB restore, notes-save, export, and ZIP integrity evidence. Notes still rewrite unrelated attachments. Any storage redesign belongs to [the existing notes lane #2219](https://github.com/Drakosfire/DungeonMindBuddy/pull/2219).

## Resolved dispositions — 2026-11-24

- **Hosted Build Recap HTTP 405:** [#4613](https://github.com/Drakosfire/DungeonMindBuddy/pull/4613) mounted launch and recovery on the production Build extraction router. On [serving release #4624](https://github.com/Drakosfire/DungeonMindBuddy/pull/4624) at `6bb6241a`, a signed-in Buddy Cloud Pilot launch reached reviewable and **Check saved extraction** reopened the same run after reload. The server recorded one launch and HTTP 200 recovery. The ungranted World and developer preview route returned HTTP 403.

## Resolved dispositions — 2026-11-18

- [#3529](https://github.com/Drakosfire/DungeonMindBuddy/issues/3529) and [#3582](https://github.com/Drakosfire/DungeonMindBuddy/issues/3582): the regrader and Hermes spike installer are retained as documented tooling; retirement is not being pursued.
- [#3554](https://github.com/Drakosfire/DungeonMindBuddy/issues/3554): the original #575 fixture remains sealed historical evidence; [#3991](https://github.com/Drakosfire/DungeonMindBuddy/pull/3991) retired the final unusable wrapper. Exact recapture of the missing original World is not claimed.
- [#3544](https://github.com/Drakosfire/DungeonMindBuddy/issues/3544): [#3992](https://github.com/Drakosfire/DungeonMindBuddy/pull/3992) retired the two historical contribution-bundle checkout copies with exact Git recovery evidence.
- [#3579](https://github.com/Drakosfire/DungeonMindBuddy/issues/3579): [#3626](https://github.com/Drakosfire/DungeonMindBuddy/pull/3626) retired the duplicate adoption bundle after verified recovery and replay. Preserve its pinned bytes and procedure.
- [#3570](https://github.com/Drakosfire/DungeonMindBuddy/issues/3570): [#3983](https://github.com/Drakosfire/DungeonMindBuddy/pull/3983) retired only the obsolete checker; the reset-tool residual remains open above.

- [#3588](https://github.com/Drakosfire/DungeonMindBuddy/issues/3588): [#4019](https://github.com/Drakosfire/DungeonMindBuddy/pull/4019) retired eleven correction JSON checkout copies after exact Git recovery and isolated historical checks. Original private inputs remain unchanged; recovery and historical setup limitations stay documented.
- [#3585](https://github.com/Drakosfire/DungeonMindBuddy/issues/3585): retain the three documented adoption recovery commands. Fresh isolated PostgreSQL and help checks passed. Operator use was not confirmed; it is not a remaining permission gate for retention.
- [#4014](https://github.com/Drakosfire/DungeonMindBuddy/issues/4014): retain the historical Graph replay/protocol lab. [#4016](https://github.com/Drakosfire/DungeonMindBuddy/pull/4016) separated it from production; [#4023](https://github.com/Drakosfire/DungeonMindBuddy/pull/4023) documents the matching historical checkout with native PostgreSQL and browser restart/readback proof. The current-launcher/current-lock hybrid and hosted release remain unqualified.

- **Full Live Control source bundle:** retain the supported full API and fresh inventory. The compact session picker and typed responses shipped; [#4031](https://github.com/Drakosfire/DungeonMindBuddy/pull/4031) removed discarded auxiliary scans with full DTO parity. [The builder](../../src/live_play/source_bundle.py) documents label/filter/global-total semantics and shared legacy IDs. The original finding required preserving the full endpoint; retirement and operator confirmation are not outstanding acceptance gates for retaining it. Buddy local runtime/corpus maintainers should revisit reuse only under representative request pressure, preserving freshness and coverage. Future semantic changes still require caller disposition. [#4027](https://github.com/Drakosfire/DungeonMindBuddy/issues/4027) records the completed snapshot derivation, logical artifact I/O and freshness verification.

- **Local derived snapshot:** pure derivation and refresh persistence are separate; retain current refresh triggers. Disposable local state/basic-surface/combined-surface GETs each perform four logical session-store reads and one snapshot write. Layout PUT writes only the layout; subsequent reads reflect it. Local Chat, direct event append and new-app readback preserve freshness; pure derivation leaves snapshot bytes/mtime unchanged. [#4027](https://github.com/Drakosfire/DungeonMindBuddy/issues/4027) records the measured original acceptance. Counters are not all-request or production I/O. Changing when the non-authoritative snapshot is written would be a new policy decision requiring consumer tracing, not unfinished cleanup in this finding.

## Transfer record

- **2026-11-14 (operator local date):** Reconciled the cleanup sweep from [the pinned root backlog](https://github.com/Drakosfire/DungeonMindBuddy/blob/6b2d4844fd4e0045f55042c3c88dce5c00be583b/Backlog.md#L74-L126). Release verification moved to the [release rehearsal checklist](../Runbooks/RELEASE-REHEARSAL-buddy-checklist.md); lazy-chunk recovery remains an implementation decision above. Party-hub research remains in the product idea index. All remaining operational rows and the repo-demolition residuals route here, with issues retaining ownership where present. No open gate was marked done by the transfer.
- **2026-11-13:** Transferred three items via [#3221](https://github.com/Drakosfire/DungeonMindBuddy/pull/3221), preserving the [pre-transfer record](https://github.com/Drakosfire/DungeonMindBuddy/blob/618f62faa1da66c978a7e58e219622031985ede4/Backlog.md#idea-follow-up-cleanup-and-optimization-sweep). The shared/disposable APP-STATE warning and definitive World-create retry are complete ([#3378](https://github.com/Drakosfire/DungeonMindBuddy/pull/3378), [#3379](https://github.com/Drakosfire/DungeonMindBuddy/pull/3379)); the PDF shortcut lifecycle residual remains open above. Shortcut removal shipped in #3380, not the whole storage-lifecycle idea.
