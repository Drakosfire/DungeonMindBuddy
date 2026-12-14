# Stafl retrieval continuation fixture

The historical Build conversation used a working draft titled **Stafl's Chronology**. The opening request had no prior dialogue. The continuation had one prior exchange. Pin the editor revision and permitted target separately before executing an ordinary replay.

## Retained editor projection

Both requests offered a contextual paragraph target with a working draft available and no selection or caret. These are the exact heading paths and candidate passages from the retained opening requests. They establish the ambiguity of the opening request. A fresh isolated editor fixture can reproduce this projection without copying unrelated page history.

| Heading path | Candidate passage |
|---|---|
| Start with a spark | A place, a person, a strange rumor. What makes this corner of your world worth exploring? |
| Start with a spark → The place | What do we see, hear, and feel when we arrive? |
| Start with a spark → The people | Who belongs here? What do they want, and who stands in their way? |
| Start with a spark → The unexpected | A secret, a tension, or a choice that could change everything. |

## Opening user request

> This page is going to be a timeline of the player character Stafl, retrieve the first several session and summarize Stafl's impact

Buddy asked which existing paragraph should anchor the timeline and whether to insert before or after it. The retained attempt took 846.4 seconds. It composed the writer request after 825.8 seconds and supplied 101,336 writer input tokens to produce the question.

## Follow-up

The continuation carried the original request and the placement question as part of the structured clarification reply. The recorded answer was:

> Fill the page

The effective user question was:

```text
Continue my original Build request using my answers below.

Original request:
This page is going to be a timeline of the player character Stafl, retrieve the first several session and summarize Stafl's impact

My answers to your clarifying questions:

Question: Where should the Stafl timeline go on this page—which existing paragraph should I use as an anchor, and should I insert it before or after that paragraph?
My answer: Fill the page
```

The retained continuation took 603.1 seconds and proposed a page-body preview of Longmont Sessions 1–5. It did not save or publish. Page-body scope is consistent with the actual follow-up. A test for insertion at a confirmed anchor needs a separately labeled variant with an explicit insertion answer.

## Retained trace measurements

| Turn | Jev attempts | Writer attempts | Recap document reads | Exact section reads | Source searches | Writer request composed | Reply closed |
|---|---:|---:|---:|---:|---:|---:|---:|
| Opening | 11 | 1 | 25 | 26 | 1 | 825.774 s | 846.357 s |
| Follow-up | 8 | 1 | 29 | 16 | 1 | 582.261 s | 603.099 s |

Attempt counts deduplicate provider attempt IDs across lifecycle and usage records.
Read and search counts use the completed `retrieved` trace observation once
per operation. The matching `expanded` records describe the same operations.

## Acceptance

- If the pinned opening editor context requires placement clarification, ask the targeted question with zero new page, Graph, or corpus reads and no page mutation.
- Bind the exact follow-up to the pending timeline request. Preview the page-body draft within the admitted page revision. Retrieve only necessary evidence and reopen delivered citations to exact source spans. Require confirmation before apply.
- Use the insertion variant to prove that the anchor and surrounding page are preserved when insertion is explicitly requested.
- Compare source reads, Jev calls, latency, and citation reopening using retained evidence and isolated qualification. Keep primary data unchanged.

## Provenance

Conversation `acf78db9-4078-42ab-a0c7-002b3e4b024b`, World `elderwyld`. Transcribed the utterances from the retained opening request's `state.user_question`. The hashes identify the exact opening wires and are host-side evidence.

| Attempt | Turn | Prompt reference | SHA-256 |
|---|---|---|---|
| Opening | `12a0aabc-f691-4e3b-b54e-f414ccba80d8` | `ae9e011f-19e1-449e-959a-6e9c0b8d4887` | `042b00b9e8efe4863e71399cfcd45d5a74785c1bc77d189292c972d023cff787` |
| Follow-up | `18e7bacb-4650-4b31-9688-acaa8968a73f` | `9e91942f-87ec-425e-b446-7a4ea8a6325a` | `7acda1863e5447ca8ca54a7f12768ddae022b1ab131bc617caa347ea513b2e12` |

## Isolated replay on shared retrieval

The ordinary Build HTTP fixture verified the recorded opening and follow-up on
the #5101 base, with deterministic Jev and writer transports. It reproduced the
four editor passages on a test page, admitted a short excerpt from the Session 3
recap, and checked two continuations. The opening asked the pinned placement
question with zero new source acquisition. “Fill the page” staged a page-body
proposal. The explicit “Insert after the paragraph in The place.” companion
staged an insertion anchored to that paragraph. Neither changed the saved page.
The continuation acquired native body evidence and the excerpt reached the
proposal writer. This replay covers routing and preview, with a single recap
excerpt in place of the full historical corpus.

On the #5103 base, the same isolated cases reopened the bound recap section
during review and after a confirmed save. Review and preparation left the
committed page unchanged. The fixture applied the prepared change through the
workspace commit owner, verified one new page revision, and repeated
confirmation without a second write. The anchored variant preserved the
surrounding draft. The test drives Build and review over HTTP and substitutes
a test editor for the browser. It uses the existing workspace commit service.
Full-corpus live latency remains open.

## P4c4 published passage replay

The current continuation sends the literal answer and binds it to the saved
question. The historical wrapper above is no longer part of the user turn.
Publish the short recap and the unmodified Longmont Markdown using the
recap admission spans. Use the corpus campaign and session metadata. Require
both placement variants on each corpus to reopen the exact cited text before
and after one save. Disallow full-document reads.

