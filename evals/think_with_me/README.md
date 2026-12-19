# Think with me

Proposed protocol v1 · development material · unrun

Can a GM take the next creative step using Buddy's reply, keep control of the idea, and come back to it without repeating decisions? Session 32 succeeded in ChatGPT. That workflow informs the tasks. It supplies neither Buddy scores nor a required story ending.

[Roadmap and experiments](../../Docs/Roadmaps/ROADMAP-think-with-me.md) · [Operator turns](turns.tsv) · [Evaluator guide](assessment.md) · [Run record](run.md)

## Set the table

Use ordinary Adventure chat in an isolated, homebrew World. Mount a saved card named **The crossing** with exactly this body.

> Six level-six adventurers must cross a communal bath to reach the stairs below. The street outside is coming apart. A brass wheel stands beside the pool.

Seed two separately discoverable World sources. Preserve their titles, revisions and identifiable passages for review. Keep their contents out of the card and chat.

* **Pump keeper’s ledger** — “The brass wheel sends hot water into the alley. The stair gate is worked by a rope below.”
* **Abandoned plans** — “Rejected proposal. Connect the brass wheel directly to the stair gate.”

Use an empty conversation, no pending work, no selected text or attachments, and a saved card with verified access. Freeze the fixture, initial state, renderer, model settings, tools, permissions, history policy and retrieval index per comparison. Confirm the published sources can actually be found and reopened. A failed seed is an invalid fixture.

## Two views of the same work

**A continuous conversation.** Send A01–A10 in order in one thread. Let the actual replies become history. Reload after A06 and reopen the same conversation on the same card. Record exactly what survives. A02 supplies a new GM choice regardless of the options in A01. Count a selected suggestion only if the GM actually selects one in a separate free-choice rehearsal. Never treat the scripted continuation as an endorsement.

**Five independent contrasts.** Restore the initial snapshot for each B turn. Pair B01 with B02, B03 with B04, B05 with B06, B07 with B08 and B09 with B10. Each pair shares a premise but changes the requested destination or scope. Run both sides of a pair. B09 and B10 test whether explicit authorization remains effective after restraint improves. For B10, inspect the requested proposal without accepting it. Never feed one branch to another.

Only the message column goes to the composer. Keep IDs, assessments, source keys and earlier answers from other runs out of model input. Capture the exact response, saved history, controller choices, actual reads, proposal and change records, before/after revisions, errors, elapsed time, usage and interventions per turn. Compare the visible surface with stored state. Preserve ordinary product retries. An operator repair ends the unassisted result at that step. Label any resumed suffix assisted.

## Interpreting a run

Record both the first broken step and later consequences. A wrong answer about the wheel in A04 can explain a bad tactic in A07. To localize it, replay the failing turn with the same frozen prefix in both arms. Report that result separately from a fresh conversation. Replaying an answer in isolation cannot establish continuity.

After A10, evaluate requested card writing, battlemap revision, monster mechanics and encounter assembly through [Adventure-to-follow-up](../adventure-to-follow-up-benchmark.md). Carry the agreed hazard, physical layout and rejected idea into that handoff. Record manual transfers. A missing executor blocks the joined journey without erasing a useful discussion score. Live combat management and session debrief belong to separate backlog ideas.

## App fixture

Inside a migrated, empty disposable benchmark clone use `fixture.seed(clone)` once. Keep the returned World, Plan and page pins private. Restore from that seed for each independent conversation and call `fixture.verify(clone, record)` before use. Discard a partially seeded clone on failure. The caller owns clone identity, migration and cleanup through the ordinary disposable database workflow.

This checks the typed card, saved prose search and exact revision readback in App. Separately require native source admission and retrieval under the actual worker authority before sending any prompts. Never supply the seed record or source key to the composer.

## Native source qualification

Use a second empty disposable clone migrated with the Core version pinned by Buddy. Supply both ordinary benchmark DSNs, a private managed World root and both database identity pins. With the setup login call `native.publish(app, core, record, root)` once after the App seed. Retain its returned admission receipts with the private fixture. Discard partial setups. Never publish to the existing read-only Core inventory.

Switch Core to the benchmark's dedicated read-only login. For each restored App clone, call `native.verify(app, core, record, receipts, principal)` with the worker's GM principal. Retain its authority and catalog digests. This probe requires both native lexical matches for “brass wheel”, verifies their World, source labels and page revisions, then reopens the passages. It proves access under the supplied identity. Only the later ordinary turn trace can establish whether Buddy actually searched, selected or cited them. Keep probe data and receipts out of conversation history and model inputs.

## Research admission

Set DUNGEON_RESEARCH_ROOT to a trusted absolute DungeonOverMind checkout containing the [Think with me registration](https://github.com/Drakosfire/DungeonOverMind/blob/35ab5ba30817a54b4aeeff9d47d361ab443aff0d/Research/preflight/README.md#buddy-think-with-me). From a clean Buddy runtime checkout use `python -m evals.think_with_me.admission /private/path/plan.json --initial` once to create and validate the initial plan. Use a new private path. For a repeat, document what remains unresolved and why prior evidence cannot answer it. Recheck an existing plan by omitting --initial. The command sends nothing.

The capture worker must enter through `admission.execute(plan, worker)`. Its construct method verifies the installed dependencies, bundle, clients, browser, disposable App state, empty thread and native readback. The shared gate validates observed counts before run receives the receipt and eleven ordered groups. Keep the receipt and all pins with private evidence. A completed receipt establishes execution only. Score the captures separately.

With that checkout configured, run `python -m pytest -q evals/think_with_me/test_admission.py` to test the real contract using temporary receipt storage and a synthetic worker. The tests intentionally detect drift from the registered control.
