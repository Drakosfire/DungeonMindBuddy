# Global Rules Lawyer

**Active · Combat surface polish · December 19, 2026**

[Session 32 access #7687](https://github.com/Drakosfire/DungeonMindBuddy/issues/7687) shipped a reference reader with two excerpts. The GM still needs to ask an ordinary question and get a sourced ruling. Finish this after section navigation and defeated actors, before [concentration #7680](https://github.com/Drakosfire/DungeonMindBuddy/issues/7680) and [recurring effects #7684](https://github.com/Drakosfire/DungeonMindBuddy/issues/7684). Those features keep independent state and delivery.

## At the table

In round seven, open the navbar Toolbox and choose Rules Lawyer. The shared panel focuses the question field. The current book and Saved Rules stay within reach. Pick an editable example or type a question. Send starts the gavel and announces actual progress. Respect reduced motion and never delay text for animation. Lead with the ruling, then the conditions that change it. Open a numbered citation to read the passage and printed page in place.

Ask what happens if someone is shoved. Keep the subject of the previous question. Save either answer explicitly. Escape dismisses the innermost preview first, then returns focus to the opener. Keep the turn, edits, scroll and statblock intact. Reopen from Players and continue. On narrow screens use the full available Toolbox width with the composer reachable and evidence in the same panel.

## Delivery and proof

1. **One entry.** Reuse navbar Toolbox on Home, Build, Adventure Prep and Run, Graph, Players and Combat. Preserve surface tools and ownership. Test navigation, keyboard return and unfinished work on desktop and narrow screens.
2. **Books and evidence.** List authorized published editions from catalog metadata. Keep prompts, retrieval and citations scoped to the selected edition. Test another publication without client changes, unavailable sources, conflicting passages and missing evidence. Keep table headings and exceptions with the rule. The [hybrid experiment](../Guides/GUIDE-hybrid-rules-retrieval.md) remains on hold.
3. **Conversation.** Use the [shared controller](../Design/DESIGN-unified-world-conversation.md) and read-only Rules authority. Keep delivery, streaming, history and recovery in Buddy. Bind evidence to the accepted turn and book. Changing books isolates follow-ups. Test retry, stale access, unsupported questions and citation inspection. No automatic scene reads or combat mutations.
4. **Saved Rules.** Save the question, ruling and source references under the current owner. Filter by book and reopen after reload. Recheck access when reading. Test duplicates and account and World changes.
5. **Release.** Rehearse the same question and follow-up across surfaces while signed in. Verify the source and recovery, record failures and remove owned test conversations. Measure Send to first usable ruling and saved reply, median and p95, separating cold and warm runs, retrieval and generation. Target about two seconds for ordinary questions and under four for involved questions. The [Adventure timings](ROADMAP-conversation-latency.md) are a comparison only. A spinner or unverified draft cannot satisfy the target.

## Published evidence contract

[Server #58](https://github.com/Drakosfire/DungeonMindServer/pull/58) owns the published manifest and hybrid search. Buddy uses the already configured private DungeonMind API origin and service key on the server. GET `/api/live/rules/books?world_id=…` lists books for an admitted owner. Newly published editions get default starter questions until tailored ones are available. No raw search endpoint or service credential goes to the browser.

Buddy verifies each returned passage against the selected edition, text, page label and section. No page is inferred where one is missing. A stale edition requires a catalog refresh. An upstream failure must remain distinguishable from an empty search. The two limited pilot bundles remain separate from the published catalog and existing historical citations.

## Explicit question boundary

Toolbox Send explicitly requests a rulebook search. This read-only operation has no World action choice. Keep the World composer, its selected conversation and its pending work intact. The panel supplies a selected edition and up to three prior exchanges as untrusted context. Retrieve again for each question, keeping the current question separate from a supplemental search for earlier topics. Only the current passages can support the ruling.

POST `/api/live/rules/worlds/{world_id}/ask` uses the existing owner check, fast discussion writer, stream observer and final SDK response verification. It returns newline-delimited progress, provisional prose and one terminal answer or failure. The writer sees short passage aliases. Buddy attaches only verified source identities to the accepted segments. A missing match yields an empty answer. An interruption discards provisional prose and leaves the question for deliberate retry. Never apply edits or append these tool lookups to the GM's World transcript.

For long scenarios Buddy can use the supplemental search for a possible rule heading (for example, concentrating → concentration). Keep the complete question first and retain the same passage budget and one writer call. Short follow-ups still use earlier questions.