The scripted controller selects by visible subject terms or Event nomination.
The scripted writer can cite only the supplied excerpt containing the phrase.
This tests passage availability and reopening. It does not grade unprompted
model selection or the completeness of a generated timeline.

The terminal read can commit observation and conclusion together. The restart
control explicitly exercises a separate observation commit to verify that the
remaining conclusion reuses the durable evidence without provider calls.

The P4c4 run passed 92 focused checks. The 46 original recaps match the
290,110-byte inventory below. Both variants made one search, two scripted
opening decisions and four continuation decisions. Page replacement read
12 sections and insertion read 11. Both read zero full documents and reopened
passage SHA-256 `c9c4ae737097c1c28ef95954ed8172036123e8ff663c0d6d19cbff7c29e3ff1a`.
Local opening times were 0.757 and 0.764 seconds, respectively. Continuation
to simulated writer took 1.068 and 1.064 seconds. These timings exclude
live model latency.

## Frozen completion comparison

Compared explicit Jev finish with final-batch completion on the `452668a4d2c7`
base. Both arms used the same placement request, whole-page answer, selected
Session 3 text and deterministic provider responses. The explicit finish arm
excluded further offers once the selected passage had opened. Both outbound
writer requests matched byte for byte across arms. The source excerpt and its
SHA-256 matched, independently reopened before and after each arm’s Save.

| Arm | Opening Jev calls | Opening to clarification | Continuation Jev calls | Continuation to writer request |
|---|---:|---:|---:|---:|
| Retained production trace | 11 | 846.357 s | 8 | 582.261 s |
| Local explicit finish | 2 | 1.724 s | 7 | 3.091 s |
| Local final batch | 2 | 1.475 s | 6 | 2.880 s |

The local opening made zero new source reads. Each continuation delivered one
exact recap section to the writer. These are single isolated samples measured
from ordinary HTTP submission to the returned clarification or mock writer
transport entry. The corpus, providers and environment differ from production.
Materialization, validation and storage were not timed separately.

- Opening writer SHA-256 `8af1db4eed23233346f208b88aca519430d88c7da436ffbffd0d8a7a1e081423`
- Continuation writer SHA-256 `79b9ae84e02b2ad47f0bf9552029fcb0ac521bb897dd8ad722e5c59177869123`
- Reopened excerpt SHA-256 `e784ad7fbf0caa2acee46c66b1d15ef9cf6b2cbac297303bba0f576c6cdc701d`

## Original recap corpus replay

On `4d54406d8300`, the ordinary Build replay used 46 unique top-level Longmont
recap Markdown bodies from the tracked tree (18 Campaign 1 and 28 Campaign 2).
Their original bytes total 290,110. The inventory hash is
`178532f1c15ae4d656a33f61ebce20799ebc243324ba10dde0a822b21c5ca444`,
computed over the JSON array of file SHA-256 values in sorted path order.
The fixture excludes normalized and archived versions. Its standard synthetic
sources also remain available. The Session 3 target is the entire original
Campaign 2 recap, with the selected section reopened against its exact source
revision. The citation response matched before and after confirmed Save.

| Ordinary local turn | Jev calls | Source searches | Whole-document reads | Section reads | Elapsed |
|---|---:|---:|---:|---:|---:|
| Opening to returned clarification | 2 | 0 | 0 | 0 | 1.620 s |
| Continuation to writer transport | 6 | 1 | 0 | 1 | 3.826 s |

The source excerpt SHA-256 was
`2869b0d88f1251e5d2e6b06131a117cf98a9628b9148d84d7b6c0520457f2a7e`.
One provider-free run used a disposable App database and the in-memory Core
test repository. Jev offered and selected a fixed known section, and the
writer staged a fixed excerpt-supported preview. It measures host work at
recap corpus scale under deterministic choices. Current production retrieval
quality, service latency, and separate materialization, validation and storage
timings remain unmeasured.

### Local host stages

The same pinned recap corpus and provider-free Stafl replay were run on
`91f1bbfc3c15` with the existing host observer enabled. The opening asked for
placement in 1.649 s. The continuation reached the writer transport in
3.891 s. The ledger recorded the same two and six Jev calls, zero opening
reads, and one continuation search and section read. The cited section
digest again matched before and after Save.

| Host stage | Opening total | Continuation total |
|---|---:|---:|
| Native source materialization | 0 ms | 11.3 ms (2 intervals) |
| Native source append | 0 ms | 454.9 ms (4 intervals) |
| Execution append | 717.2 ms (10 intervals) | 1,252.1 ms (18 intervals) |
| Trace append | 111.7 ms (12 intervals) | 363.3 ms (34 intervals) |

The table covers each full HTTP submission, including work after writer
transport. These are inclusive cumulative intervals. The source append includes
validation, persistence and, where the owner runs it under the lock,
source materialization. The trace has no separate validation or PostgreSQL
span for the pending Build source append, and the measured host intervals
can overlap. The totals should not be added or subtracted to infer exclusive
database time. Local materialization uses the in-memory Core repository.

The existing browser harness supports designated live Build workflows, but
its live Build mode excludes detailed tracing and does not implement
the Stafl clarification sequence. The ordinary non-browser Build sequence
cannot attach the reviewable editor write capability needed for the
placement gate. Current live two-turn latency remains unmeasured.
