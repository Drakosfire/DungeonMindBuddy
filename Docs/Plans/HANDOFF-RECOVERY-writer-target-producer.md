# Recovery: semantic writer targets

**ACTIVE: alternate live-based release; earlier release holds below are historical.**
The user authorized the recovery objective through production and prioritized the
Stafl blank-page workflow. #5247 is live at `5a5ff8f95ee195444f51fca7e959da481a193c4f`
([deployment run 144](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46550942590)).
The configured retrieval serving branch has since advanced with unrelated work.
The operator runbook supports a configured serving branch; use the dedicated
`codex/recovery-live-release`, created at that live revision, as #5253's base.
No retrieval source or branch is reset. Merge and release #5253 first, rebase
and requalify #5249 against the resulting live release, then #5261 in the same
way. These are serial releases, not a claim that any slice alone fixes Stafl.
Before each merge or publication, recheck the actual live image, exact PR head,
independent review, required checks, rollback, source parent and concurrent
publisher; verify the alternate branch tip and its first-parent relationship.
Select the alternate branch in the existing protected publisher configuration
only for a coordinated publication and restore the previous value afterward;
never interfere with another in-progress publisher. Test the signed-in Stafl
workflow after all slices are live. The broader recovery goal remains open.

**Earlier integration state (superseded by the alternate release above).** The user authorized
the broader recovery and production delivery. The page-offer reader
[#5254](https://github.com/Drakosfire/DungeonMindBuddy/pull/5254) merged as
`c3fdd10cd663c8807c8a3c5ea2cb378d554e8f5e` and is live via
[run 143](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46520424616).
Its healthy serving image is `sha256:124b941deed48f3a22d3c703fd4fdd3b341fd1f30b460de2b95b52fbe6452155`;
its registry digest is `sha256:3497f6bff7b7c5aefcfcc84dea4887ffb21501106e2cb1cecf52f21c39f3b967`.
Use this serving reader as the rollback for this candidate.

Branch `codex/recovery-writer-target-producer`, checkout
`/home/drakosfire/Projects/.codex/70b8/DungeonMindBuddy`. The integration
parent is current serving branch `5a5ff8f95ee195444f51fca7e959da481a193c4f`,
which contains the independently reviewed #5247 but is not the live revision.
The existing PR head `1932538e1834d479b63bc7e043063d3646fd682a` was merged
with that exact parent without a conflict. This step owns only this handoff;
all runtime and test paths are read-only for integration and verification.
The former exclusive implementation write set remains released:
`native_build_work_view.py`,
`apps/live_control_server/services/build_document_proposal.py`, and focused
tests in `tests/test_native_build_work_view.py` and existing document, image,
discussion and citation writer test owners, plus the affected action and
benchmark entry in `evals/plan-authoring-benchmark.md`, excluding paths leased by #5250.
No schema or database change. No live provider or database is used as a fixture.

Integration evidence: the intervening #5247 changes source-navigation offer
filtering and its focused tests, plus its handoff and benchmark note. It does
not change this PR's six candidate paths. The conflict-free tree is not itself
proof of behavioral compatibility: review the exact cumulative serving-base
diff, compare the navigation and writer assumptions, and repeat focused checks
at the integrated head. Existing synthetic App and reader evidence may be
reused only where the relevant source, configuration and runtime assumptions
match. The predecessor's unpublished serving revision is still an activation
gate. Do not advance the serving branch or deploy #5247 merely to clear it.
The #5249 child remains pinned to the original parent until deliberately
integrated and independently requalified after this candidate settles.

The ordinary Build writer should receive the kind of captured insertion or
the author's selected text without host-owned numeric offsets. Design:
default the work-view producer to semantic targets for captured editors without
boundary editor, including exact offered page-body/end choices. For native
proposal packets replace top-level numeric offers with availability booleans
matching the deployed reader's closed shape. Preserve the contextual path and
historical/non-native packet contracts. Reconstructors must explicitly retain
the form of the recorded request. Verify all callers,
full serialized authoring, discussion and image requests, completed and
persisted interrupted proof readback, historical bytes, selection, tampering,
and the reader rollback floor. Check historical and future related-page and
recap citation readback and interrupted or unknown-outcome retry. For image
requests, prove the task and host authorization remain image-direction only,
with no insertion, save or generation, and run focused paired model probes
for direction quality. The semantic `replace_selection` label is action-bearing
in an image request; these probes bound evidence, not all model behavior.
The page-wide and offer-free native producer parts are kept together because
they implement the same native writer projection and must agree with its
top-level packet. Review that projection, packet and proof/host checks as one
map; retain the reviewed reader-first order. Independent scope critique also
found a reachable non-native proposal route and a non-native image writer that
still serialize editor metadata. They are distinct legacy owners outside this
slice; retain them as required successors and do not claim general prompt
boundary compliance until their reachability and safe behavior are resolved.

Independent pre-implementation critique conditionally approved this bounded
design: the stored-proof readers select the form from the recorded frame, and
the related-page citation projection consumes only related-page data. Both
claims require the boundary tests above. Exact-head independent review and all
release gates remain required. Discussion without captured editor must preserve
its existing bytes. Captured image and discussion paths are coupled to the same
work-view default; they must be qualified rather than silently left on a newly
reachable offset-bearing path.

The previous blanket activation hold for inherited legacy exposures is withdrawn.
Current policy does not make an inherited issue a delivery blocker unless it
affects this candidate or an applicable gate explicitly requires it. The native
diff changes the captured-editor projection and native proposal packet; source
review found no newly routed legacy proposal or image traffic. Verify that
conclusion against the actual serving candidate and configuration, including
all newly reachable serialized requests. Legacy exposure remains a required
successor and is not claimed fixed.

The last successful deployment is `c3fdd10cd663c8807c8a3c5ea2cb378d554e8f5e`,
while the configured serving branch has advanced to `5a5ff8f95ee1`. Before
merging, reconcile the actual live parent, pending serving work and publisher's
parent rule so this slice does not strand an earlier candidate. Do not deploy
unrelated changes merely to bypass that gate. #5249 is a held-release stacked
implementation dependent on this PR; rebase and independently requalify both
after the relevant predecessors land. Automatic placement, the legacy paths,
remaining recovery work and signed-in acceptance are still required. #5250
owns `native_writer.py`; no new lane may edit it without a lease transfer.

The previous hold for the page-offer reader is resolved. Independent critique
conditionally approved the expanded native scope, with non-native proposal and
image exposure retained as separate successors. Derive boolean offers from the
host-bound capability, preserve contextual and image-direction behavior, and
verify full packets, tampering, exact proof, historical and interrupted replay,
selection and page-body/end outputs, reference preservation, stale/foreign and
read-only cases, unknown outcomes, citation readback, and compatible rollback.
Use focused model cases to assess choice of insertion versus page body or end.
Prior tests and review are prior-head evidence. Unknown-outcome duplicate HTTP
POST safety remains unverified; store and writer-dispatch controls passed.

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

On the expanded uncommitted native producer after `ef0b4a6eec7c`, 15 focused
projection/HTTP cases passed with seven existing serializer warnings, including
native offer packets and image directions with and without selection. Seven
existing proposal receiver controls and two contextual placement cases passed;
an image-grounded revision control passed. Two native page-wide output cases
passed after the first attempt failed because the synthetic fixture did not
declare its new test-only target override. These checks used one disposable App
clone and scripted providers; the clone remains owned until final verification.

Synthetic `gpt-6-luna` target-choice probes used packets from the test route,
with no user content or host identifiers. In the first four calls, captured
insertion, page-body and page-end targets matched; selected-passage revision
returned unavailable. A fifth call reproduced that result and explained that
the model interpreted the page-wide offers as the complete target list. The
producer now explains that the nested captured target remains available and
the offer list is additional. Four further calls then chose all four intended
targets. Nine calls used 20,438 input and 2,123 output tokens; cost unavailable.
These are small, non-blind diagnostic samples, not general quality evidence or
an ordinary live workflow. Exact-head tests and independent review remain open.

At `36f0badfcb4c4883c0b20a0c51b507d0cf4d6464`, independent cumulative review
passed; 31 focused native projection and authenticated HTTP cases and 10
receiver, contextual and image controls passed on the isolated App clone,
with 19 and 3 existing fixture serializer warnings respectively. These qualify
the bounded native implementation but do not establish global prompt-boundary
compliance. The former blanket legacy activation hold was an overbroad reading
of the inherited-failure rule and is superseded by the candidate-specific gates
above. Unknown-outcome retry refusal and writer dispatch have focused
controls, but duplicate HTTP POST safety remains open for the broader recovery
objective. These tests do not qualify blank-page placement or signed-in production
acceptance. The serving branch advanced to `5a5ff8f95ee1` after the recorded base;
the actual live parent and safe release topology must be re-established.
