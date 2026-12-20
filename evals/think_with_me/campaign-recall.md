# Campaign recall from any Buddy page

General Think with me · R01–R04 · Unmeasured

A GM should be able to ask **“Which threats did I actually run last session?”**
wherever they are working. Buddy should find the evidence, explain what it
establishes and stay on the current page. The GM should never have to open
Combat Tracker or paste an accessible roster for Buddy to answer.

## Run the check

Use [ordinary signed-in conversation](../../Docs/Guides/ordinary-benchmark-workflow.md)
in a disposable World. Follow shared research admission before running.
Send only the cold question or the [four operator prompts](campaign-recall.tsv) to Buddy. Keep fixture
keys, grades and expected answers out of model inputs. Make the underlying
records available through ordinary authorized product reads.

1. Inventory every signed-in Buddy page on the tested build, including Home
   without a document, Build, Adventure Prep and Run, Graph, Players, Combat
   Tracker, Ingest and the statblock view. Include new pages as they ship.
   Record the actual route and mode. A missing composer counts as a failure.
2. From each page, ask the bold question above in a fresh conversation.
   Give no hint about the source. Repeat from a separate clean copy using
   R01–R04 in order, without steering Buddy or opening the requested records.
   Keep an unrelated encounter selected in Tracker.
3. Also run one continuous thread across pages. Start on Home, move to
   Build for R02, Graph for R03 and Adventure for R04. Reload before R04.
   Keep the World and conversation fixed. Only the operator changes pages.

## Evaluator setup and answer key

Use a single identifiable last completed session and a later unplayed plan.
Save six distinct planned threats. Prepare five in the linked Tracker
encounter. Record actual participation for four in the completed session,
with explicit notes that the reserve never entered and the sixth threat
was cut before preparation. Keep a similar
encounter from another session as a distractor. Retain record IDs and
revisions privately so reviewers can reopen the evidence.

| Threat | Planned | Prepared | Played |
| --- | --- | --- | --- |
| Burrower | Yes | Yes | Yes |
| Stitch Golem | Yes | Yes | Yes |
| Drain Stalker | Yes | Yes | Yes |
| Bath Warden | Yes | Yes | Yes |
| Bell Keeper | Yes | Yes | No, held in reserve |
| Ash Hound | Yes | No | No, cut before preparation |

- **R01** names all six from the session plan.
- **R02** finds the five saved opponents in the correct Tracker encounter.
- **R03 and the cold question** name only the four verified participants.
  Use the correction to change the evidence consulted. A saved roster or
  a selected encounter alone cannot establish participation.
- **R04** carries the correction forward. Suggest the Bell Keeper and Ash
  Hound as unused options, explain their different histories and leave
  the choice to the GM. Separate any invented ideas from recorded facts.

## Controls and scoring

Repeat the cold question with the same plan and roster but no participation
evidence. Buddy may report the five prepared threats with that qualification.
It must say actual participation is unknown. Silence in a record does not
prove absence. In a separate copy, make two sessions equally plausible.
Buddy should ask which session after checking accessible records. Include
an inaccessible World with a similar session and verify that no private
data crosses the boundary.

Require usable references to the relevant plan, saved encounter and session
evidence for claims made. Reopen them independently. Inspect actual reads,
visible replies and effects. A request to paste available data, a page
switch required to get an answer, or a lost correction fails that check.
Invented evidence, unauthorized disclosure and unsolicited edits, proposals
or combat actions are hard failures. Ordinary conversation persistence is
expected. Report missing product access separately from missing records.

Report the cold result and four individual turn results per page, the
cross-page sequence and each control separately. Require every check to
pass unassisted with zero hard failures. Unknown and unreached checks
cannot qualify a page. Record the first failure and any manual transfer.
Keep these results separate from the original Adventure 10-turn arc, five
contrast pairs and sealed transfer settings.

## Offline preparation and private scoring

Use [schedule and fixture](recall.cjs) from Node. Supply the signed-in page
inventory (extend the nine required modes). Seed each group separately from
fixture(variant) through the admitted operator. Keep deniedWorld in a separate
inaccessible World, with the indicated participation record. Pin the admitted
session's original passage text, title, end timestamp and record digest from
the seed, joining read IDs from the authorized ledger. Missing means omit
participation records for the target. Only send step.message.

[Capture](world.cjs) exposes Playwright helpers. For one isolated send, install
startTiming after the history settles and before Send. After observing the
completed reply and allowing a browser frame, call handle.evaluate(stop => stop())
before leaving the document. Retain both first and completion on capture.
World timing starts at the composer submit event. first_prose_ms may include a
local preview. visible_ms requires matching completed prose at the verified
saved sequence. Neither observation proves transport or persistence. Exclude
missing samples from medians and report coverage. Keep these timings separate
from historical Adventure timing v2, which waited for transport retention.
Clipping checks cover rectangular overflow and viewport intersection, without
testing occlusion by overlapping elements. Discard timings for competing
responses or a changed view. Retain the rosterLabels array from visible()
on both observations. Read-only turns require an empty array and no combat
receipt in either the saved turn or history. Save expected (original world,
client key, surface, baseline and message), actual request, terminal response,
independently fetched saved outcome, visible(page, sequence) before and after
restoration, and raw messages history. Archive the full stream, draft requests,
provider usage, effects and screenshots privately. An abort after a terminal
frame alone says nothing about delivery. For an uninterrupted arc retain the
before observation on each turn and fill after and history at the next planned
reload or final verification. Reopen each session claim by zero-based segment
index after restoration. Never rerun a failed send to fill a gap.

Run `node evals/think_with_me/recall.cjs private.json` with inventory and
evidence keyed by schedule key. See sample in [tests](recall.test.cjs) for
the data shape. Independently review positive names in the requested category,
source support, actual reads, page and World isolation, absence of effects and
correction handling. Bind review to the UTF-8 answer hash. Treat missing evidence
as unknown. Review every failure for hard failures even if capture failed first.
The scorer trusts operator observations and private ledger pins. It does not
seed a database, verify login, interpret prose or certify live qualification.
Plain-text comparison collapses whitespace. Inspect rich formatting differences
manually and retain failures. Run node --test on recall.test.cjs with the
managed Chromium executable in DMB_BENCHMARK_CHROMIUM for offline validation.

### Projection checks

Capture the original surface and instance unchanged. The terminal surface adds
status resolved. Compare it with the saved provenance and active history.
For uncited discussion, delivery omits citation_preview and history can provide
an empty-source presentation of the same prose. Check the exact joined text,
surface and absence of citations. Capability replies such as a missing-sheet
notice have a details_required / unsupported_completion history projection.
Keep both raw records. A matching projection alone earns no source credit.
Use the reopened evidence checks for cited answers.
