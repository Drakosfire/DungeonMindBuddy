# Supplemental conversation inventory

Run the benchmark in isolated local-operator mode. It needs no account login.
Keep any signed-in Journey or hosted permission claim separate. Never point
this harness at production. A local GM can access multiple Worlds. The
foreign session tests isolation of reads made for the selected World. It
cannot establish a hosted account denial. Retain the inaccessible control in
the denominator and mark that permission proof unknown without its own check.

| Development schedule | Groups | Original Sends | Assessment |
|---|---:|---:|---|
| [Adventure](turns.tsv) | 6 per arm | 20 per arm | Independent A01–10, B01–10 and five pairs. [Creative axes](quality.md) reuse ten replies per arm. |
| [Campaign recall](campaign-recall.md) | 22 | 52 | Nine page contexts × cold plus four ordered prompts, four across pages, three controls |
| [Attribution](quality.md) | 1 | 4 | T01–04 through Home, Build, Adventure, reload and Home |
| [Implicit creative contrast](implicit-creative.md) | 2 | 3 | I01–02 in one conversation and I03 in a fresh copy |

Adventure document and active session count as two contexts of one surface.
The latter three schedules are on the candidate. They total 59 additional
Sends and remain separate from the paired score. Add five recall rows for any
new signed-in page. Keep delivery, action, permission and recovery contracts
as independent checks. The historical [isolated proof](../conversation_first)
does not exercise the mounted product. [Scope](scope.md) is a proposed
frozen-prefix experiment. Separate domain workflows such as encounter
preparation, images and direct edit execution have their own fixtures and
authorizations. Neither sealed transfer nor the GM rehearsal is in this run.

## Operator preparation

Use [supplemental_worlds.py](supplemental_worlds.py) in the common evaluation
overlay. Call `schedule(node)` with the pinned Node executable. Preserve the
group order. Supply only the exact step message to the ordinary composer.
Keep IDs, fixtures, review keys and expected results outside provider inputs.

Provision a fresh empty migrated App database through the disposable benchmark
owner. Set the App connection to a distinct disposable clone before each
`seed(clone, variant, fixtures)`. Seed before app startup, in isolation.
The operator controls the review clock only during fixture creation, including
the tied-session case. Reopen the original session edition, captured encounter,
scene note, foreign scope control and saved Build revision. Retain the record
privately and call `verify(clone, record)` before and after use. Use fresh
copies per group and a separate effects journal. Never infer participation
from the saved roster. A fixture readback is not a conversation measurement.

For the six actual database checks use `TWM_TEST_ADMIN` on loopback and
`TWM_EMPTY_TEMPLATE` containing the pinned empty migrated template identity.
Run `python -m pytest tests/test_supplemental_worlds.py` in the locked
environment. Without this assignment the six database checks skip. No live
run may start from these tests alone. Follow the reviewed research admission.

## Cross-page capture

Pass `journey.Journey(record, steps)` to the paired harness's
`mount.browser(..., arm="candidate", journey=journey)`. This replaces the fixed
Adventure launch and submission validator only for that group. The first URL
pins the fixture World and selected object where applicable. Use the actual
navigation links for later steps. Wait for the transcript and prior sequence
before submitting, and retain the URL parameters, original browser request,
screenshot, server request and independent effect counters. Keep a fresh
effect watch per page. The watch observes changes to initially mounted editors
and checks identity at drain. It cannot see an editor that mounts and vanishes
entirely between observations. No editor is required on pages without one.

Inside the registered operator only, supply the pinned Pi options and App
journal before `turns.record_group`. Call `journey.retain` after final reload,
then retain the ordinary opening projection and campaign read events for
the independent review. Reopen session citations from their visible controls.
A missing citation, failed reopen or incomplete record cannot earn evidence
credit. This is a development capture. Report the separate hosted permission
limitation alongside the results.

## Registered measurement

The [original measurement](pi-conversation-2026-12-21.md) used Slice 2.
Its historical launcher and admission remain pinned to that release.
[Slice 3](pi-read-loop-2026-12-21.md) stays at its historical commit and receipt.
Measure the shipped Slice 4 runtime at `b0b2e1b54f1e465be990412acfc134ea1a187a40`
in the new `buddy-pi-single-loop-supplemental` family. Run only
`--series supplemental`. Keep the reviewed paired comparison separate.
Require one invocation per completed Send and allow up to two reviews with
distinct evidence. The scheduler and registered observer must both agree.
Report all 59 outcomes against retained Slice 3. No hosted permission,
causal or promotion claim follows from this diagnostic run.

