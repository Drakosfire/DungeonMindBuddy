# Recovery: semantic writer targets

**HOLD; all write leases released. Do not merge or deploy.** The user authorized the broader
recovery and production delivery. This proposed serial slice follows reader
[#5251](https://github.com/Drakosfire/DungeonMindBuddy/pull/5251), merged as
`80030f3bb454f2918af2f6ff9ee74cbd5469b264` and deployed by
[run 142](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46509140899).
The serving image is `sha256:44f3402fd1f0fab39c44615760ad167e7a91396d6705b1b244846a7c11e0f519`;
the registry digest is `sha256:2fb5271a21c2c8bc89e3268401534a921ab28c41c89666736ae718055240ca27`.
This reader is the minimum rollback after new-format records are emitted.

Branch `codex/recovery-writer-target-producer`, base the deployed
revision above, checkout `/home/drakosfire/Projects/.codex/70b8/DungeonMindBuddy`.
Former exclusive write set, now released: this handoff, `native_build_work_view.py`, and focused
tests in `tests/test_native_build_work_view.py` and existing document, image,
discussion and citation writer test owners, excluding paths leased by #5250. No schema or
database change. No live provider or database is used as a fixture.

The ordinary Build writer should receive the kind of captured insertion or
the author's selected text without host-owned numeric offsets. Design:
default the work-view producer to semantic targets only when the captured
editor has no competing page-wide offer or boundary editor; reconstructors
must explicitly retain the form of the recorded request. Verify all callers,
full serialized authoring, discussion and image requests, completed and
persisted interrupted proof readback, historical bytes, selection, tampering,
and the reader rollback floor. Check historical and future related-page and
recap citation readback and interrupted or unknown-outcome retry. For image
requests, prove the task and host authorization remain image-direction only,
with no insertion, save or generation, and run focused paired model probes
for direction quality. The semantic `replace_selection` label is action-bearing
in an image request; these probes bound evidence, not all model behavior.
Page-wide offers and their existing offset exposure are outside this slice.

Independent pre-implementation critique conditionally approved this bounded
design: the stored-proof readers select the form from the recorded frame, and
the related-page citation projection consumes only related-page data. Both
claims require the boundary tests above. Exact-head independent review and all
release gates remain required. Discussion without captured editor must preserve
its existing bytes. Captured image and discussion paths are coupled to the same
work-view default; they must be qualified rather than silently left on a newly
reachable offset-bearing path.

Serial delivery: review and release this independently useful producer, then
rebase and qualify blank-page capture #5249, followed by automatic placement
and other recovery work. The user-visible blank-page workflow and broader goal
remain incomplete until signed-in production acceptance. Concurrent #5250
owns `native_writer.py`; this proposed slice does not edit that file. Re-anchor
and reconcile serving revisions before release.

The serial plan is revised: first qualify and deploy a separate reader for
semantic page-body and page-end offers from the current live reader revision.
Then re-anchor and requalify this offer-free producer, followed by a separate
offer producer, blank-page capture, and automatic placement. The current
producer has passed focused checks, but its unknown-outcome duplicate-dispatch
boundary remains unverified. The held branch and PR are evidence, not an
active write lease.

The user's one-shot question about whether the original Stafl request is
resolved was answered: it is not yet reliable. Do not repeat that answer on
continuation without new evidence or another request.

## Development evidence and limits

On the uncommitted producer after `e64bed9cae3c`, six focused projection
controls passed with locked Core `85d8835`, WorldKeeper `1eeb283`, and
GenerationEngine `bd4abcd`. The first collection attempt used the shared
environment's wrong Core and failed importing `AssertionV2`; the pinned source
export fixed it. The authenticated HTTP owner then passed four cases for
historical, insertion, selection and a persisted interruption; the simulated
old verifier rejected new records. Two image-direction cases passed with and
without selection, including image-only operation and no document proposal.
Two related-page cited proposals passed with historical and new packets, and
one discussion case preserved its existing work projection. Tests used one
disposable App clone, synthetic scripted providers and fixture data; each HTTP
case emitted one pre-existing Pydantic serializer warning. A first HTTP setup
failed because `pg_dump` was absent. Container client wrappers corrected it on
the same clone. The first citation attempt failed because its fixture assumed
one source alias; selecting the related page's actual alias fixed both cases.
No exact-head or production writer qualification is claimed.

Four synthetic `gpt-6-luna` image-direction calls compared the exact new
packets, with and without selection, to controls with the edit target omitted.
All produced illustration prompts and alt text without asking to edit the
page. Total usage: 4,264 input and 906 output tokens; price unavailable. One
sample per arm is not general model-quality evidence, and the control is not
the old offset-bearing packet. No host identifiers, editor offsets, actual
user data, image generation, save or insertion were used.

Independent critique identified the still-reachable numeric offsets on
page-wide offers as a mandatory prompt-boundary concern. This slice must not
claim general compliance; resolve the applicable release gate and reader-first
successor before exposing any newly reachable unsafe packet. Exact-head
independent review and release qualification remain open. Subsequent
focused checks passed two synthetic cited-recap proposal cases (historical and
new target) and one unknown-writer-outcome case that refuses retry input,
each with one serializer warning. Independent review found this does not prove
duplicate POST safety. A synthetic replay was refused due to an unverifiable
fixture Graph binding and a retry was refused as a discussion, so neither
establishes the desired boundary; duplicate dispatch remains unverified.
Earlier recap attempts reached only source
metadata and failed their citation assertions; selecting the fixture's admitted
source section corrected the test. Checks initially reused one clone; an
interrupted exact-head run inadvertently stopped its runner and abandoned that
clone. Its exact teardown was verified before a replacement was allocated.
