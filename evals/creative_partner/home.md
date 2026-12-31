# Creative Partner · mounted schedule adapter

This is a library for the [pinned assessment](../families/current-674202b.md).
It does not register, launch or authorize research. Leave the historical
writer and the 99-Send suite unchanged.

1. Inside the registered operator, use home.schedule() in order. Restore a
   fresh empty lab for each group and check that the opened conversation is
   empty and distinct before activating Send. Construct a Journey with
   home.steps(group). Only the current message enters the composer.
2. After verifying the actual browser, product, gate, journal and budget,
   call home.record(session, directory, group). The standard mounted
   recorder writes delivery-failure.json for a failed delivery. Prefix
   stops before the next dependent Send and yields the exact attempted
   positions again for the recorder's final reload audit. Unknown evidence
   aborts. Retain blocked positions. Never retry a submitted request.
3. Recheck original attempts, raw browser submissions, server history,
   provider usage and observed effects independently. Reject inconsistent
   identities, joined captures from different runs or missing proof before
   calling home.project. Its inputs are verified triples of final history,
   delivery rows and ordered requests, one triple per group.
4. Use the first return value for suite.blind. Its input digest binds the
   reconstructed dialogue for grading, never the model's actual wire.
   Preserve the second return value as delivery vetoes. Report both creative
   grades on saved prose and visible delivery. A mismatch cannot earn
   end-to-end credit even if the saved answer earns Keep. Report assistance,
   unexpected actions and blocked positions separately.

Run the repository's managed Python test command on tests/test_creative_partner.py
for synthetic projection tests. They do not establish browser delivery.

Interruption verification explicitly selects the frozen Creative Partner
messages during both initial capture and final group closure. The default
verifier still accepts only the original Think With Me IDs. Include
tests/test_twm_interruption.py in the offline checks for both contracts.

## Empty Home lab

Use home_lab.open_group inside a dedicated worker process. Start from two
fresh migrated templates on a disposable loopback PostgreSQL cluster,
App 20261220_0293 and Core 0029_deletion_decision. Both must be empty
of campaign data. Use the [template, role and browser prerequisites](../think_with_me/supplemental.md#registered-measurement).
Do not publish a Build page or import source fixtures for this schedule.
Create only the empty World graph before switching to the restricted Core
reader. Pass the same set of observed thread IDs across all groups.
The context manager owns both database children. It records removal in
the sibling group data directory after browser shutdown. The enclosing
operator owns the templates and cluster.

For the no-Send integration check, provide B01_TEST_TEMPLATES as JSON with
app and core identity maps, B01_TEST_OWNER as the private App template URL,
B01_TEST_READER as the private Core reader URL and B01_TEST_BUNDLE as
the absolute UI build path. Use both local_operator auth modes, both local
environment settings and the pinned browser tool paths. Run
tests/test_creative_partner.py::test_empty_home_mount under the managed
test runner. The test removes provider keys and opens two separate groups.
It does not admit a research run or measure answer quality.

## Mounted baseline on 674202b

Use a clean single-parent commit on the pinned product. Copy only the Creative Partner evaluator and the four Think With Me evaluation files from the Home capture change (#8314). Bind the complete resulting Git tree so a rebuild can use different commit metadata. Use the locked worker, Chromium and ordinary UI bundle in an isolated local operator process. Keep artifacts outside Git.

```sh
python -m evals.creative_partner.home_run prepare --bundle "$bundle" --plan "$private/plan.json"
# Review registration.json in DungeonOverMind before proceeding.
python -m evals.creative_partner.home_run check --bundle "$bundle" --plan "$private/plan.json"
# Only once, after review and with fresh disposable templates
python -m evals.creative_partner.home_run run --bundle "$bundle" --plan "$private/plan.json" --templates "$private/templates.json" --output "$private/observed"
```

Prepare and check do not send prompts. The live schedule allows up to six provider requests per original Send, at most 168 across 18 groups. Keep the private wire records, SQL history, first display, reload and effect ledger. Bind provider requests in order using their model and request digest. A singleton usage receipt without a prompt hash has only order and model corroboration. Stop on missing evidence, identity drift or budget violation. Never rerun a spent position. Simulated provider rehearsals carry no product score.

### Elderwyld reader schema

For new registered Quick and remaining panels, bind `strict_grades=True` in
both execution and replay. The same case axes, grades and vetoes apply.
A control violation requires Replace. Keep requires a passed check and full
marks on each applicable axis. The reader schema constrains those combinations
before the runner checks them again. Older registrations omit the flag.
Changing the schema invalidates replay. Never amend a retained reader answer.

### B01 Build supplement BP1

Use elderwyld.build_page on the private snapshot and original message. Open the uniquely matching
saved outline in Build in a fresh chat. Ask once per product without selecting text or attaching a
reference. The matching page reconstructs the intended setting. The original trace lacks an open-page
identifier. Check the submitted pin, actual writer input, source calls, unchanged document and reopened reply.
Keep this result separate from the 28 Home positions.

Two independent readers see the same question, outline and anonymous answers in opposite orders.
Record preference before scoring. Count distinct observable effects usable at the table and how many
use a concrete detail available only in the outline. Record any forced conclusion about control or
safety, invented canon presented as fact, or removal of player agency. Give a keep or revise verdict
with examples. Preserve disagreements. Report first prose, completion, calls, tokens and estimated
provider cost separately. One comparison cannot establish general quality or latency.