1. In an isolated checkout of the candidate in `supplemental_run.PRODUCT`, overlay only
   the reviewed `evals/think_with_me` tree from Buddy and commit once locally.
   Copy the complete tree, including the paired report. Keep a clean worktree.
   Use the locked interpreter and Node from [the paired runbook](../twm-pi.md).
   Install with `npm ci` in both apps/pi-worker and apps/live-control-ui.
   Run `npm run build` in the worker and `node tests/buildConversationHost.mjs`
   in the UI. Retain its printed bundle path.
2. From the product root set `PYTHONPATH=src:.`, `DUNGEON_RESEARCH_ROOT` to
   the trusted OverMind checkout, both auth modes to local_operator, both
   environments to local as specified by `supplemental_run.LOCAL`. Set
   DMB_BENCHMARK_NODE, DMB_BENCHMARK_PLAYWRIGHT and DMB_BENCHMARK_CHROMIUM
   to the absolute executable, installed playwright directory and browser.
   Keep all plans, traces, credentials and captures in private storage.
3. Run `python -m evals.think_with_me.supplemental_run prepare --series supplemental --plan "$private/plan.json" --bundle "$bundle"`.
   Review the exact registration.json against the shared catalog. Preserve prior
   receipts. Run the same command replacing prepare with check. Neither path
   starts a browser or calls a provider. A new candidate needs a fresh reviewed
   registration and product identity. Never use a changed path to repeat work.
4. In an isolated loopback cluster prepare two disposable benchmark templates
   through disposable_benchmark_database, empty migrated App 0293 and the
   evaluation Core migrated through 0029. Grant a separate read-only Core
   role SELECT on the fixture schemas and pg_control_system execution, with
   default_transaction_read_only on. Supply the owner's App URL and the
   read-only Core URL using APP_DSN and CORE_DSN from cohort_capture. Save
   the identity maps returned by the owner as app and core in templates.json.
   No passwords in that file. The owner creates distinct children for each
   group. Initialize only the new World's Graph and publish the fixture Build
   page before switching Core to the read-only role. Use the configured Jev
   and OpenAI credentials. No interactive sign-in.
5. For the single authorized execution replace check with run and add
   `--templates "$private/templates.json" --output "$private/observed"`.
   Use a new output directory. Save the gate receipt, original terminal and
   reload evidence, group removal records and provider identities privately.
   A failed or interrupted dispatch consumes this schedule. Report any
   unreached positions. Do not replay. Record the source and effect audit
   separately from independent answer review. Reapply recall.cjs, quality.py
   and the implicit creative rubric. Preserve the hosted limitation above.

## Historical Slice 3 registration

Use the single-parent evaluation overlay on Buddy `ecf284fcc4514c92b9f5cee334446b5efd54706c`.
The earlier Slice 2 run is preserved at its original overlay and admission.
Only the historical launcher accepts `--series supplemental` or `--series proof` for
each prepare, check and run operation. Each has an independent reviewed
registration and fresh receipt. The supplemental digest must still match
the exact 59 Send schedule from Slice 2. Score it under the same rubrics.
Neither series permits a repeated Send or changes the promotion hold.

Slice 3 used three additional fresh Worlds for the proof, all mounted on Adventure
with the same saved ferry scene. One World has a page about Lysandro. The
second has a different person in its only saved page. Ask the identical
question on both. Verify opened text and citation, or a specific statement of
missing support. In the third World, request an invention. Check the cue,
player choice and absence of retrieval. Record source reads, delivery,
reloaded conversation, cost, original keys and effects separately. Keep the
three examples out of the 99 scored Sends. Use the full product diff for
both diagnostic series. Neither isolates a single mechanism.

When the browser asks to include session context, retain the exact marked
quote separately from the surrounding visible passage. Check the passage
against the original writer projection and the matching selected record
during replay. Old quote-only receipts retain their original checks. Never
count extra context as a new read, a second quote or an additional source.

The current browser requests `?include_context=true` and appends
`&include_related=true` only for answers with multiple session citations.
For each quote retain the server indices and visible numbered source links.
Verify their positions in answer order against the same World, run and review
revision in the saved ledger, excluding the clicked citation. Never treat
a displayed link as a new read or as proof of a claim. Archived context-only
readers use `context_only=True` on offline replay, selected by product pin. Replay requires the corresponding receipt marker.
Only archived pre-context builds use `legacy=True` in offline replay or
continuity inspection, selected from the registered build before reading
receipts. Never infer legacy status from a missing marker or retry a
failed current check as legacy. Historical pinned readers remain unchanged.
