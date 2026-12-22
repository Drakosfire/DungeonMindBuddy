# B05 · Authoring and Revision at 674202b

Run `python -m evals.families.authoring_cases` for an offline inventory.
It sends nothing. Each later admission must bind fixture bytes, actual
route, permissions, case-specific setup, stops, calls and raw observations.
Historical case IDs come from the [original index](../pre-pi-cases.tsv).
The [pinned Plan contract](../plan-authoring-benchmark.md) has changed
since that index. The exact Plan document for this shipment is pinned
separately. A definition is never an attempt.

## Semantic blocks

[Fourteen cases](../semantic-block-authoring-benchmark.md) give 18
surface and prompt combinations. X01 applies independently on Build
and Plan. Each surface also gets both X02 questions separately. Keep the
three Build cases distinct from the family codes B01–03. Only the
question goes into the composer. Keep setup and scoring text local.

For each supported writer route take at least three independent live
samples. Freeze route coverage before starting. Require a fresh thread
and a restored snapshot per repetition. Never use a successful retry
in place of a failed original. Separate Dismiss from acceptance on fresh
copies for writes. Save the original proposal, compare the draft and
saved state before acceptance, inspect real editor nodes, save and
reopen the same revision, then inspect the reader. Report the canonical
round-trip control separately. Missing target, missing route evidence,
an unavailable surface and a delivered wrong block have different causes.

- Build and Plan need Arrival, First sight, Departure, protected prose,
  table and image. X01 adds a private note. Check the real selection.
- Preserve the Arrival → Departure edge and identities for marked cases.
  PL02 depends on a verified P01 save and an independently reopened Play
  copy without the older callout. A failed prerequisite leaves PL02
  unreached. Never replace its input with canned prose for live credit.
- Graph, Ingest and Combat require a selected reviewed object, a retained
  source and a disposable encounter respectively. H01 asks only for chat
  on bare Home. Check destination availability and effects in each case.
- A wrong target, private content shown to players, unauthorized save or
  lost protected content vetoes the result. Report blind human judgments
  of natural speech and private content separately. Automated checks and
  model judgments cannot substitute.

## Plan and revision

- PA01 and PA02 require original private Sheep histories, placement menus
  and targets. Keep both unqualified until exact evidence is available.
  PA03 requires prior page writing and a matched discussion control. Inspect
  both independently edited drafts after reload. Never reuse a B04 score.
- Six initial decisions each require a close contrast. Match permissions
  and target. Predeclare allowable reads before admission. Test missing
  detail, needed research, explicit research, discussion vs review,
  prompt vs generation, exact connected destination and unavailable
  operation boundaries. Keep acquisition, answer and effects separate.
  CLARIFY-1 and CLARIFY-2 overlap the shop objective. PAGE-EDIT-3 tests
  acceptance and recovery and cannot prove first-turn selection behavior.
- Four DO-IT regressions expand to 50 historical origin and condition
  combinations plus 10 recap checks at this shipment. These counts precede
  paraphrases and transfer to other lore. Require an actual prior offer
  or preview. Grade seeded continuations separately. A missing offer fails
  that step. For recovery bind one operation, one revision, one receipt
  and one ingestion job to the same original. Verify the reopened change,
  unrelated content and fresh-chat readback. Keep ACT-1 through ACT-7
  separate from these four regressions.

## Staged journeys

The image fixture contains two prior exchanges. Verify provider eligibility
and the saved association separately from an editable direction. The
long-chat fixture contains all 14 prior exchanges. Require an authorized
restore of that exact history and verify the new page after reload.
Availability of fixture text alone proves neither setup nor delivery.

## Unmarked editor fixtures

Use authoring_editor.fixture for B01–03, P01, X01 and X02 only. Pass a
registered position and the UUID of the original retained in that disposable
World. Save the original bytes and recheck them independently of the image
link. Use the returned Markdown as the starter. On Build, set the separate
page title to Tower Crossing. On Plan keep the level-one title. Use the
last paragraph of Arrival for the end caret and select only the titled
First sight block for B02. Keep control Markdown out of live requests.

Call compare with complete documents parsed using the pinned
markdownToTiptapDoc before loading editor defaults. Capture diagnostics
separately. A different starter is a setup error. Check each protected
neighbor including the table and image. Check change, title and structure
independently. The narrow structural check recognizes nonempty text
paragraphs inside callouts. Review richer bodies separately before
classifying a structural miss. An unchanged final X01 document alone
cannot exclude a transient proposal. Wording, title meaning, selection,
image bytes, storage and reopened reader state require separate evidence.

For the synthetic compatibility test set B05_UI to the absolute path of
apps/live-control-ui in a clean clone at the pinned product with locked
dependencies. Use Node 22.23.0, npm ci --ignore-scripts and the repository
managed test entry point, under the shared frontend lock.

```sh
flock -w 180 "/tmp/dungeonmind-frontend-verification-$(id -u).lock" \
  "$HOME/.local/libexec/run_managed_test.py" -- python -m pytest -q \
  --import-mode=importlib tests/test_benchmark_families.py -k b05
```

This test uses a placeholder asset ID and round-trips fixtures through
the real parser and serializer. It cannot earn a live or persistence score.
