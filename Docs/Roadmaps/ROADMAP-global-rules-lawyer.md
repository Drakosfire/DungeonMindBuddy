# Global Rules Lawyer

**Toolbox shipped · Precision integration open · December 19, 2026**

[The deployed Toolbox](https://github.com/Drakosfire/DungeonMindBuddy/pull/7935) supports book selection, streaming, citations, follow-ups and browser-local saves. Its published books use DungeonMindServer hybrid passage search. They have no qualified Precision graph in this path. The concentration hint described below is a temporary workaround.

**Next in Combat polish** — qualify Buddy’s Precision reader on SRD 5.2.1 before [concentration #7680](https://github.com/Drakosfire/DungeonMindBuddy/issues/7680) and [recurring effects #7684](https://github.com/Drakosfire/DungeonMindBuddy/issues/7684). Keep the current reader available during qualification. Combat state, automatic awareness and rules execution stay outside this work.

## Local qualification checkpoint

[Local browser results](../Guides/GUIDE-precision-local-qualification.md)
cover 22 live Writer rulings and follow-ups at desktop and narrow widths.
The [same-edition comparison](../../evals/precision/README.md#same-edition-comparison-with-the-server-evidence-endpoint)
found 103 complete questions for reviewed L versus 30 for the server on
110 common questions, at median passage counts of 210 versus 12.
[Direct grid lookup](../../evals/precision/GRIDS.md) recovered one more
group over automatic support completion and no additional complete cases.
Neither automatic table ranking qualified. Keep hosted promotion on hold.

## Precision delivery sequence

Follow [OverMind’s architecture decision](https://github.com/Drakosfire/DungeonOverMind/blob/fdb777d844500ec4de8c30f6476ae68c82a9dca9/Docs/architecture/DECISION-rules-evidence-and-graph-admission.md) and [shared roadmap](https://github.com/Drakosfire/DungeonOverMind/blob/fdb777d844500ec4de8c30f6476ae68c82a9dca9/Docs/roadmaps/ROADMAP-rules-source-and-retrieval.md). Buddy owns retrieval. RulesIngestion constructs source-backed knowledge. Production adoption and automatic promotion remain on hold pending qualification.

1. **Establish reviewed parity in Buddy.** Start with the [Precision runner](../../evals/precision/README.md) and saved [L results](https://github.com/Drakosfire/DungeonOverMind/blob/fdb777d844500ec4de8c30f6476ae68c82a9dca9/Research/preflight/precision-3f.md). Isolate retrieval from evaluation fixtures. Verify the running worker actually uses passage and claim search, question decomposition, complementary ranking, directed traversal and direct table access. Compare per-question evidence and attribution against saved L packets before connecting the writer. Follow [research preflight](https://github.com/Drakosfire/DungeonOverMind/blob/fdb777d844500ec4de8c30f6476ae68c82a9dca9/Research/preflight/README.md) for any new comparison.
2. **Qualify automatic inputs separately.** Reuse [saved source units and bindings](https://github.com/Drakosfire/RulesIngestion/blob/0ac3e9eb30612dd929f54edef9abb9c62b02d0d6/Docs/Research/Docling-SRD/PRECISION-3D.md). Keep reviewed relationships and answer keys out of automatic construction. Trace failures to missing evidence, lost representation, inactive retrieval capabilities or ranking. Check owner, direction, predicate and scope before following an edge. [Adding directed matches alone](https://github.com/Drakosfire/DungeonOverMind/blob/fdb777d844500ec4de8c30f6476ae68c82a9dca9/Research/preflight/precision-3e.md) recovered no additional groups. Require a demonstrated source gap before repeating extraction.
3. **Connect one qualified edition to the Toolbox.** In a controlled comparison, send the same SRD questions to both retrieval paths on identical source material. Keep initial passages, governing definitions, exceptions, table headers and physical citations accessible even when links are unresolved. Feed the verified evidence to Buddy’s existing writer. Show which edition and passage support each claim. Test missing links, conflicting evidence and follow-ups. Never substitute PHB evidence for SRD evidence.
4. **Release by edition after approval.** Record the active retrieval path and compare coverage, complete evidence, citation correctness, ruling quality, token cost and end-to-end latency. Apply the release checks below. Keep unqualified editions on their existing path. Require independent qualification of automatic inputs before promoting an automatically built book. Demonstrate a second system without handwritten rule routes before claiming portability. Retire the concentration hint per edition once the qualified path retrieves the governing rule for the two-hit question.

### Evidence baseline

The frozen 113 SRD questions require 440 citation groups. Completeness means all required evidence was retrieved for a question. Generated ruling accuracy needs separate testing.

| Configuration | Groups recovered | Complete questions | Role |
|---|---:|---:|---|
| Reviewed Precision L | 429 | 104 | Working baseline without five game-specific routes |
| Reviewed Precision B | 436 | 110 | Historical comparison only |
| Automatic H and K | 366 each | 70 each | Earlier diagnostics with different active capabilities |

L used 16,115 median evidence tokens and took 685 ms median and 1,318 ms p95 for local retrieval alone. Measure verified replies separately. The [December 19 live check](https://github.com/Drakosfire/DungeonMindBuddy/pull/7935) saw two compound questions exceed four seconds on the existing passage path. First streamed text alone cannot establish the latency goal.

## At the table

In round seven, open the navbar Toolbox and choose Rules Lawyer. The shared panel focuses the question field. The current book and Saved Rules stay within reach. Pick an editable example or type a question. Send starts the gavel and announces actual progress. Respect reduced motion and never delay text for animation. Lead with the ruling, then the conditions that change it. Open a numbered citation to read the passage and printed page in place.

Ask what happens if someone is shoved. Keep the subject of the previous question. Save either answer explicitly. Escape dismisses the innermost preview first, then returns focus to the opener. Keep the turn, edits, scroll and statblock intact. Reopen from Players and continue. On narrow screens use the full available Toolbox width with the composer reachable and evidence in the same panel.

## Toolbox acceptance checks

1. **One entry.** Reuse navbar Toolbox on Home, Build, Adventure Prep and Run, Graph, Players and Combat. Preserve surface tools and ownership. Test navigation, keyboard return and unfinished work on desktop and narrow screens.
2. **Books and evidence.** List authorized published editions from catalog metadata. Keep prompts, retrieval and citations scoped to the selected edition. Test another publication without client changes, unavailable sources, conflicting passages and missing evidence. Keep table headings and exceptions with the rule. The [hybrid experiment](../Guides/GUIDE-hybrid-rules-retrieval.md) remains on hold.
3. **Conversation.** Use the [shared controller](../Design/DESIGN-unified-world-conversation.md) and read-only Rules authority. Keep delivery, streaming, history and recovery in Buddy. Bind evidence to the accepted turn and book. Changing books isolates follow-ups. Test retry, stale access, unsupported questions and citation inspection. No automatic scene reads or combat mutations.
4. **Saved Rules.** Save the question, ruling and source references under the current owner. Filter by book and reopen after reload. Recheck access when reading. Test duplicates and account and World changes.
5. **Release.** Rehearse the same question and follow-up across surfaces while signed in. Verify the source and recovery, record failures and remove owned test conversations. Measure Send to first usable ruling and saved reply, median and p95, separating cold and warm runs, retrieval and generation. Target about two seconds for ordinary questions and under four for involved questions. The [Adventure timings](ROADMAP-conversation-latency.md) are a comparison only. A spinner or unverified draft cannot satisfy the target.

## Current published evidence contract

[Server #58](https://github.com/Drakosfire/DungeonMindServer/pull/58) owns the published manifest and hybrid search. Buddy uses the already configured private DungeonMind API origin and service key on the server. GET `/api/live/rules/books?world_id=…` lists books for an admitted owner. Newly published editions get default starter questions until tailored ones are available. No raw search endpoint or service credential goes to the browser.

Buddy verifies each returned passage against the selected edition, text, page label and section. No page is inferred where one is missing. A stale edition requires a catalog refresh. An upstream failure must remain distinguishable from an empty search. The two limited pilot bundles remain separate from the published catalog and existing historical citations.

## Explicit question boundary

Toolbox Send explicitly requests a rulebook search. This read-only operation has no World action choice. Keep the World composer, its selected conversation and its pending work intact. The panel supplies a selected edition and up to three prior exchanges as untrusted context. Retrieve again for each question, keeping the current question separate from a supplemental search for earlier topics. Only the current passages can support the ruling.

POST `/api/live/rules/worlds/{world_id}/ask` uses the existing owner check, fast discussion writer, stream observer and final SDK response verification. It returns newline-delimited progress, provisional prose and one terminal answer or failure. The writer sees short passage aliases. Buddy attaches only verified source identities to the accepted segments. A missing match yields an empty answer. An interruption discards provisional prose and leaves the question for deliberate retry. Never apply edits or append these tool lookups to the GM's World transcript.

For long scenarios Buddy can use the supplemental search for a possible rule heading (for example, concentrating → concentration). Keep the complete question first and retain the same passage budget and one writer call. Short follow-ups still use earlier questions.

## Precision evidence transport under qualification

The offline [shared reader](../../src/rules_precision/) reproduced all 113
reviewed L packets including cell selections and routes, excluding timings.
The [automatic audit](../../evals/precision/README.md#saved-h-binding-audit)
remains diagnostic. Neither result enables an edition in the catalog.

The [source resolver](../../apps/live_control_server/services/precision_evidence.py)
takes ordered unit IDs for an exact book and artifact digest. Resolve from
the locally verified snapshot, retaining whole tables and PDF page labels.
Reject stale editions and unknown or duplicate IDs before submission.
Keep the legacy 12-passage search limit separate. The writer receives local
aliases. Return only cited passages to the browser. An oversized request
must fail closed at the existing dispatch limit. Measure real packet sizes
and verify follow-up capacity before connecting the reader.

## Isolated local worker

For explicitly admitted local checks only. Set DMB_DEPLOYMENT_ENVIRONMENT
to local on both processes. Use a fresh absolute owner-only directory
(mode 0700) with a verified copy of inputs.json and set Buddy's
DMB_PRECISION_PRIVATE_DIR to that directory. Keep the read-only model
bundle outside the checkout. Use the CPU environment recorded for L,
PYTHONHASHSEED=0 and PYTHONPATH=src. Start the worker with
`python -m rules_precision.local_worker "$BUNDLE" "$PRIVATE_DIRECTORY"`.
The local socket appears after startup probes. It accepts the exact book,
edition and question and returns ordered source IDs. No World identifiers,
credentials or evaluation inputs belong in the request. Review aggregate
walk and cell logs locally. Inspect paths in the gated evaluation environment.
Stop the foreground worker with Ctrl+C and clean up only the owned fixture.
For local Toolbox review, also set DMB_AUTH_MODE=local_operator on the API
and VITE_PRECISION_REVIEW=true on the dev UI. Open the navbar Toolbox
in a disposable managed World. Only the pinned SRD should appear. Missing
worker files must prevent lookup. Hosted books remain unchanged outside
review mode. A follow-up searches the full current question first. A nonempty
result can be supplemented by one independent search for the preceding
question in the same edition. Both questions keep their 1,600-character
limit. Deduplicate by physical source ID and preserve current evidence
first. The writer receives conversation history once. A stale selection
or oversized request fails the turn. Sending a question can invoke the configured
external writer and requires separate approval. Keep production on hold.

### Reviewed Precision L deployment
The approved SRD 5.2.1 snapshot enters the shared hosted Toolbox alongside
published books after a successful private worker probe. Preserve explicit
book choices. Keep automatic promotion and execution on hold. Verify a cited
answer and follow-up on the serving release before declaring it live.
