# Semantic character interpretation

Interpretation projects evidence and possible capabilities. Live resources and action legality require separate checks. [Combat integration and open gaps](ROADMAP-combat.md#rules-graph-and-combat)

**Registered · 2026-12-18 · C1–C8 and four follow-on consumers delivered · [C1 contract](../Design/DESIGN-character-interpretation-v1.md) · [C2 evidence](#c2-evidence-and-c3-handoff) · [C4 decision](../../evals/character_interpretation/decision-v1.md) · [Delivery evidence](#delivery-evidence)**
[Roadmap index](README.md) · [Players foundation](../Plans/ROADMAP-players.md) · [Buddy design patterns](../Guides/GUIDE-buddy-design-patterns.md)

A GM should be able to find an ability, see what it costs, check when it
returns and open the exact passage that supports the answer. The same facts
should survive a change of view, a level comparison or a question to Buddy.

Buddy owns this workstream. Players is the first consumer. The delivery record below separates hosted acceptance, local fixture checks and research limits.

## SL11 · Casting sources verified offline

[Mira results and replay](https://github.com/Drakosfire/RulesIngestion/blob/main/evals/semantic_lifting/srd_effects/SL11-results.md)
matched all four development cases and 45 controls without new inference.
Sleep retained Wizard INT DC 13 and Magic Initiate WIS DC 11 together.
An invalid preparation left the feat available.
Keep sheet choices separate by grant, including incomplete choices.
Limited to the level-one profile. Live binding, spending and promotion remain held.

## Delivery evidence

2026-12-18 · The linked activation logs and individual PR threads retain image identities, exact-head reviews, checks and retries.

### Players

| Gate | Evidence |
| --- | --- |
| C1–C2 | #7573, #7575, #7578. Ordered widget and reviewed-region fixtures. 5,394 text widgets checked against six private exports. Unsupported controls stay explicit. |
| C3–C4 | #7579, #7580, #7581, #7583, #7585, #7586, #7587, #7592. [Frozen decision](../../evals/character_interpretation/decision-v1.md). The six populated synthetic sheets and 30 blind reviews did not qualify automatic semantic inference. Keep deterministic drafts and explicit review. |
| C5 | #7593, #7595, #7598, #7606. Private App 0256 revisions, owner and binding checks, original evidence, replay, conflicts, revocation, immutable history and retry. Offline PostgreSQL rehearsal from 0255. |
| C6 | #7601, #7609–#7611, #7614. [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50374689556) at 3ae29a34e46b. Responsive options at 390, 1140 and 1360 px. Synthetic signed-in upload, explicit acceptance, linked spenders, alternate descriptions and same-source replay. |
| C7 | #7616, #7618. [Inventory](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50375391992) at 6efeeb560fe4 and [queue](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50376432811) at f0d73cd5cfed. In a disposable World, one prepared draft persisted across close. Pause and reopen recovered another completed request. Resume finished the remaining two. All five revisions remained, with one accepted and four drafts. No user roster batch. |
| C8 | #7620. [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50378530069) at 6decc28777d9 after a checkout failure before staging. Signed-in revisions 1 and 2 showed two charges becoming one, the same partial sunset and full dawn recovery, removal and addition. The equipment namesake stayed separate. Both archived page citations reopened. Combat kept 25/31 HP after the new maximum became 39. |

**Release incident.** [0256 activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50367645495) committed the migration and then failed startup because an import resolved only in the checkout. Production returned 502s and timeouts. #7612 corrected the package path and added a final-image import check. After restore verification and journal inspection, the operator recovered forward with #7613 at 5373174c on [run 50372519398](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50372519398). No migration replay, database restore or rollback. Public checks and signed-in archived PDF access recovered. A later interrupted combat save retained an exact retry, verified by reloading the saved damage.

### Performance

Same Chromium device, local Vite, intercepted six-character roster, 1360 × 920, 12 samples per phase before and after. Milliseconds show median / nearest-rank p95. The after run at 0ec44b21aaec includes C8 and the first three consumers. Local timings exclude hosted storage and network latency.

| Phase | Roster or selection before | After | First usable option before | After |
| --- | --- | --- | --- | --- |
| Cold | 384 / 876 | 380 / 865 | 576 / 1422 | 389 / 875 |
| Warm | 347 / 379 | 344 / 348 | 524 / 557 | 349 / 353 |
| Switch | 9.45 / 10.5 | 4.35 / 5.3 | 176.5 / 196 | 13.85 / 14.8 |

Automatic PDF requests fell from two per phase under development StrictMode to zero. Hosted route tests reject graph projection for populated sheet reads. The accepted read path loads saved material without provider calls. These are separate checks from the timing harness. No paired hosted timing baseline was collected.

### Separate consumers and recovery

- Combat #7621 and creatures #7623 reached [a8f5eeedd849](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50380830580) after the earlier build failed to fetch a locked dependency before staging. Opening the pinned v1 combat reference after v2 showed the original two-charge cost, both spenders and recovery. Closing it kept the encounter saved at 25/31 HP and AC 16. No spending controls.
- The shared creature detail links explicit costs and usage-only resource references without assigning amounts to the latter. Both renderer layouts passed exact revision tests. Local Chromium opened Greatclub and its rule-key citation from the saved revision fixture through the full page. The disposable hosted World had no saved creature. No live generation ran for this check.
- Availability #7624 and compatible reader #7625 reached [0371ff5f437a](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50381540198) after retrying a pre-stage connection timeout. The bounded Players question rechecks authorization through the owner-only exact reading. From Features on v1 it cited two pages, three entries and the two-charge cost while declining to claim remaining uses. View source opened the archived two-page PDF. On v2 the owner replaced an incomplete link to restore its outdoors condition. Reinterpretation kept the one-charge amount, condition and original passage at v2. This question uses a structured selection and does not add character text to general chat.
- In local Chromium, a refused preview, a 30-second timeout and a successful retry produced zero sheet writes. Escape originally lost focus. #7627 restored the initiating button on repeat. Verified Enter and Space, ordered options, a long unbroken label, 390 px width and 200% CSS zoom without horizontal page overflow. DOM and Chromium accessibility-tree order matched. No screen reader session was conducted.
- Additional systems #7626 and focus restoration #7627 reached [32733a680038](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50382809479) after a registry push failed before staging. No rollback. Two synthetic, populated widget PDFs saved as revision 1 without a level in the disposable World. After reload, Fate Accelerated preserved zero fate points, refresh 3 and a once-per-scene restriction. The unfamiliar Lantern Fleet sheet kept three stations in source order, a once-per-watch cost and distinct order and tool entries named Chime. Both used the same reading components. Escape returned focus to Add player. Reopening combat again confirmed the v1 cost and 25/31 HP.

### Verification scope

The final application revision passed 105 UI tests covering Players, saved creature pages, both statblock layouts and encounter assembly. Two overlapping Python runs passed 40 focused storage, import, review and hosted authorization cases and 48 evidence, interpretation, structure and correction cases. Counts are per run. The full synthetic scenario spans hosted verification and fixtures. The split Brace passage and Mend’s separate recovery clauses are fixture checks. Hosted tests used a different synthetic sheet with a repeated feature and a partially recovering shared pool. The six private discovery sheets were not a held-out sample.

Keep level-free snapshots readable on rollback. Once a null level is stored, never roll the application back behind 0371ff5f437a without an equivalent reader. Normal roster, PDF and graph identity rules still apply. Level-free saves require a fresh explicit choice on replacement uploads. The owner supplies the name when the PDF lacks a recognized name widget. Support for reading unfamiliar sheets does not establish automatic understanding of every game rule.

## The first acceptance scenario

Use a synthetic character with a shared pool, two abilities that spend it,
and a third ability with both partial and full recovery. Print one ability
twice, split a description across columns and leave one condition incomplete.

1. Import the sheet and review a structured preview alongside the original.
   Save once. Close and reopen Players without fetching or parsing a PDF.
2. Scan the available options, open an ability and follow its cost to the
   shared pool. Both spenders point to one pool. Its capacity does not imply
   the character has that many uses left.
3. Open the same ability from Features. The concise entry and full description
   agree. Show both printed locations. Mark the missing condition explicitly.
4. Correct a mistaken link, then reinterpret the same source. Keep the
   correction and the original wording. No new level or PC appears.
5. Upload a changed sheet. Compare the two actual revisions. Show the changed
   cost and unchanged recovery, then reopen the old sheet and its source.
   A running encounter keeps the original pin and damage.

## What discovery established

- [Current sheet storage](../../src/application_state/player_sheets.py) binds
  immutable revisions to a World and PC. At discovery it required level 1–20 and had
  system-specific fields. Leave that legacy constraint at the adapter boundary.
- [Widget import](../../apps/live-control-ui/src/players/importSheet.ts) and
  [visual extraction](../../apps/live_control_server/services/player_import.py)
  address transcription. [Action display](../../apps/live-control-ui/src/players/SheetActions.tsx)
  originally read the source on selection. Repeated headings, clipped summaries
  and different recovery clauses make whitespace cleanup insufficient.
- Six private exports contained 132 feature headings. These are candidate
  boundaries, not a count of distinct abilities. All three previous model
  arms matched 192 of 192 transcription fields. That result says nothing about
  merging duplicates, costs, conditions or summary fidelity.
- [Statblock contracts](../../apps/live_control_server/integrations/dungeonmind_statblocks/generated/models.py)
  already express rules text, activations, costs and references.
  [Manual combat profiles](../../src/application_state/combat_encounters/manual_profiles.py)
  separate labels from IDs and support optional bounds. Borrow those distinctions.
  Do not require challenge ratings, a fixed action economy, levels or HP.
- RulesIngestion offers a useful pattern for ordered evidence and joins.
  GenerationEngine provides governed structured inference. Buddy owns meaning,
  validation, private storage and display. WorldKeeper coordinates explicit
  World operations and DungeonMind owns durable World identity. No new graph
  publication follows from reading a sheet.

## Proposed contract

Keep three independently inspectable records. C1 settles their exact fields
and examples before selecting a model or changing storage.

| Record | Required behavior |
| --- | --- |
| Source evidence | Preserve verbatim content, page and field or region, reading order, heading ancestry, source digest and stable span IDs. A join retains every participating span, including column and page breaks. |
| Interpretation | Give each entry a local identity, printed label, optional role, memberships, supported facts, relationships and evidence references. Store interpretation and schema versions, extractor provenance and review state. |
| View | Select and order entries for a task. Display source terminology, optional summaries and drill-down references. The renderer controls layout. Generated text supplies neither markup nor executable instructions. |

An entry can be a statistic, resource, capability, trait, collection, option,
reference or unclassified passage. Roles can overlap. Preserve unfamiliar
terms and the original group order. Record a value as printed alongside any
supported structured quantity, unit, range or expression. Keep blank, zero,
unknown and inapplicable distinct. A citation to a book is separate from
evidence that the sheet printed that citation.

Relationships include membership, granted by, spends, restores, requires
and alternate description. Link by evidence and scoped ID. Identical names
alone never establish identity. Keep competing claims separate and flag
conflicts. Reject dangling references and circular containment. A resource
can have many consumers and many recovery clauses. Each clause retains its
trigger, quantity or full reset, conditions and exact supporting spans.

**Example.** A printed pool of four d8s has capacity four and die size d8.
An ability costing one die references that pool. An independent ability
with three uses, one recovered after a short rest and all after a long rest
has two recovery clauses. Never reduce it to a single refresh label.
If a summary ends mid-sentence, show the complete linked passage only when
the match is supported. Otherwise expose the fragment and its source.

### Storage and trust

- Scope reads, writes, jobs, caches and citations by authorized owner, managed
  World, native binding and exact character revision. Recheck access and
  binding before committing background work. Keep private content out of
  public graphs, shared retrieval indexes, analytics and model logs.
- Key derived versions by revision, input digest including reviewed edits,
  schema and interpreter configuration. Retry idempotently. Publish an
  accepted interpretation atomically. Retain the last good version on failure.
  Reject stale review decisions. Preserve explicit corrections separately
  and surface conflicts when their evidence changes.
- Distinguish a correction to sheet facts, which creates a sheet revision,
  from a correction to grouping or interpretation, which does not.
  Never count interpreter changes as character progression.
- Use form structure and deterministic parsing first. Send only authorized
  evidence through the existing explicit inference path when needed. Treat
  all PDF content as untrusted data. No model calls during ordinary reads,
  silent third-party backfills, inferred accounts or automatic combat effects.

## Players presentation

Keep the existing roster, parchment, history, source access and editable
combat handoff. Optimize the center column for finding an answer during play.

| Content | Default presentation |
| --- | --- |
| Named options | Bold group label such as **Standard Actions**. One item per line in one, two or three balanced columns based on available sheet width. Preserve top-to-bottom reading order and keep multiword names intact. |
| Named ability or pool | **Superiority Dice** · 4 / Short Rest on its own line when printed that way. Start the explanation on the next line. Expose die size, other recovery conditions and related abilities without inventing remaining uses. |
| Features and traits | Compact grouped rows with bold names, short usage and subdued references. Expand one row inline to see full text, related entries and source. Suppress raw export separators and empty lines. |
| Repeated entry | One reviewed identity with multiple routes to it. Show the relevant summary in each group and offer the same detail view. |
| Unknown or conflicting text | Keep readable source text and a visible review cue. Do not hide unclassified details or silently turn uncertainty into a rule. |

Use the same components for unfamiliar labels. System adapters may interpret
source conventions. Never dispatch rendering by class, feature name or a
fixed list of D&D action types. Keep inventory collapsed. Verify keyboard
expansion, focus restoration, screen reader order, long names, zoom, narrow
layouts and stable navigation during delayed or failed loads.

## Delivery order and exit evidence

Start each serial PR from refreshed main after its predecessor merges.
Each ID describes one reviewable outcome. Split migrations, independently
revertible consumers and changes to external contracts before absorbing them.
Keep tests and recovery instructions with the behavior they protect.

| ID | Depends on | Outcome and proof |
| --- | --- | --- |
| C1 | Discovery | Freeze the proposed contract with synthetic examples and counterexamples. Round-trip source spans, collisions, zero, multiple recovery clauses and a character without levels or HP. Record the baseline and unresolved evaluation decisions. |
| C2 | C1 | Build ordered evidence from widgets and reviewed visual text. Prove joins conserve source spans, repeated headings retain context and malformed input degrades to readable text. |
| C3 | C2 | Register and validate the semantic evaluation plan below. Deliver a deterministic baseline and independently reviewed gold with a held-out split. No candidate inference before preflight passes. |
| C4 | C3 | Compare candidate interpreters, validate their proposed links and publish aggregate findings. Record an explicit selection or retain the baseline. Keep uncertain cases reviewable. |
| C5 | C4 | Store private interpretations and corrections separately from sheets. Rehearse migration, recovery, stale edits, revoked access, duplicate retries and replay of the last accepted version. |
| C6 | C5 | Deliver Players review and compact reading using stored interpretations. Verify the first acceptance scenario, source drill-down and responsive screenshots on synthetic data. |
| C7 | C6 | Offer resumable interpretation of existing revisions. Preview counts and exceptions, verify unchanged PCs, PDFs, revision counts and encounter pins. Qualify signed-in in a disposable World before authorized roster rollout. |
| C8 | C7 | Compare entries across revisions by supported identity. Show additions, removals, changed facts and ambiguous matches. Separate grouping-only changes from progression. |

**Players release gate.** Record focused checks, independent exact-head
review, merged and deployed revisions, hosted evidence and gaps against
C1–C8. Measure cold and warm roster open, character switching and first
usable action against the same roster and device before and after. Report
median and tail latency with sample counts. Require no regression in median
roster or switch time and zero automatic PDF downloads, graph projections
for populated roster reads or inference calls on the interpreted read path.
Test timeouts, refusal, cancellation and retry without duplicate versions.

### Follow-on consumers

After C7 these are parallel-independent proposals, each with its own review
and acceptance. They may use the accepted interpretation without changing
the underlying character. C8 remains part of Players delivery.

| Consumer | Acceptance |
| --- | --- |
| Creature statblocks | Adapt existing typed rule elements into the same display vocabulary. Demonstrate matching detail views without changing accepted mechanics, provenance or automation. |
| Combat reference | Show costs, prerequisites and linked pools from the pinned version. Prove later sheet changes do not reset encounter state. Tracking and automatic spending remain separate decisions. |
| Buddy answers | Answer a question about availability using authorized sheet evidence with a revision-specific citation. Distinguish printed capacity from unknown remaining uses, abstain on missing facts and deny foreign World reads. |
| Additional systems | Qualify a populated non-D&D sheet and an unfamiliar custom profile. Prove the renderer needs no new game-specific branches. Resolve legacy level requirements before claiming end-to-end support. |

Any new shared API, ownership transfer or cross-repository execution sequence
goes through [DungeonOverMind](https://github.com/Drakosfire/DungeonOverMind/blob/main/Docs/roadmaps/README.md)
before implementation. This plan consumes existing boundaries only.

## Evaluation decision

Can structured interpretation improve reliable quick reference over the
current parser without dropping limitations or inventing mechanics?
Use [research preflight](https://github.com/Drakosfire/DungeonOverMind/blob/main/Research/preflight/README.md)
and saved evidence first. Register this as a distinct semantic task. Preserve
the transcription control, freeze inputs and settings, separate reference
answers from model inputs and record independent blind review. Do not count
the six discovery sheets as unseen generalization evidence.

- Compare the current parser, deterministic structure alone and the same
  evidence with Luna, Terra and Sol. Pin exact requested and returned models,
  prompts, schemas and provider settings. Evaluate OCR separately so reading
  errors cannot masquerade as reasoning errors.
- Score boundary precision and recall, duplicate and false-merge rates,
  relationship accuracy, condition and quantity fidelity, evidence coverage,
  abstention, latency, usage, cost when available and human correction time.
  Report per system and failure class. Archived forms and retrieval benchmarks
  support design only. Obtain authorized populated held-out examples.
- Proposed promotion gates require traceable evidence for every asserted
  gameplay fact, zero invented mechanics or false identity merges, and exact
  preservation of critical costs, limitations and recovery in accepted cases.
  Count omissions and abstentions against coverage. Require improved correct
  coverage or reduced correction time at equal coverage over the strongest
  eligible baseline. Freeze denominators and thresholds in C3. If no arm
  qualifies, keep the deterministic view and review path.

## C1 decision and C2 handoff

[C1](../Design/DESIGN-character-interpretation-v1.md) records the interchange,
synthetic fixtures, ambiguity table and adapter limits. C2 owns the ordered
evidence implementation and executable round-trip checks. Preserve source
offsets and joins before qualification. No provider runs or live roster
writes belong in C2.

## C2 evidence and C3 handoff

[C3 evaluation protocol](../../evals/character_interpretation/README.md) fixes the comparison and promotion rules before scoring.

Use the [offline adapter](../../apps/live_control_server/services/character_evidence.py)
with an authorized, bounded PDF and exact source pin. It preserves widget
order, hierarchy and blank values. For visual transcription provide a complete
review of the same revision in reading order. Unsupported controls, missing
pages and readable fallback text remain private review items outside citable
spans. Never treat an empty extraction as a complete character.

Recompute the canonical input digest over evidence and unresolved items before
accepting or reusing interpretations. Include further human edits in the
reviewed input bundle when C5 adds correction storage. C3 must independently
check coverage against the original document, including unsupported fields,
and freeze the evaluation plan before any candidate runs. C5 subsequently connected this adapter to owner-authorized review.
