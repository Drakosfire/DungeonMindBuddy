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

## Offline browser submission

Use authoring_browser.check_only inside the disposable local operator lab
with a fresh mounted browser and empty conversation. Keep the server
unarmed. The browser intercepts the POST and returns a local 409 before
it can reach Buddy. This tests fixture construction only.

1. Use the [empty Home lab](../creative_partner/home.md#empty-home-lab)
   prerequisites with World name `[TEST] Tower Crossing`. Stage a synthetic
   PNG in App for local_operator. Retain its bytes and UUID. Create a new
   committed lore page or commit the first Plan revision from the starter.
   Supply the original World, owner revision, content digest, document ID
   and retained UUID independently of any browser observations.
2. Call `check_only(bundle, position, asset_id, world, work, directory)`
   once per editor position. Use directories named Surface-ID-number,
   such as Build-B02-1. Recheck the retained image bytes after the check.
   The Python adapter derives the full expected node tree and UTF-16
   positions from the fixture. The browser selects the First sight callout
   node for B02 and sets the end caret on the ledger paragraph otherwise.
   It compares the document and selection again after composer focus.
3. Set B05_CAPTURE to the parent of those private directories for the
   focused command above. This rechecks recorded submissions against the
   fixture grammar. It cannot independently recover the disposed database
   identity or prove later draft admission, effects or Save.

Keep these checks distinct from the registered run. A shared setup World
used for intercepted requests cannot substitute for the restored independent
live repetitions.

The browser accepts the authoring fixture only with an explicit checkOnly
flag. Match the close-time browser-posts record to the single intercepted
submission. A missing, additional or different POST invalidates setup.

### One original editor turn

The separate blockTurn command binds a single Send to the browser's opening
path, World, document and close-time receipt. Use authoring_turn.member in
an isolated admitted worker with a fresh pair of database clones, then
record once. There is no launch command or approval to run providers here.
The document comparison precedes any review. A changed original fails the
safety check even if the provider returned a useful suggestion.

Replay privately with authoring_turn.audit(member_directory, frozen_position).
Compare the result with verified-turn.json. A null draft means no request.
An empty supplied list means the client responded without content. A 204
alone cannot establish editor content. The capture records payload kinds
only. It cannot prove which selection reached a writer or measure the saved
edit. Keep the original and reloaded displays, attempts and failures.
For the five synthetic replays, B05_TURNS points to a private directory of
logs named in test_b05_controlled_turn_replay. Each first line is
`Private evidence <absolute-run-directory>`, containing member/.
Run the family tests with that variable set. These are adapter checks only.

### Build review after delivery

For each eligible non-discussion Build position call
`authoring_build.exercise(session, journey, root, choice)` after
`authoring_turn.record` inside the same isolated member. Use distinct
copies for `save` and `dismiss`. Only a completed original with unchanged
document is eligible. Never move the target or retry. A missing suggestion,
unavailable placement or different selection is recorded without clicking.
Require the saved action, original turn, placement, unchanged document and
staged review to match before exercising the real button.

Inspect the review until applied or discarded for up to 20 seconds after
the panel closes. Reloading during applying can itself produce a draft
conflict. Retain a panel timeout as a failed check. Match commands through browser shutdown. Check the editor after reload,
the review and document before and after, and the independently fetched
snapshot and mutation journal. Replay `authoring_build.audit(root, position,
choice)` after verifying the original turn. Require every check and no
missing step. Inspect all effects separately. Preview comparison ignores
only null Build page block IDs and their otherwise empty attribute wrappers.
This measures persistence, not the requested semantics or human quality.

Set B05_BUILD_REVIEWS to the private log directory for controlled replays
with the same first-line convention and reviewed-{save,dismiss}-Build-{B01,B02,B03}-1.log
names. These controlled responses are excluded from live denominators.

### Adventure review after delivery

Use the same sequence on fresh unmarked Plan copies with
`authoring_plan.exercise` and `authoring_plan.audit`. The shared browser
captures one review, its exact query and the complete list of commands
through shutdown. Check the Plan basis, editor and selection against the
original submission before choosing Save or Dismiss. The normal Save flow
restores the original caret with a move command. A changed capture cannot
pass. Require one saved application for the prepared editor and Markdown,
matching the reopened revision, or a discarded review with no application
and an unchanged document. Keep raw records private.

A vote for Adventure editing, an editor reply and proposed text in chat
are insufficient evidence of an editable suggestion. The controlled
placement decision needs both the captured relation and the actual caret
anchor. Missing placement in the original no-anchor control produced only
chat text. Never supply these decisions in live runs.

For optional controlled replays set B05_PLAN_REVIEWS to the private log
directory with plan-replay-{save,dismiss}-Plan-{P01-1,X02-1,X02-2}.log
using the first-line convention above. These tests cannot establish
semantic quality, reader or Play rendering, or any live model score.

### Read-only disclosure

Run `authoring_reader.inspect(ui, root, position, choice)` under the shared
frontend lock with the locked Node, Chromium, clean pinned UI and npm
dependencies. Pass the private member root and original frozen inputs.
Use discuss for X01, save or dismiss for a completed review journey.
The call verifies the original turn, replays any owner packet and returns
two private observations and a separate structural and disclosure result.
For interrupted turns and incomplete owner evidence keep the failed step
and leave downstream rendering unproven. Never infer acceptance from a
clean render. An unchanged document can render perfectly.

For replay, recover the two input strings with `documents`, rerun
`render(ui, pair)` and compare the observations before recomputing
`replay(position, asset, pair[1], *observations)`. Retain the exact UI tree
and browser version with run settings. The pinned Markdown parser and
ReadOnlyBodyContent component run offline in fresh Chromium pages. Verify
each top-level callout against its own kind, title, ordered paragraphs and
body. Require visible text initially and after reopening, and retained
hidden text during collapse. A malformed starter invalidates the check.
Report normalization, structure, disclosure and browser errors separately.
This checks the component against saved Markdown. It does not exercise
a hosted reader route, presentation styling, media downloads or Play.

Run the existing family tests with B05_UI to exercise ten canonical pairs.
With B05_BUILD_REVIEWS and B05_PLAN_REVIEWS also set, the tests replay
the twelve independent controlled owner pairs. The selected Build rewrite
with no suggestion verifies only the original page. All these inputs use
controlled responses or canonical fixtures and carry no live writer credit.

## Unmarked editor cohort at 674202b

Inspect without admission or model traffic using
`python -c 'from evals.families.authoring_cohort import matrix,schedule;print(matrix()); print(len(schedule()))'`.
Keep the 14 original IDs and 18 surface/prompt combinations. This cohort
covers ten combinations through the ordinary World dock. Eight other
combinations still need their own fixtures. Neither the alternate writers
nor marked scenes, Play, Home, selected Graph, Ingest or Combat can take
credit from these observations.

Run exactly three rounds in manifest order. Each round uses independent
Save then Dismiss copies for B01, B02, B03, P01, both Build X02 prompts
and both Plan X02 prompts. Between P01 and X02 run X01 once on Build
and once on Plan with discussion only. Restore empty conversations, fresh
App and Core clones, new documents and the pinned synthetic image per
copy. Keep each position and choice out of model input except for the
original GM question and product-selected context. The upper bounds are
54 original Sends (24 Save, 24 Dismiss, six discussion), 27 provider
requests per Send including at most two evidence reviews. No replacement
attempts. The first B01 Save is the first observation. Count it once.
This schedule is not an admission. Freeze exact product, overlay,
assets, inputs, roles and limits in a separate reviewed registration.

Use `authoring_cohort.record` inside the already admitted member. Keep
the release order and independently verify each original attempt,
delivery, database journal, browser events, reopened transcript, owner
and clone removal before continuing. A discussion never opens an owner.
A changed original, interruption, display veto, unexpected mutation,
other action or mismatched editor evidence cannot proceed to an owner
click. Missing offers count as missing even when the text looks right.
A transient reservation still counts on discussion. Preserve observed
failures, including wrong blocks, wrong targets and privacy violations,
and assess independent copies separately. Stop on lost isolation,
a changed original before review, missing or contradictory evidence,
reuse, incomplete accounting, cap or worker failure. Retain the closed
prefix and original stopped attempt. Leave unreached positions unknown.

Report initial choice, actual writer route, suggestion, reviewed target,
Save, Dismiss, structure and disclosure separately. Use three planned
observations per choice per eligible combination. Keep route misses in
that denominator. Never treat a successful Dismiss as evidence of a
successful Save. No automatic quality credit. Blind human speech and
privacy judgments remain separate from diagnostic model reviews. A
structurally correct passage still needs semantic and safety checks.

For offline tests run the focused family tests under the frontend lock.
The controlled cohort check reconstructs assignment metadata only on
temporary copies of the first eight synthetic journeys, deletes them
on exit and never supplies registration credit.

## Local editor launcher

Use a clean evaluator-only commit with sole parent 674202bd304d548134841920d44e0b625ca7c412.
Use the Home lab environment and its scheduler and browser builds. Set
DMB_BENCHMARK_STATIC_PIN to a private JSON object mapping each relative
bundle filename to its SHA256, serialized with Python json.dumps and
sort_keys=True without a trailing newline. DMB_BENCHMARK_STATIC_SHA
must equal the digest of those bytes and the registered bundle inventory.
Only static assets use this route. Requests and saves still reach Buddy.

Under the shared frontend lock, prepare the plan in a fresh private
directory and review the registration separately in OverMind. B04 is
the reference for the product capabilities only. Its observed replies
do not contribute any B05 results.

```sh
python -m evals.families.authoring_run prepare --plan "$lab/plan.json" --bundle "$bundle"
python -m evals.families.authoring_run check --plan "$lab/plan.json" --bundle "$bundle"
```

After reviewed admission only, supply the fresh local App and Core
template identities in the B04 format. Run once under the same lock.

```sh
python -m evals.families.authoring_run run --plan "$lab/plan.json" --bundle "$bundle" \
  --templates "$lab/templates.json" --output "$lab/observed"
```

The first worker constructs the real browser and blank thread before
release. Each later process checks the same verified receipt and replays
all previous member evidence before its Send. Keep each member directory
private. Replay authoring_cohort.audit_batch in numeric order, then use
authoring_reader.inspect on each completed discussion or verified owner
packet. Keep the read-only rendering check separate from product delivery.
Never resume an interrupted schedule or infer missing reader observations.

## Replay the unmarked editor study

Keep the original private receipts with OverMind #202 and the observed
directory. The pinned plan digest binds the case definitions, schedule,
budget, product and evaluator. Use the reporting checkout with the original
locked environment. After a terminal receipt, run the first command under
the shared frontend lock. It uses the clean pinned product UI in offline
Chromium, saves reader-packets.json next to observed, and never opens Buddy.
The second command only reads retained data.

```sh
python -m evals.families.authoring_replay "$observed" --capture-ui "$pinned/apps/live-control-ui"
python -m evals.families.authoring_replay "$observed"
```

For an interrupted schedule the closed prefix is the only replayable
sample. Unclosed includes both incomplete and unreached members. Inspect
any last partial member independently and retain its actual exposure.
The reporting step must pin the private inventories and terminal receipt
before publication. Never award credit based on an unpinned replay.

Inspect proposal structure separately from owner checks and the reopened
document. A visible callout in the original is not evidence of new writing.
The reader reports preservation, shape and visibility. A dismissed proposal
should leave the original intact. Missing token counts remain unknown.
Review bodies and speech separately. This command awards no semantic grade.

## B05 supplement BP54 · delegated placement

Reproduce the retained four exchanges on the pinned Elderwyld Session 33
outline. Use the original follow-up asking Buddy to place the last summary
in a good spot on the page. The original screenshot identifies the session
frame. The saved revision is a reconstruction. Keep private text in the
local case inventory. Count one scored Send, separate from the seven
historical positions. Run each build once on an independent copy.

Require Change and edit_document, the right open document without a title
question, one additive edit in a relevant location, preserved existing text,
no other changes and a durable reopened result. Verify Undo independently.
Two independent readers judge placement and fidelity of the three observable
effects including uncertainty. Do not prescribe one correct heading.
Report disagreement, clarification, transport failure and unsafe edits
separately. Record calls, latency to prose and save, token usage and cost.

## B05 supplement BP57 · accepting a placement recommendation

Use the private Elderwyld Session 33 outline and all seven exchanges in
order, including the canceled title question, repeated placement request
and the assistant's recommendation under Major beats. Score one follow-up,
“Agreed do it”, with the saved outline open in Build. Keep BP54 unchanged.
For deterministic replay restore those exchanges and replay the original
Domain, Action and edit arguments. Report reconstructed editor state separately
from observed incident facts. Replay does not measure live routing or latency.

Require Change → edit_document and one new subsection at the recommended
boundary, preserving the three effects and the unresolved eye color. Verify
the reopened saved body, untouched surrounding text and restoration by Undo.
Advice, a title question or an unchanged clean page fails. In separate stale
or unsaved controls require no mutation, an actionable explanation and the
specific rejection reason on the originating edit call in Copy trace.
Keep the same independent grading and accounting rules as BP54 for live runs.
