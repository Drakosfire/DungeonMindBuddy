# Typed arguments after Domain → Action

Reviewed against [Buddy eda0ac2b8d1](https://github.com/Drakosfire/DungeonMindBuddy/tree/eda0ac2b8d1). Line numbers below refer to that revision. This is a source audit of the eight bindings in `apps/live_control_server/services/conversation_opening.py:111–121` and adjacent paths. It distinguishes observed failures from code risks. It does not claim model quality from source inspection.

## Priority and ownership

1. **Graph creation.** Replace the two grammars with strict arguments for every governed request. Measure the existing Old Mill J02 controls, paraphrases and J03 second link. Check the actual commit, absence of partial writes, and replay separately from argument quality.
2. **Graph Connect.** Bind existing endpoints and edge direction from typed arguments. Keep the authorized candidate set and recheck target IDs before commit. Do not guess the direction from apostrophes, word order or punctuation.
3. **Document creation and editing.** Reuse the typed creation and patch results. Distinguish the destination from content that mentions another session. Use the Session 32 refresh versus open instruction contrast and Session 31 edit on isolated Elderwyld. Verify receipt-based Undo.
4. **Older entries, image movement and placement.** Route fresh legacy Graph requests through the shared opening before retiring direct discovery. Preserve historical receipt lookup. Verify the existing Build and Adventure controls separately.
5. **Reading.** Measure discovery separately from final use of evidence. Retain ordinary lexical search and check how much the wording rules below change which sources reach the model.

## Effect paths

Paths without a directory are under `apps/live_control_server/services/`.

| Capability | Evidence and consequence | Keep |
|---|---|---|
| Add and Create and Connect | `conversation_graph_write.py:111–145` and `pi_graph_connect.py:85–225` recognize verbs, noun phrases, possessives, punctuation and an optional “also” clause. One phrasing can bypass argument resolution while an equivalent request cannot. | One settled capability, exact submitted names, supported kinds, unique visible endpoints, allowed predicates, direction, journal-first recovery and one native commit for the primary pair. |
| Existing-object Connect | `pi_connect_evidence.py:168–207,270–304` inspects possessive grammar and splits sentences to veto direction. It also builds different menus from predicate words and can omit earlier messages. `pi_connect_reasoning.py:150` checks literal support. | Preserve the difference between a statement and an example, ambiguity handling, the pending identity and the original actor. Replace grammar with typed evidence for each endpoint and predicate. |
| Recap creation | `conversation_document.py:81–99,213–229` independently extracts session digits and campaign labels after the writer already supplied them. A worded number or multiple session references can force clarification. | Check campaign membership, distinguish GM evidence from assistant suggestions, preserve corrections and editable metadata. Do not let incidental numbers become destinations. |
| Edit | `conversation_document_edit.py:83–112,140–150` removes a matching title, parses campaign and session expressions, then checks whether the page title occurs in patch text. The latter can switch a named target to the previous receipt. | Check target and original span separately. Never silently retarget. Keep saved version, layout and draft protections. |
| Undo | `conversation_document_undo.py:17–50` already uses a typed named, previous or unresolved selection and a receipt lookup. No competing sentence parser found in this binding. | Keep ownership, receipt order and current revision checks. |
| Passage correction | `direct_passage.py:78–106` uses escaped title matches during overflow to nominate candidates. This can affect recall but cannot by itself authorize editing. | Preserve original-passage comparison and exact source identity. |
| Prepare combat | `conversation_roster_action.py:67–149,170–238` resolves a saved choice and checks the captured card and roster. No competing command grammar found in this binding. | Keep saved card, source spans, quantity, sheet identity and revision checks. |

## Other entry points and reading

- `agent_turn_service.py:7880–7884,7900–7911,8023–8036` distinguishes fresh legacy commands from historical recovery. Removing the shared parser outright would also affect old turns without recorded ownership. Authorize no new effect on recovery.
- `src/application_state/build_proposal/image_move_decision.py:411–430` can change an affirmative image move to discussion based on a question mark, “please”, layout vocabulary or a direction expression. Check the requested image and supported slot as arguments instead.
- `src/application_state/agent_conversation/plan_author_location.py:604,762–782` interprets quoting, prepositions and sentence boundaries to admit scope. Preserve selected text, identity, explicit exclusions and actual destination constraints.
- `native_graph_reads.py:478–487` uses an arrival pattern and capitalization to select an episode search. `native_source_candidate_scope.py:246–294` uses name and route wording. `src/application_state/agent_conversation/corpus_source_search.py:21–22` recognizes specific as-of session phrasing. These can change candidate coverage before evidence selection.
- `rules_lawyer.py:178–199` adds a concentration search hint while preserving the current query. `native_source_navigation.py:30` tokenizes search text. Treat these as retrieval behavior, not permission or intent. Machine identifiers, hashes, predicate syntax, Markdown and saved-source comparisons remain legitimate deterministic validation.

## Evidence before the typed migration

[OverMind #388](https://github.com/Drakosfire/DungeonOverMind/pull/388) measured three isolated Luna argument requests on [#8928](https://github.com/Drakosfire/DungeonMindBuddy/pull/8928). The standalone paraphrase bound Corvin Vale as a person in 1,728 ms (180 input, 48 output). A reconstructed follow-up did the same in 1,431 ms (209/68). The compound sibling negative set additional work required in 806 ms (181/55). No provider billing figure was captured. No routing or effect credit comes from these calls.

An isolated Elderwyld replay used controlled Jev choices and the exact retained standalone response. It added one person, kept 5,436 edges and 51 page snapshots unchanged, reopened the saved result and returned the same receipt on duplicate submission. The replay took 40.354 seconds to the saved turn, including local work and simulated transport. It does not measure live model latency. Publication performance belongs to Optimization.

Keep these results separate from the replacement path. Compare new model calls, tokens, latency, cost availability, result and receipt against these controls. Save the private self-contained trace packages for inspection.

## Governed Graph creation

[Buddy #8931](https://github.com/Drakosfire/DungeonMindBuddy/pull/8931) binds Graph Add and Create and Connect through typed arguments after Action, including plain requests and references to earlier discussion. Both main and serving passed 235 checks each. The result applies to the shared governed entry. Existing-object Connect, older entry points and the other migration items above remain separate.

Each run below used the same eight requests. Six came from Old Mill J02 and J03, one reconstructed the “Add him” follow-up, and one deliberately submitted the compound request to Add to check that it declined to make a partial save. The historical comparison uses the original attempts. Each trial sent eight isolated argument requests to GPT-6 Luna. No Jev routing, retrieval, writes or end-to-end score is inferred. Provider billing was unavailable.

| Registration | Correct | Median argument time | Slowest | Input tokens | Output tokens |
|---|---:|---:|---:|---:|---:|
| [Initial fields](https://github.com/Drakosfire/DungeonOverMind/pull/389) | 6/8 | 1.18 s | 1.90 s | 2,165 | 556 |
| [Described fields](https://github.com/Drakosfire/DungeonOverMind/pull/390) | 8/8 | 1.06 s | 2.31 s | 2,953 | 944 |

The initial response left Corvin Vale’s kind unresolved on the standalone control. The second-link paraphrase produced younger_brother_of where the benchmark expects sibling_of. The revised field descriptions explain kind inference and the canonical predicate. Both cases passed once with the other six retained. Token usage increased. These observations cannot establish a reliable latency or quality improvement.

A separate isolated Elderwyld replay used controlled Jev and the exact retained Luna request and response for “Create Corvin Vale without any connections”. The saved turn took 35.312 seconds with simulated transport. One person was added (2,976 → 2,977 nodes). All 5,436 edges and 51 page snapshots stayed unchanged. Reopening the conversation showed the saved turn, and submitting the same request returned the original receipt. This verifies the standalone write path only. The initial lab setup called the obsolete kind decision and stopped before Send. Removing that setup probe required no new model call.

## Typed recap delivery

[Buddy #8936](https://github.com/Drakosfire/DungeonMindBuddy/pull/8936) moved destination resolution to the creation writer. Buddy checks the typed session and its literal against admitted GM history, checks the campaign against the authorized catalog and verifies the binding at save. The [serving port](https://github.com/Drakosfire/DungeonMindBuddy/pull/8937) passed the same 45 mounted checks. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51661634028) activated d4903c99c82.

The isolated Elderwyld B04 follow-up saved one populated Session 32 recap in the correct campaign. All 51 existing pages remained unchanged and the transcript reopened. [Registration](https://github.com/Drakosfire/DungeonOverMind/pull/391) retained the earlier discussion and Domain decisions and controlled both Actions because the menu changed. Only the writer was live. It took 2.129 s with 665 input and 203 output tokens versus the historical 3.550 s with 524 and 162. Estimated list cost was $0.0001680 versus $0.0001334. One observation cannot establish a speedup or routing quality. The private walkthrough is Elderwyld-Typed-Recap.html.

In the signed-in isolated test World, the follow-up correctly resolved “thirty-two” from discussion despite a background session. No campaign was available, so no recap was saved there. A subsequent ordinary document request saved the event and opened the correct text in Build. Retain the test chat. Hosted recap persistence remains unverified.

## Typed document edit

[Main #8939](https://github.com/Drakosfire/DungeonMindBuddy/pull/8939) and [serving port #8940](https://github.com/Drakosfire/DungeonMindBuddy/pull/8940) both passed 78 focused database-backed cases. The writer resolves recap qualifiers from the admitted discussion and pending clarification. The host checks the saved target, revision, binding and exact patch. A title inside patch content needs independent previous-result proof. Pending campaign identifiers cannot silently select unbound lore. This can require clarification when a title also appears in replacement text.

[OverMind #392](https://github.com/Drakosfire/DungeonOverMind/pull/392) reused the existing seven-turn isolated Elderwyld journey. Four controlled discussion turns preceded save, edit and Undo. The final three Domain results and Undo writer were replayed, Actions controlled and retained creation adapted to supply the literal session number. The edit writer alone ran live. It received all five earlier exchanges, appended the exact paragraph to the same Session 32 recap and Undo restored the original body. The transcript reopened after each turn and all 51 original pages stayed unchanged. The private Elderwyld-Typed-Edit.html and JSON retain the compared requests and responses.

| Edit writer | Seconds | Input | Output | Reasoning included in output | Estimated USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Historical measurement | 1.412 | 699 | 39 | 0 | 0.0000894 |
| Typed qualifiers | 2.972 | 871 | 302 | 241 | 0.0002381 |

Both used GPT-6 Luna with zero cached input, priced at repository list rates. The starting saved text matched exactly. The slower sample warrants monitoring. This single comparison cannot isolate the timing cause or establish end-to-end routing quality.

[Deployment 51664830978](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51664830978) confirmed live revision 7decd690a0f. In the signed-in isolated test World, Graph conversation changed the body of Dawn Courier from dawn to dusk. Build opened the same saved document with dusk. “Undo that edit” in the same conversation from Build marked the edit undone. Reload showed the original dawn text. Both traces were retained. This verifies ordinary document editing across pages. Recap persistence was exercised separately in the Elderwyld copy.

## Evidence selection and the multi-record refresh

[Case 5](../../evals/plan-authoring-benchmark.md#build-corpus-research-1) exercises a Build conversation on an isolated populated Elderwyld copy. [Registration #393](https://github.com/Drakosfire/DungeonOverMind/pull/393) ran once on [the World change](https://github.com/Drakosfire/DungeonMindBuddy/pull/8948). The later native Build and Adventure writers and review tools were checked separately. No private text or turn identifiers belong in this report.

**Delivery and binding succeeded. The registered verification failed.** The reply saved in 8.712 seconds and matched after reload. All three sessions appeared. The writer selected six passage IDs from 443 choices across five records. Every ID resolved to its own offered text. All six reopened from the saved source before and after reload and matched the excerpt hashes. All 51 original pages remained unchanged. Broad paragraphs outpaced their single supporting sentences. The answer cited only one of the two Session 30 versions, so live cross-version synthesis remains unproven. Offline, the original conflicting passages mapped to distinct owners.

The trace export marked the writer transport interrupted. All four exported request bodies matched the independently retained outbound bytes, the last streamed event was response.completed with completed status and the history row was complete. Do not infer clean transport closure from successful delivery. Preserve the failed no-gaps assertion and the original failed delivery separately.

| Measurement | Original hosted failure | Isolated fresh Send |
| --- | ---: | ---: |
| Recorded trace window, seconds | 16.262 | 8.366 |
| Jev calls | 6 | 3 |
| Jev input / output tokens | 109626 / 28735 | 18622 / 4719 |
| Luna input / output tokens | 14735 / 710 | 17072 / 694 |
| Luna transport, seconds | 4.579 | 5.336 |
| Estimated total USD | 0.006433 | 0.002836 |

List estimates use traceCostEstimate and planner_pricing with zero cached input. The first two decision requests matched. Retrieval diverged on the third call with 137 candidates instead of 226. The catalog and environment differences preclude a speed or savings claim. Two signed-in isolated production checks saved answers but did not discover the requested page. Neither establishes successful hosted citation reopening.

Fresh World, Build and Adventure citations use offered handles. Connected page and relationship reviews now hydrate their exact origin before existing review validation. Retain older quote-shaped records for historical replay. Literal user corrections, authored rule text and the proposed replacement in an edit have separate contracts from saved-source citations.

## Existing-object Connect

[Dialogue #8942](https://github.com/Drakosfire/DungeonMindBuddy/pull/8942) preserves earlier GM and assistant turns even when both endpoints are named again. [Direction #8953](https://github.com/Drakosfire/DungeonMindBuddy/pull/8953) replaces the possessive and sentence grammar check. In one request Jev selects a catalog fact and its target, or Luna selects a directed pair and its target for an open relationship. Buddy checks agreement before proceeding. The two answers come from the same model call and can agree on the wrong direction.

[Serving port #8955](https://github.com/Drakosfire/DungeonMindBuddy/pull/8955) matched the four reviewed paths on main. The 233 passing Graph Connect checks on each tree used simulated decisions. They test handling of those decisions and do not establish model accuracy on OM03.

Previously in `pi_connect_evidence.py` at 826266431d3, `separate_setting` requires a reproduced context phrase separated by punctuation or a line boundary before it can narrow a clarification. The catalog fast path still relies on a literal predicate match. Preserve competing identities and the World’s allowed relationships when replacing these checks.

[Activation 51676291707](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51676291707) served 5cb6d1b6616. In a signed-in disposable World, discussion of an alliance left five people and two relationships after reload. The GM then named the two people again and asked to record the relationship just discussed, omitting its label. Copy trace showed both earlier speakers in Luna’s input. Jev chose Run (64%) then Graph Connect (100%). Luna selected the directed pair, allied_with and the corresponding target. After a second reload the Graph showed exactly the intended third relationship, still five people, and the saved answer.

The follow-up’s first attempt covered 5.760 seconds from trace start to close. Two Jev calls reported 2,061 input and 261 output tokens together, about $0.000086 at the displayed rates. Luna reported 973 input and 148 output tokens. The export showed no Luna price for this call. This is a hosted functional check with an allowed alliance, without a comparative Elderwyld accuracy or latency claim.

Graph Connect now offers an incidental setting by alias when the current Graph identifies a unique location. The chosen pair includes the setting ID. A setting may narrow an identity question only. People, unknown kinds and ambiguous locations remain candidates, and the full competing group is still offered even for a known location. This replaces the copied phrase and punctuation check. Test the Old Mill heading and setting alongside Mira/Myra in both orders. The literal predicate menu is a separate remaining dependency.

For two groups, Graph Connect offers both directions of every permitted catalog relationship, independent of wording. Jev binds an exact fact and counterpart, requests interpretation for an unlisted relationship, or leaves the arguments unresolved. A literal GM evidence check runs after selection for both catalog and open predicates. An assistant suggestion alone is insufficient. The catalog request now also runs before open interpretation when a catalog exists but no label appeared in the current request. Measure that additional request separately from Graph publication. Discovery, unresolved identity and publication still have their own checks.

Review found a false source of support when an earlier GM message used the same role for an unrelated pair and only the assistant suggested it for the requested pair. For a direct pair with history, Jev or Luna selects a GM turn ID in the same argument call. Check the label there. A historical correction can refer back to the two Graph identities across GM messages without crossing a different group. Tests exercise unrelated and partially shared pairs. A conflicting label for a selected correction fails. Selecting an outdated message can still miss a correction. This is a grounding check, with semantic selection left to the resolver.

### Hosted correction and follow-up

[Setting #8957](https://github.com/Drakosfire/DungeonMindBuddy/pull/8957) and [catalog #8958](https://github.com/Drakosfire/DungeonMindBuddy/pull/8958) shipped in [#8959](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51679806415). All 252 Graph tests passed on the main and serving trees using simulated decisions. Location clarification was exercised there only.

In a signed-in disposable World, the GM described a rivalry for discussion, then said “Correction, allied with.” Reload showed the original five people and three relationships. A follow-up requested the connection by both names without specifying a role. All four prior messages reached argument resolution. Jev chose Run (84%), Graph Connect (100%), the corrected fact (99%), the matching target (82%) and the second GM message (83%). Reload showed the saved answer and exactly one new alliance in the intended direction.

The first save attempt took 4.993 seconds from trace start to close. Three Jev calls reported 2,952 input and 411 output tokens, approximately $0.000124 at list rates. The earlier #8955 example took 5.760 seconds and used Luna after two Jev calls. Different people, history and Graph state preclude a speed comparison. This verifies a single signed-in correction. The full OM03 panel and isolated Elderwyld comparison remain open.

Next separate the fresh legacy command path in `agent_turn_service.py:7880–7884` from original-operation recovery at lines 7909 and 8034 (main 8c5826ca1d8). Preserve the complete-only Index case in `tests/test_agent_turn_service.py:7111` and exact historical operation identity. World questions already bypass this direct parser.

## Operation ownership audit at bb900d3b02d

This pass checks what data crosses the provider boundary after action selection.
File names below are in `apps/live_control_server/services/`.

* **Find and List** — Historical turns can replay the snapshot supplied to
  the original writer. For fresh World turns, Jev selects Find or List.
  The admitted writer gets the selected action, original question and prior
  exchanges. The only fields it binds in `search_corpus_catalog` are
  `records` (pages, statblocks or both) and literal `terms`. Buddy checks
  access, reads the requested catalogs and renders counts and matching names
  together. An empty Find asks for the missing name. An unfiltered List
  returns all authorized names in scope. Names visible in prior replies can
  recur in dialogue. The host adds no catalog to the resolver request.
  Reading a prepared roster or played event still requires source evidence.
  Keep historical readers and use a compatible reader after a local result
  is saved. Check the Thrinn request against populated Elderwyld separately.
* **Prepare combat** — `roster_selection.py` builds a name map from all
  entries and sends it with the card words to resolve groups. Separate
  group extraction from local sheet lookup next. Preserve ambiguous aliases
  for semantic resolution and the explicit sheet choice in
  `conversation_roster_action.py`. This is the same exposure risk.
* **Direct passage** — `direct_passage.py` uses local title nomination on
  overflow, including a regex over conversation prose. Replace that fallback
  with typed title hints. Passage disambiguation still needs excerpts.
* **Graph Connect, document edit and Undo** — `pi_graph_connect.py` calls
  action_candidates and rechecks the graph. `conversation_document_edit.py`
  passes conflicting titles to resolve ambiguity. `conversation_document_undo.py`
  resolves the reference from dialogue. Preserve the local identity and
  revision checks. These calls serve different purposes from delegating a
  catalog search.
* **Source retrieval** — candidate inclusion is a relevance judgment.
  Inspect candidate batch sizes separately from literal inventory requests.
  Relevance alone cannot establish an exhaustive count.

These are code observations. Only Find and List are in the implementation scope.

### Graph Connect · catalog alliance evidence

The seven-pair [Right Action comparison](https://github.com/Drakosfire/DungeonOverMind/pull/560) exposed the same downstream failure on both builds. Jev selected the directed catalog alliance and the matching counterpart. Buddy rejected the GM’s noun because only the predicate spelling and its spaced form passed the literal check. Keep the original failure in both scores.

For a selected catalog alliance only, the GM’s “ally” or “allies” can support that fact. The evidence check cannot choose a role, direction or tool. Buddy excludes participant mentions in the selected GM turn, including alternate names, before checking that wording. The same GM turn and pair must still be established. Custom facts retain their literal evidence contract.

A separate offline replay on main plus this validation change matched all three serving requests byte for byte. Reusing their responses produced exactly one directed alliance, no new person, a matching assertion receipt and identical SQL, visible and reopened replies. No new inference. The replay is independent of the Domain wording comparison.
