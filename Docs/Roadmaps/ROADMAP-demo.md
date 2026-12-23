# Buddy roadmap — author, plan, play, remember

**Closeout audit, 2026-12-11.** Connected authoring was accepted. The
connected demo stays open for the full author–prepare–run–reopen journey and its
hosted presenter acceptance. Both tracking issues remain open.
[Connected-authoring evidence](#accepted-connected-authoring-milestone) · [Connected demo #410](https://github.com/Drakosfire/DungeonMindBuddy/issues/410) · [Hosted presenter #3837](https://github.com/Drakosfire/DungeonMindBuddy/issues/3837)

**Status:** connected demo roadmap. The detailed sequence below records the October 2026 delivery and acceptance baseline.
**Last verified delivery anchor:** API `53d4bfd70`, UI `cbb1c264`, ports8000/5202, APP0079/native0017. Protected PR1824 adoption retained3640 APP rows,1096 native rows and40813 files. Revalidate ownership/data before delivery.
**Owner:** DungeonMindBuddy; [bounded assignment](ROADMAP-demo.md).

## Current evidence pointer — 2026-11-17

The October 27 delivery anchor and dated sequence below are historical evidence, not a statement of today's deployed commit or a new dispatch. Preserve their priorities and full acceptance history; this roadmap owns the connected demo. See the [roadmap index](README.md) for current workstream owners. Re-anchor current source, runtime ownership and unresolved gates before any new work.

The [root backlog](../../Backlog.md#dated-evidence-pointers--2026-11-17) now retains the merged landing/empty-canvas capture [#3763](https://github.com/Drakosfire/DungeonMindBuddy/pull/3763), manual composer residuals and links to hosted presenter demo [#3837](https://github.com/Drakosfire/DungeonMindBuddy/issues/3837), incremental ordinary replies [#3838](https://github.com/Drakosfire/DungeonMindBuddy/issues/3838) and the still-deferred controller candidate [#3845](https://github.com/Drakosfire/DungeonMindBuddy/issues/3845). [Replay](../Backlog/IDEA-conversation-search-replay.md#evidence-reconciliation--2026-11-17) and [AW capabilities](../Backlog/IDEA-aw-workflow-capabilities.md#evidence-reconciliation--2026-11-17) distinguish merged mechanisms/local or scripted proof from hosted/live acceptance. These pointers do not reorder the product sequence, mark whole journeys accepted or activate older design drafts. Broad demo [#410](https://github.com/Drakosfire/DungeonMindBuddy/issues/410) and source-anchor acceptance [#783](https://github.com/Drakosfire/DungeonMindBuddy/issues/783) remain open.

## Verify the historical DEMO-J1 input

An operator with access to the purchased specimen bundle can locate
`specimens/01-cleaned-single-column.md` under their local bundle directory.
Keep the bundle outside Git. Set `DEMO_INPUT_ROOT` to that directory, then
verify the pinned input before using it.

```bash
input="${DEMO_INPUT_ROOT:?Set DEMO_INPUT_ROOT}/specimens/01-cleaned-single-column.md"
printf '%s  %s\n' '7a379fc9025635b1862b6af7eb5a43dd1ee9387b51cf63ba505491fffe7e68f1' "$input" | sha256sum --check
```

This pin identifies human-normalized Markdown. Production PDF parsing requires
its own evidence.

## Stream Buddy’s reply text

The [conversation roadmap](ROADMAP-conversation-experience.md#shipped-and-verified) now records the shipped streaming work, signed-in evidence and remaining acceptance. The original goal follows.

Selected on 2026-11-24. The guarded streaming path and active-conversation rendering merged in [#4656](https://github.com/Drakosfire/DungeonMindBuddy/pull/4656) and [#4658](https://github.com/Drakosfire/DungeonMindBuddy/pull/4658). Outstanding acceptance remains tracked in #3838. Start with an ordinary Ask from Build on signed-in hosted
Buddy. Show answer text as it arrives, with progress updates displayed
separately. Stream only user-facing answer text. The saved reply and citations
remain authoritative after completion and reload.

The goal is complete when a hosted browser check in Buddy Cloud Pilot shows at
least two visible text updates before completion. Measure Send to context
ready, context ready to first visible text, and Send to completion separately.
After reload, verify that exactly one reply appears and that its text and
citations match the stored turn. Automate checks for event ordering and for
disconnects, failed turns, and conversation or World switches. Partial text must
stay out of completed history and out of other conversations. Check keyboard
focus and confirm with a screen reader that the reply is announced coherently
once.

[Issue #3838](https://github.com/Drakosfire/DungeonMindBuddy/issues/3838) owns
implementation scope and acceptance. Use small, independently reviewed PRs and
record hosted verification against the deployed revision.

## October 2026 operator sequence

The October priority was to audit and freeze diverse real-corpus gold before further prompt/schema/model experiments. PR1823 exact-edge dedup and PR1824 generated-identity beat input are delivered. One unchanged ingestion sample improves actor associations but retains semantic errors; no Graph-quality pass. Q10 final-answer consumer adoption is an independent provider-free delivery repair, not a new model experiment.

1. **Own confirmed benchmark runtime regressions while continuing independent goal work.** ADVERSARY provider/approval holds are local to those actions and do not block authoring/preparation/play. PRIME owns runtime fixes; the independent benchmark chat (now ADVERSARY) owns expectations, fixtures and harness. Coordinate every15 minutes without resetting case expectations or erasing original failures. Q01 request-recovery repair#1808 is merged/delivered, allowing scope-correct recovery to proceed through ordinary grounding validation while integrity violations remain fatal. Independent unchanged Q01 delivered the required fact with two citations; that successful run avoided the rejected source-bundle option, so recovery-branch evidence remains the provider-free owner tests. Observer corrections#1809/#1810 are delivered: successful tools count separately from evidence acceptance; reported cache writes survive, and unpriced writes do not get a guessed cost. One passing Q01 does not prove corpus-wide reliability. Historical retained failures need an exact cause/current-code comparison before becoming new regressions. The unchanged Q03 parent path misses the Session5/6 ward commitments before writing; Q13/Q07/Q15 are separate controls. The [bound source ownership repair](https://github.com/Drakosfire/DungeonMindBuddy/pull/1813) is delivered#1812. Source identity repair#1813 is delivered: unchanged Q03 reads Session6 and delivers3/4 explicit commitments plus contextual destination; ordinary Plan answer and citation reopening passed, not a reliability/full-gold claim. Q13 at1813 was0/3, with Session7/8 never offered to its writer. A simpler actor search finds relevant existing Graph material; [selected-subject mention discovery](https://github.com/Drakosfire/DungeonMindBuddy/commit/fe3d79a8cc7738f5c28712960baaa9b043052700) is delivered#1815: Q13improves0/3→1/3, Q01still answers correctly. Both feeding episodes remain absent; Session8 full catalog was repeatedly offered but declined. The [source catalog description correction](https://github.com/Drakosfire/DungeonMindBuddy/pull/1818) fixes a shared narrative-source offer incorrectly described as appendices/tables/statblocks, supported by4metadata-only contrast calls and delivered#1816. Its unchanged Q13 opens full S8 Recap but selects unrelated source support for feeding; Q01 remains correct. A quote-only diagnostic and none-versus-low writer diagnostic both fail the positive citation path. A short-selector writer diagnostic selects supporting S8 in one candidate, directional evidence only. The [bounded Plan source-selector codec](https://github.com/Drakosfire/DungeonMindBuddy/commit/334c13e38ae4b4b9bac62afa915c5abf15721d3f) is delivered#1818: Q01 correct, Q13 selects supporting full S8 with qualified causation. S7 remains unoffered and again omitted; no full Q13/reliability/goal completion is claimed. The [corpus-discovery runtime slice](https://github.com/Drakosfire/DungeonMindBuddy/commit/5e4bd3eb027465e9202de511816eac76cd6a44ff), under independently reviewed OverMind#59, is delivered#1819 to make retained sources searchable without Graph donors. Unchanged Q13 declined that route and omitted both feeding events; Q01 exposed noncanonical match-term receipt order after13catalogs, leaving its search unresolved. The producer-normalization repair is delivered#1820; fresh unchanged Q01 persistedpartial15matches, advanced to provider/read/writer and delivered its supportedS8answer. Validation and the no-resend guard remain intact. The [retrieval-action relevance repair](https://github.com/Drakosfire/DungeonMindBuddy/commit/5e4bd3eb027465e9202de511816eac76cd6a44ff) is merged/delivered through#1821. Current Q13 reaches the relevant S7/S8 text but still misbinds support; independent writer diagnostics are evidence for further investigation, not a completed corpus-wide contract. S7 is accessible through a manually selected alternate Graph route, so its absence from the actual Torbin/controller frontier is not global Graph invisibility or proof of missing ingestion. ADVERSARY separately audits source-grounded extraction, participant attachment and historical adoption lineage. Imported accepted contributions without finalized publication rows do not themselves prove lost current publication; do not blindly replay them.
2. **Continue the preparation journey after confirmed regressions.** Conks now has ordinary explicit Version2 encounter adoption/reconciliation, isolated Run combat, real image selection, an operator physical d12 receipt, reload/restart and separately cited scene-note/reflection continuity. These technical rehearsals are not played outcomes or full acceptance. Fresh Sheep B began with a saved blank Plan before exact source import; reviewed first-World publication, manual highlighted wand/relationship creation and fresh cited retrieval passed. Its five drafted Scenes were manually registered through ordinary controls and saved/reloaded. Targeted Scene4 named-table review exposed a Save blocker: the shared table caption is misclassified as a root boundary. The active bounded correction is [named-table body boundaries](https://github.com/Drakosfire/DungeonMindBuddy/commit/ce35ef2e7eb8c50020f789958ef682aec97adc7a). Initial requested placement and agent-authored playable structure remain distinct limitations; do not credit manual registration as automatic agent structure creation.
3. **Resume preparation/play and memory acceptance through ordinary controls.** Preserve the scene→encounter→manual immutable mechanics successor→explicit exact-version adoption→Play→reload/resume journey. Full applicable J1–J6 twice across Of Conks and Cons and A Wild Sheep Chase, real images/selection, recorded rolls, recovery, cited memory continuity and8GB/proxy evidence remain open. Speed is a regression guard, not a standalone optimization program.

External Conks/Sheep recap creation, ingestion and publication are out of scope by operator20261027; saved scene notes, closing reflections and cited memory continuity remain applicable. Historical general recap capabilities below are not Conks/Sheep acceptance requirements.

## Accepted connected-authoring milestone

The operator accepted the connected-authoring result: Moss & Mallow Apothecary is saved, Talla's operation relationship and the reviewed Brin trade connection are published/inspectable, and a fresh conversation retrieves the connected material. Brin's owns/operates relationships are preserved. The original Mallow destination failure and neighboring authoring/clarification cases supplied the repair evidence; old Noll/Nella alternatives are not new requirements. This acceptance permits broader preparation/play; it does not establish J1–J6 or Plan proposal acceptance.

Merged/delivered foundations include#1785 interactive page work plans and shared object controls;#1789–#1792 destination/origin/routing corrections;#1793 construction attention;#1794 gold activity and quiet Debug;#1795 whole retained conversation export;#1796–#1798 exact reviewed-step intent/selection;#1799–#1801 source-witness/relationship grammar repair;#1804–#1806 draft/projection/source-identity recovery. Their handoffs, exact review/merge evidence and private ordinary dogfood remain in Git/PR history. These shipped pieces are not unbuilt milestones or proof of every authoring/recovery scenario.

Generated writing, tables, media and plan/checklist objects belong on the Surface by default. Genuine clarifying questions stay inline in chat. Author-controlled review/edit/selection/continuation and Save remain explicit; invented possibilities are distinct from played facts. Conversation supports the visible object with concise acknowledgments, inspectable inline citations and truthful activity. Full evidence/prompts and previous attempts belong behind Debug; actionable recovery remains visible. Export collects every retained page/attempt and labels missing diagnostic material.

Preserve retained sources, Worlds, drafts, versions and session state throughout. Grid/canvas/map authoring, object Trash/restore, optional conversation projection, hosted work and richer combat automation remain separately selected scope. Parked#1764 and disjoint hosted#1802 are not activated here.

The remaining sections retain broader acceptance criteria and historical evidence; their older “next” wording does not override the owning roadmap or bounded assignment. Git history preserves the superseded immediate-gate chronology.

## Broader authoring, preparation and play objective

Deliver a dependable local Build→Plan→Play→Combat→memory loop on5202, using
shared Surface components, exact source/mechanics identities and recoverable
user work. The operator's2026-10-23 refinement prioritizes ordinary authoring:

**Discuss the current page → request a draft or revision → see it staged at the
intended page location → edit, keep or discard it → save → reload and continue.**

The authored working page is primary context; retrieved World evidence and played
facts retain separate authority. Page results belong in a shared on-page proposal
host; conversation carries concise discussion/acknowledgments and compact named
citations. Floating conversation design follows that ownership. Requested concrete lists
belong in page suggestions, including a brainstormed list of names. The operator
also wants tables to visibly take shape on the page, using actual construction
progress and progressive rows/fields with a preview-render beat; this remains
forward authoring work, with direct editing and Save as the completion flow. Preserve original
provider output and independently recover edited proposal/review state. Never
silently substitute a discussion answer when a requested page operation is blocked.
The delivered authoring foundation includes explicit placement failure, original
anchor recovery, shared on-page review, direct edit/move/Keep/Discard, selected
passage replacement, exact-save recovery and shared floating conversation.
[Current working-draft context](https://github.com/Drakosfire/DungeonMindBuddy/pull/1691),
[exact saved-line reads](https://github.com/Drakosfire/DungeonMindBuddy/pull/1693),
[decision body aliases](https://github.com/Drakosfire/DungeonMindBuddy/commit/3b6556ea0ab01b810fc358aec5cc07e6bfc16f92),
[source admission](https://github.com/Drakosfire/DungeonMindBuddy/commit/573d6a4dec7f91fa8d1e2f0c7734c8cf4335f0aa),
[admission diagnostics](https://github.com/Drakosfire/DungeonMindBuddy/commit/45effa24e02c9a87a642f35e37c589840d88d618),
[complete follow-up history](https://github.com/Drakosfire/DungeonMindBuddy/commit/ada13b16ab0b6c1b8b009df02461b2af380e2028)
and [neutral proposal acknowledgment](https://github.com/Drakosfire/DungeonMindBuddy/commit/baee545074120817cdeb66d54d2253059e1edde4)
are delivered. Their PRs retain detailed evidence.

One owned synthetic table-authoring loop passed generation→direct edit→move→reload
of the edited review→Keep/Save→API restart→reopen. Exact draft and both prepared
requests were inspected; the simple writing trace used two model calls. This does
not establish the original grounding benchmark or full authoring quality.
[Draft correction priority](https://github.com/Drakosfire/DungeonMindBuddy/commit/1c77d61afcd20fef55a82da105512b79eb162313) is
delivered after independent review and an ordinary conflict-aware page proposal,
review collapse and discard/reload check. This is narrow quality evidence.
[Exact repeated dialogue reuse](https://github.com/Drakosfire/DungeonMindBuddy/commit/1f01a28ccc841903c3017b7d7f94e58c5ea869bf) is
delivered with exact occurrence metadata and strict reversible references across
Build decisions/discussion/proposal/image calls. Its measured private-request saving
was small, not a latency claim. [Image follow-up intent](https://github.com/Drakosfire/DungeonMindBuddy/pull/1701)
is delivered: the original follow-up retained the requested broken crossing, with
real image generation, save/library reopen and rehearsal-page placement/resize
surviving reload and API restart. Original Plan bytes stayed unchanged. One journey
does not establish repeated grounding quality/performance or operator acceptance.
[Paired object read adoption](https://github.com/Drakosfire/DungeonMindBuddy/pull/1702)
is delivered after Core #140 and Buddy #1701: one pinned native snapshot supplies
both object views. Protected API delivery preserved retained state. Repeated
ordinary timing/quality verification remains open.
[Suggestion Save and placement](https://github.com/Drakosfire/DungeonMindBuddy/commit/33427af661628681becdd6493e9ac6bfc299d20d)
is delivered with the queued focus repair: owned ordinary generation/edit/scroll/
place/Save/reload succeeded without altering the operator page. Full goal and
operator acceptance remain open.

[Selected object acquisition](https://github.com/Drakosfire/DungeonMindBuddy/commit/d68320086b46a68e2b812b00588bf3d494063c25)
is delivered with exact Core141: selected objects share lazy context/ancestry,
source and Rules work stay outside. Two ordinary original grounding runs completed
in9.02s/8.21s; full quality and client performance remain open.
[Relevant grounding replies](https://github.com/Drakosfire/DungeonMindBuddy/commit/d68320086b46a68e2b812b00588bf3d494063c25)
is delivered via1705, but its live7.86s reply still included long excerpts and a
spurious gap; relevance acceptance remains open.
[Discuss/Create proof](https://github.com/Drakosfire/DungeonMindBuddy/commit/294b48309c3e07799600131855d3b22cdf3b70cd) merged1706
after independent Bugbot review. Initial frozen gold treated a requested name list
as discussion. Operator clarified it should stage a suggestion: separate stored-
response adjudication reverses the raw repeated-input comparison, while equal-
utterance coarse scores tie83.3%. Neither result authorizes runtime adoption.
[Routing context ablation](https://github.com/Drakosfire/DungeonMindBuddy/commit/fa69816c492581da38f087ebdbe2b52156270b05) is
delivered proof-only via1707: exact duplicate references worsened routing; removing
diagnostics saved1.9%input tokens on the reused cohort. No runtime adoption.
[Question instruction proof](https://github.com/Drakosfire/DungeonMindBuddy/commit/40b7f395bfdfad04b3ca0d6de3076c6ae6bfeb1f)
merged1708 as a proof-only comparison of identical candidate routing semantics
in context versus actual Jev question instructions. The measured instruction move
alone did not materially improve routing; no runtime adoption is authorized. Original
frozen scores and explicit operator adjudication remain separate evidence.


### Current conversation dogfood settlement

UI-only slices1710–1717 are merged and running on5202: shared icon/menu chrome,
continuous loaded history with explicit50-turn older pages, inline exact composed
inputs and previous-call component diffs, Jev list-rate estimates with unavailable
pricing kept explicit, centered page artwork, pane-relative document insets and
bounded quotation indentation, and shared remembered Side/Bottom/Float placement.
Side reserves width; Bottom reserves vertical clearance; Float overlays the reader.
Placement survives owner changes/fullscreen without remounting drafts. Rendered
Build/Play checks and protected adoption are recorded on the respective PRs.
The same split reader measured document text456.39→591.86px and quoted reply
156.24→336.70px after1716; these are geometry witnesses, not memory/latency proof.
The grid page constructor is a HIGH priority idea in root Backlog, not an active
implementation assignment. Selected-text→map pin→object drafting remains a
product direction requiring its own bounded contract and proof.

[Writer status-domain repair](https://github.com/Drakosfire/DungeonMindBuddy/pull/1709)
is merged40b7f395 and delivered after explicit operator resumption, independent
exact-head Bugbot and54 tests. Ordinary current-page follow-up completed9.083s,
returned the edited task, survived reload, and left revision12/source hash unchanged.
It excludes source_grounded when the underlying finite retrieval schema excludes
it, retaining authored grounding. This closes that bounded repair, not the authoring
journey. [Real table construction](https://github.com/Drakosfire/DungeonMindBuddy/commit/450fa4f0e7ca617eeaf24c70cf2b9070115c34cf)
shipped in1719 merge3ce378df, with109 backend/190 UI tests and independent
exact-head review. GE27 merge3e085168 is adopted through an exact runtime overlay.
Ordinary synthetic20-row proposal was edited, Saved and reloaded at source revision13;
Edge showed actual rows5→13→19 before final admission, but returned19 entries for
20 requested (content-quality miss).1720 fixed initial reveal: Bog Blossom's first
row appeared within the viewport at6.052s. Reload during construction retired only
delivery; original turn12cbf008 completed once on attempt1, source revision112/hash
unchanged.1721 refreshes the proposal list after exact pending-turn recovery
(138 mounted tests, independent exact-head review, UI-delivered). PR1722 delivered
[shared unsent composer recovery](https://github.com/Drakosfire/DungeonMindBuddy/commit/450fa4f0e7ca617eeaf24c70cf2b9070115c34cf):
231 tests plus ordinary two-tab exact-text recovery. Reload during first-row
construction retained newer text and recovered one attempt/writer/proposal with
Edge revision31/hash unchanged. Haunted-house tone and reward quality still need
author correction; this is recovery evidence, not full creative acceptance.

Operator assessment2026-10-24: interactive speed is adequate for current writing;
speed is now a regression guard, not an active optimization program. Prioritize
preserving work, carrying intent forward and useful trader-house/Edge possibilities.
Original grounding/image and8GB/proxy evidence remain acceptance gates, with no
new stand-alone timing run absent a demonstrated regression.

Preserve and verify the shipped scene→encounter→immutable mechanics successor→
explicit adoption→Play→reload/resume loop. Use Of Conks and Cons and A Wild Sheep
Chase for generality; full journeys remain unaccepted. This priority update does
not remove unfinished grounding/image, memory, repeated J1–J6, performance or
operator acceptance. Detailed chronology remains in Git/PRs.

## Current-state assessment

| Goal area | Delivered or directly witnessed | Still open |
|---|---|---|
| Plan discovery and conversation | Ordinary World selector opens Session 29 and survives reload. Shared conversation/composer/Retry recovery, exact current-draft context, related World retrieval, named citations and inspectable prompts/usage are delivered. On-page editable/movable proposals, selected replacement, exact-save recovery and floating conversation are delivered. One real synthetic table loop retained direct edits, placement, Save and restart; operator Worlds were preserved. | Broader author-correction quality, richer media review, representative fresh multi-turn quality and original swamp/Edge repeated roughly 10-second acceptance |
| Evidence efficiency and exact excerpts | Retained-source reuse; #1640–#1643 exact native source navigation and acquisition progress; #1644 request-local authored selectors with canonical saved excerpts. Original swamp queries completed in13.4s/14.8s; #1647 shared registered naming measured10.26s/12.36s with named exact citations. #1648 removes ineligible catalog calls; repeated13.43s/12.10s runs still make4 decisions with peripheral entity exploration; named sources and exact session review reopened after reload. #1649 guidance and #1652 typed entity navigation are merged/API-delivered. Authorized original-query repeats completed in10.85s/11.78s before types; afterward12.58s completed and17.07s interrupted. Types reach actual requests, but an incidental entity is still read; #1653 now retains failed writer text and rejecting phase in Debug; an ordinary10.82s interruption exposed an empty support list, correctly refused. Strict finite current writer output shipped #1654 with unchanged host truth checks. #1660 claim-local attribution guidance is present in actual captured requests; original repeats14.20s/12.57s remain above target. Exact citation inspection found a passage claim borrowing a Graph-only detail; its subsequent repeat used the Graph record correctly. Quality acceptance remains open. Fresh original14.51s completed; follow-up image prompt7.09s completed with6 source reuses and exact Debug schema inspected. Prompt was staged in Image Studio; later corrected original follow-up completed real generation, Save/library reopen and rehearsal placement/resize through reload/API restart with original Plan bytes unchanged. A current repeat completed grounding in11.23s and the follow-up in5.11s, but its prompt omitted the requested broken crossing despite supplied played notes; generation was held for that quality correction. No speed/quality acceptance claim | Repeated roughly10-second quality/latency acceptance and remaining unavailable reads; one original image journey is proved |
| Image workflow | Fresh authored/prepared prompt→real generation→Save→library reopen proved in Build/Plan. One corrected original grounding/follow-up→generated image→Save/library reopen→rehearsal placement/resize survived reload/API restart | Repeated original journey quality/operator acceptance and selected scene association |
| Combat foundations | Shared Plan/Play hosting/recovery, World/manual assembly, exact immutable snapshots, saved turn/HP/conditions/notes/groups; #1619/#1620 durable manual armor/HP revisions; #1621 explicit selected-actor exact-version adoption, tracker changes and reopen/restart; #1623 Plan-scene templates, immutable encounter history and scoped shared editing/recovery | Run capture/materialization shipped #1625/#1626; Conks connected witnesses passed twice (second Run preserved through navigation/reload/API restart; original versions/template/prior fight isolated). Sheep successor/adoption passed; save→Start canonical-byte correction shipped #1645. Sheep connected rehearsal passed once through restart and closing reflections; full repeated journey remains open |
| Manual Build knowledge | Exact run-pinned span proof #1651 and managed/native source binding #1655 shipped; #1656 adds lazy clean-source selection, explicit preview/confirm, exact recovery and unambiguous endpoints. #1657 removes obsolete native-prepare overlay authority and protected API delivery preserved retained state. Ordinary preview exposed a legacy-kind refusal; #1658 aligns kind choices/preflight. Ordinary explicit item and relationship publication, reload, cited next-turn retrieval and API restart passed | Type classification remained a qualified gap; full adventure journeys remain open |
| Adventures and memory | Both saved sources/review/publications and partial Plan/Play witnesses; notes/reflections available as supplemental evidence | Both applicable J1–J6 journeys twice; saved notes/reflections→cited next-session use; external Conks/Sheep recaps excluded by operator20261027 |
| Client foundations | Shared surfaces, demand loading, finite legacy cleanup, bounded/deduplicated reads and guarded retained-state delivery. #1650 defers unopened context: same-Plan DOM1141→689; Plan/Play drafts and context survive collapse (DOM proxy only). #1659 fixes ordinary autosave editor remounts; three rendered autosaves and reload retained typing/focus | Current-build cold/warm load, latency/read/memory measurements on8GB hardware or a labeled proxy; fix remaining measured waste |

#1617 merged after two Bugbot cycles at the exact reviewed head. Guarded adoption
preserved1757 pre-migration APP rows, all native rows,79 mechanics product files
and17 frozen components; API8000/UI5202 serve the same merge. The additional UI
fingerprint includes the additive schema row. Runtime health and migration
preservation do not prove a successful new model reply or close full acceptance.

## Product decisions that remain in force

- Build, Plan and Play share Markdown, semantic blocks, tables and the existing
  media object, using shared Surface components and each surface's owning writer.
- Connected scene cards, scene lenses, choices and map/location navigation remain
  adopted direction; presentation does not create storage/runtime authority.
- Plan replaces Prep. Play edits the session copy; preserve the Plan, accepted
  Run basis, scene notes, progress and history.
- Human and Agent edits share mutation boundaries. Drafts, played recollections,
  generated candidates and accepted World facts retain distinct authority.
- **Recaps are external documents.** Closing a session asks for optional final
  recollections. Notes/reflections supplement planning and external recap ingestion;
  closing does not manufacture a recap or publish World facts.
- Ingestion belongs inherently in Build: one saved document/editor, frozen run
  configuration, review and explicit acceptance. Existing exact run links must
  remain recoverable; do not add a backwards-compatibility runtime pathway.
- Source citations should name the source. Technical revision/receipt information
  belongs in Debug or inspection, with exact provenance retained behind it.
- Target an older laptop with 8 GB RAM. Do not impose new character/token caps to
  substitute for efficient retrieval, deduplication and code loading.
- A merge, component test or isolated witness does not award connected journey,
  hosted readiness or operator acceptance. Keep unproven transitions visible.

## Delivered baseline — capabilities and their limits

| Capability | Evidence | Practical limit |
|---|---|---|
| Shared writing, autosave, semantic blocks, tables and media | #1415–#1429, #1442–#1444 | Representative cross-surface round-trip and recovery still require connected acceptance |
| Plan Cards and Document continuity, vertical deck, manual focused-card editing | #1458–#1465 | Structural create/reorder/remove and dense-scene acceptance remain separate |
| Shared Contents/book collapse, reference inspection, paper layout and navbar width | #1471–#1478, #1507 | Shared presentation retains surface-specific state/save ownership |
| Legacy card paths and unused surface forwarding removed | #1479–#1481 | Finite cleanup, not proof that every unused path is gone |
| Session-copy editing, notes, close/reopen and final recollections | #1420–#1437, #1453/#1454 | Real table use occurred; not full J5/J6 acceptance |
| Saved session evidence for cited planning and explicit recap supplements | #1438–#1441, #1455 | Saved content only; real external recap with matching supplements through publication/retrieval remains open |
| Recoverable Trash and actionable draft recovery | #1445–#1451 | Not a universal source/artifact purge contract |
| Demand loading and bounded/deduplicated history, evidence and graph reads | #1482–#1499, #1511, #1515–#1524, #1558, #1564/#1565 | No actual 8 GB hardware acceptance or complete latency/memory distribution yet |
| User/Agent Rules lookup in governed Plan and Play | #1500–#1506, #1526, #1543–#1545 | Admitted public SRD 5.2.1 occupancy corpus; not all 2024 rules, travel-rule coverage or a rules graph |
| Build ingestion in the existing document: Worldbuilding/Recap configuration, review and recovery | #1525, #1535–#1539, #1547–#1549, #1551 | Editing accepted World facts remains separate; full source-quality/chronology acceptance is open |
| Native publication and exact source reopen | #1552, #1560–#1563; isolated real Worldbuilding and public Recap review→selected identity publication→cold source reopen | Selected publication, not every proposed attribute/relationship; private external Session 29 extraction was reviewable but not published and had no supplements selected |
| Native Combat C0 plus C1a World/manual actor assembly, independent copies/groups and saved World identity | #1550, #1556/#1557, #1571; actual native World selection→Save→fresh reopen/API restart | Exact mechanics snapshots and shared recoverable Plan/Play hosting delivered #1583/#1584; configured combat and connected journey acceptance remain open |
| Ordinary Build Jev retrieval (#1325–#1369), plus Plan retrieval decisions, host-owned reads and one writer; actual per-call usage | #1527–#1534, #1540–#1546 | Fresh rendered response/composer repaired by #1568; latency target not reliably met |
| Named source citations and exact lazy Debug prompt inspection, including failures | #1553–#1555, #1559, #1563 | Component and selected live evidence do not prove every fresh multi-turn/image path |
| Real image generation from an authored/prepared prompt | #1443/#1444 and actual Build image acceptance | Build and fresh Plan prompt→generated/saved asset→library reopen proved; full journey acceptance remains open |

The operator's played session established useful improvisation and note-taking.
It also exposed navigation and media weaknesses. Preserve that evidence without
calling the full local demo accepted.

## Next work — connected encounter revision

[Manual revision Save](https://github.com/Drakosfire/DungeonMindBuddy/commit/a6684f1aedff28b46a32770dc32b08b60bfb5bae) and the
[shared HP coherence repair](https://github.com/Drakosfire/DungeonMindBuddy/commit/0cea62670164ded25646d0686693022b851ad220) shipped
#1619/#1620. Real original/armor/HP successor reopen and protected restart passed;
all four encounters, both World associations and158 agent turns stayed unchanged.
[Exact-version encounter adoption](https://github.com/Drakosfire/DungeonMindBuddy/pull/1622)
shipped #1621 after one Bugbot cycle and is live on5202/APP0050. Ordinary synthetic
UI proved selected-actor AC/HP adoption, unaffected sibling, tracker turns and exact
revision4 reload after protected restart. New saved revisions do not inherit World
acceptance. The next [scene ownership contract](https://github.com/Drakosfire/DungeonMindBuddy/pull/1624)
splits C into Plan template preparation then exact Run-owned encounter creation.
The contract shipped #1622 after one Bugbot cycle. C1 shipped #1623 after two
Bugbot cycles and is live on5202/APP0051. Ordinary synthetic Plan scene creation,
two actors, Document/Cards draft recovery, four versions and exact revision4
reopen/restart passed. [C2 Run scene ownership](https://github.com/Drakosfire/DungeonMindBuddy/commit/e2b6da5a7c4f8b9bbf37081028190193eefbeabe)
shipped #1624 after two Bugbot cycles, closing complete capture, initialization
and server access design gates. C2 runtime shipped #1625 after three Bugbot cycles and is live on5202/APP0052.
Shared confirmation correction #1626 is live; synthetic Plan→Play→separate fight,
tracker changes, reload/API restart and unchanged Plan template passed. Conks
revealed empty discovery and an ambiguous writer gap shape. #1627 fixed the gap
prompt and a fresh request completed honestly; retained subject navigation after
empty discovery shipped #1628 after one Bugbot cycle and is live on5202.
A9.3-second real Conks trace recovered current subjects and ten reused passages;
answer delivery rejected an omitted redundant missing-details flag. Its bounded
host derivation fix shipped #1629 after one Bugbot cycle and is live on5202.
Fresh Conks grounding completed in7.6 seconds. The connected Conks scene→encounter
→manual mechanics successor→explicit adoption→Play→reload/API restart passed once;
Plan preparation remained unchanged. Scene notes and closing reflections persisted.
Next-session output incorrectly cited adventure passages for session recollections;
authored-excerpt guidance and exact session navigation shipped #1630 after one
Bugbot cycle and are live on5202. A fresh5.6-second response separately attributed
three session excerpts; links reopened the exact saved review checkpoint. This
is prompt-guidance reproduction evidence, not semantic entailment validation.
[Exact native source sections](https://github.com/Drakosfire/DungeonMindBuddy/commit/f2ce54282ea8c1d6aef9c2e3dd59de11d2ce91cf)
defines the producer/APP contract for appendix navigation. Reviewed prerequisites
#1632–#1637 prove native provenance, immutable catalogs, exact section reads,
producing-input binding and named citation reopening. Shared inline citation UI
#1638/#1639 is live. Plan/Play native-source activation #1640 is merged and paired
on5202 with APP0057; protected delivery preserved retained state. A fresh6.8-second
Conks query selected appendix navigation but source loading refused the registered
Build campaign-to-native-World projection. Its owning-boundary correction #1641 is merged and live. The actual appendix
now loads, but the real answer cites encounter excerpts for appendix-only facts
and selected19 sections. Evidence routing #1642 is merged/live: a fresh11.5-second
lookup produced3 actual native appendix citations and reopened original bytes
after reload. It still selected18 sections. [Retrieval progress](https://github.com/Drakosfire/DungeonMindBuddy/commit/49ccd53c4d64fd7513090062d182e4cd643f56de)
shipped #1643 and is live: acquisition outcomes now inform selection. Fresh Conks
selected14 sections with4 native citations, but took14.7s; no latency win claimed.
Original swamp grounding completed once in10.5s; its9.9s repeat failed because the
writer truncated one long authored-block handle and repeated another. The shipped
[authored selection codec](https://github.com/Drakosfire/DungeonMindBuddy/commit/baf0a6644c33c6ab1fcdedc0687511e5545c3687)
introduced request-local selectors in #1644, reviewed and live. Two fresh original
queries completed in13.4s/14.8s with exact saved excerpts and named citations; source
and saved-review reopening passed. Latency and full image acceptance remain open.
Sheep generality now has a scene-owned five-enemy encounter, original/successor
manual mechanics reopening and explicit Noke-only adoption. Save→Start Play exposed
a canonical trailing-newline mismatch; [saved authoring delivery evidence](https://github.com/Drakosfire/DungeonMindBuddy/commit/5a534527b7f14e493d69d9acab41aaaf080d7b88)
shipped #1645. Ordinary saved edit→session capture passed without reopening. The
Sheep fight retained its exact revised mechanics and combat state through scene
navigation, reload and API restart; notes and closing reflections persisted.
This is one connected rehearsal. #1646 updated the52 inherited Plan/Card test
failures to current contracts:125 owning/246 combined checks pass, with independent
Bugbot and mutation-control verification. A subsequent Sheep table rehearsal saved
manual input4 against Plan revision14, rejected out-of-range7, and reopened the
same receipt after reload/API restart. Saved notes/reflections were quoted with
named links in next-session Plan context and opened their exact review revision.
That is manual-entry durability, not random/physical dice or full journey acceptance.
Full repeated source/appendix acceptance remains open. Prerequisite tests do not establish ordinary
adventure acceptance.
Real adventure acceptance remains open.

1. **Accepted mechanics can be revised durably.** Start from an exact saved
   version in the shared editor, make manual changes, validate and save an immutable
   successor, then retain its exact saved-revision receipt. Reopen both versions.
   Saving/accepting does not replace World associations or alter a fight. No AI call is needed for a manual edit. Resolve
   generic producer ownership before activating any cross-repository change.
2. **An encounter deliberately adopts a selected version.** Preview old/new
   mechanics and choose affected actors/copies. Preserve actor identity, turn,
   initiative, HP/temp HP, conditions and notes; any tracker reconciliation is a
   separate explicit choice. Other fights and the prior mechanics stay unchanged.
3. **The scene provides the entry.** Persist scene/encounter ownership through
   committed Plan and accepted Run boundaries. Open the linked encounter beside
   Plan or Play with the same shared component; preserve drafts and scene position.
   Plan prepares immutable template revisions; Play captures an exact selection and
   creates a distinct Run-owned encounter. No mutable-latest or global-selection fallback.
4. **Run and resume.** In ordinary Conks UI, strengthen an enemy, use that exact
   version, run several turns and state changes, navigate/reload/restart and resume
   the same scene/fight/mechanics. Repeat with Sheep without adventure-specific code.

Each item becomes a bounded serial implementation only after the current code,
contract and failure cases are critiqued and its exact write lease is activated.
Bugbot reviews every cumulative head; PRIME merges and settles on5202.

## Retained rehearsal checkpoints

- **Conks:** saved adventure source and corrected child retained; selected
  publication accepted41 changes/omitted15. Ordinary cited Plan/Play questions and
  exact passage reopening are witnessed. A minimal separate Plan and a Run with
  a saved note/table entry exist. This is not an encounter-ready adventure Plan;
  combat scene/roster/mechanics preparation is still required.
- **Sheep:** saved adventure source, selected publication, Plan revision11 and
  Run retained. One fight has source-verified Noke, three grouped Apes and Bear,
  exact saved mechanics, round2/current Noke and independent tracker state after
  restart. Conditional Bed Dragon is an asset, not automatically an opponent.
  Older printed stats transcribed into the current schema are not edition conversion.
- **Session29:** ordinary Elderwyld selector offers both Session29 Plans. Campaign2
  Session29 opened and reloaded at its own document identity on2026-10-22. External
  recap extraction was reviewable, not published; matching supplements were not
  selected. No recap is generated by closing a session.
- Entered table test values prove recording/resolution, not an observed physical
  roll. Prepared rosters, source packets and isolated tests do not close J1–J6.

### Adventure acceptance retained across this milestone

Both adventures must still prove the complete source-grounded preparation/play
journey, beyond the selected enemy-revision transition:

1. Retain the exact saved source, review supported knowledge and publish explicitly
   with useful named citations. Authored possibilities and GM secrets are not played facts.
2. Ask Buddy about people, places, motives, alternative routes and encounter triggers;
   verify source-backed answers and omissions against the adventure itself.
3. Prepare meaningful scene choices and linked NPCs, locations, tables and mechanics.
   Preserve branches, callbacks and conditional progression instead of flattening
   the adventure into an asserted history.
4. Follow different routes in Play, reach the appropriate real encounter and record
   combat/table outcomes in session notes and closing recollections. Resume the same
   story position after reload/restart. Recording an outcome never automatically
   publishes it as a World fact or manufactures an external recap.
5. Complete applicable J1–J6 twice, including real generation, next-turn knowledge
   retrieval and retained-state/restart proof; use the second adventure to check
   generality without special runtime paths. Isolated fixtures do not substitute.

## Remaining priorities and separately selected work

After the connected encounter milestone, finish the remaining acceptance below
through the same adventures. Original swamp/Edge grounding/image quality and
repeated timings remain a regression benchmark throughout. Do not invent new
arbitrary caps, extra judge calls or compatibility routes to pass a rehearsal.

Hosted v1, rules-graph experimentation, richer summon/status automation, semantic
maps and economics require separately selected bounded scope. Existing Rules lookup
remains useful with its admitted public SRD5.2.1 occupancy subset; it does not
establish full2024/travel-rule coverage.

## Remaining acceptance

- **Authoring and continuity:** representative prose/blocks/tables/media through
  Build, Plan and Play; human/Agent edits, Document/Cards position, drafts, autosave,
  reload/restart and conflict recovery. Direct focused Plan editing has delivered;
  structural card operations and dense-content acceptance have not.
- **Connected knowledge:** ordinary retrieval of published recap/authored sources,
  callbacks and relationships with exact named citations. Source availability in
  an isolated publication witness is not ordinary next-turn retrieval acceptance.
  Build Find after fresh publication was repaired by #1576 and rendered
  Find→View NPC proved. This is discovery acceptance, not next-turn Buddy retrieval.
- **Session-to-memory:** real external recap plus explicitly matching scene notes
  and closing recollections → discrepancy review → selected publication → ordinary
  cited next-session planning. Keep chronology and separate evidence authority.
- **Rules/assets/table tools:** cited 2024 travel rules, real async statblock
  generation/retrieval/editing, selected image association, connected Combat and
  recorded roll results. Current Rules corpus and Combat C0 do not close this.
- **Performance:** fresh/current-build measurements on the 8 GB target or an
  explicitly stated proxy; cold/warm load, repeated reads, latency and retained
  memory. Historical frontend assessment numbers are not current measurements.
- **Full local acceptance:** J1–J6 below, twice in a resettable environment without
  console/SQL/manual-ID repair, including fresh World and restart. No local demo
  acceptance is awarded. Hosted v1 has separate identity/deploy/backup gates.

## Scope and ownership

This roadmap owns the connected Buddy demo from source intake and preparation
through play, recap, and resume. Carry the current accepted behavior, unresolved
acceptance, and next action here. Use the owning surface contracts for implementation
and the exact implementation PRs for evidence. A connected milestone does not
authorize adjacent runtime, deployment, or provider changes.

Buddy owns the product, source UX, writing system, Plan/session state and Agent
orchestration. DungeonMind owns admitted knowledge and evidence; GenerationEngine
owns inference execution. SERVER/platform owns hosted identity/access/deployment.
Cross-repository decisions stay in DungeonOverMind. Fresh source admission,
semantic interpretation, map authoring and hosting use explicit owner contracts;
no product work may infer a missing contract from a fixture or legacy fallback.

The Mirathorn source → reviewed publication → ordinary cited answer → restart
journey remains useful acceptance material, not an instruction to rerun old
migration/adoption work. The Stacey continuity catch remains a separate isolated
synthetic acceptance scenario; do not modify canonical campaign identities to
make it pass. The campaign and game notes remain private.

## Durable journey acceptance

The original J1–J6 criteria below remain the broader local product bar. Their
presence does not reactivate their historical dispatches or mark them complete.

## DEMO-J1 — start a World and prepare

**Acceptance:** Create/select a new World and open a coherent editable blank
World-scoped Plan through ordinary controls before importing a corpus. Author
material or import the bounded parsed Markdown using the normal source/document
flow; preserve exact document/source identity and round-trip. No campaign,
recap, initialized graph or special Of Conks import path is a prerequisite for
the blank Plan. Inspect accepted objects/source relationships when knowledge
has been explicitly confirmed under J3; an editable document alone is not
published knowledge.

**Inherited evidence:** CON-READY CR-U1–U5/U11; source ingress and durable
application-state foundations. Their presence is not proof that arbitrary
adventure Markdown becomes usable preparation without intervention.

**Likely owner:** DEMO Document/Agent plus Knowledge consumer.

**Verify before dispatch:** lossless Markdown/component round-trip; document and
source identity; supported ingestion authority; required source admission and
new-space initialization. If the chosen vNext demo cannot admit this corpus,
delegate the missing contract rather than borrowing an incompatible legacy read path.
The World-container create contract allocates identity/source root, not a graph
head; no source-admission or native-initialization capability is inferred from it.

## DEMO-J2 — collaborate on the surface

**Acceptance:** Across multiple turns, the agent authors and revises prose and
registered Markdown components in the selected Plan. The GM edits too. Save,
reload and route changes preserve the document; concurrent edits do not silently
overwrite each other. The agent retains the agreed planning context.

**Inherited evidence:** MarkdownCanvasSession, AgentRuntime, A5/A6/A7, CR-U12,
AUTHORING-ARTIFACT. Preserve current authoring and command arbitration rather than
building another editor or treating chat text as a completed document edit.

**Likely owner:** DEMO Document/Agent.

**Boundary:** ordinary reversible document edits can be immediate/undoable under
accepted policy; graph publication is a separate governed action. Unknown
component payloads cannot become executable code or silently vanish on save.

## DEMO-J3 — create knowledge and use it next turn

Fresh wholly synthetic World witness: blank Plan before corpus; saved Build source
revision2 admitted via visible retry; extraction review deferred three unsupported
candidates; seven selected changes explicitly initialized the graph. A separate
fact-free Plan/new conversation retrieved named source evidence in5.96s and4.94s
after restart. Exact native node/revision and reviewed relationship inspected.
This proves first-world publication/retrieval, not manual highlight authoring.
Architecture identified the missing Build adapter and canonical-versus-run-pinned
span verification join; track the prerequisite correction in its owning PR.

**Acceptance:** Highlight source content, create a node and an edge through the
accepted preparation/confirmation path, inspect their exact durable identities,
then ask the agent a factual question requiring the new node. Normal retrieval
must find it under the same scope/authority; a creation-payload echo is insufficient.
Reopen after restart.

**Current evidence boundary:** selected-World ingestion, review, publication and
ordinary source-backed conversation have advanced substantially beyond the old
#787/#790 bootstrap. Do not revive that historical implementation sequence.
The exact highlight → create node/edge → confirm → ordinary next-turn retrieval
journey, fresh-World admission and the full corpus gate still need their own
current end-to-end evidence before J3 is accepted. Existing-source publication
and revision-pinned session-note context are distinct capabilities. Session
reflections are not automatically published World facts.

**Inherited evidence:** PLAY-1 #773 and accepted isolated persistent PLAY-2
#779; PLAY-3 is not dispatched; V6.2 adapter; WorldKeeper #7/#8; CR-U4–U7.
These proofs do not close the connected DEMO-J3 journey.

**Likely owner:** DEMO Knowledge consumer; external repairs to MIND/WORLDKEEPER.

**Boundary:** profile pin, evidence admission, source identity and immutable child
read-back remain exact. Do not infer occurrence/mention binding from evidence
support. If text highlighting requires an unsupported binding capability, record
and delegate that gap; do not mask it with UI-only state. No silent V2→V3 migration.

## DEMO-J4 — design and generate a usable asset

**Acceptance:** Discuss/debate a creature across turns, settle a brief, launch
real async generation, keep working and navigate away, then find the completed
statblock. Review it, unlock/edit through its proper working-copy lifecycle,
save it, and reference the selected version from Plan. Generate image candidates,
select one, and reopen the association. The resulting object is available through
the agreed graph/product lookup path.

**Inherited evidence:** SBW foundations, Threat publication/hydration/projection,
REVISE-UX, HERMES-LIVENESS and cross-surface demo requirements. Rehearse existing
behavior before activating a large revision or media program.

**Likely owner:** DEMO Assets/Generation; producer/assets dependencies to SERVER;
generic execution gaps to ARCHITECTURE.

**Boundary:** generated candidate ≠ accepted mechanics ≠ editable working copy.
Editing accepted mechanics yields the governed successor behavior required by the
domain; never modify an immutable revision in place. Keep ongoing Run references
stable unless explicitly adopted. Reuse existing jobs/assets contracts; missing
durability is an explicit gap. Prepared assets may support a presentation only
when labeled prepared and do not count as real-generation acceptance.

## DEMO-J5 — turn preparation into a playable instrument

**Acceptance:** Start a Run from the prepared document/version. Quickly move among
the plan, choices, readable NPC/statblock projections, combat and roll tables.
Return from inspection without losing the current scene or current work. The
same component family can be exercised in the UI workshop and in the real surface
through accepted controllers.

**Inherited evidence:** BF/Playable foundations, exact mechanics projection,
current-moment context, CR-U8/U10/U13/U15/U16 and compact Combat Tracker interaction.

**Likely owner:** DEMO Run/Tools; presentation variants may proceed in isolation
once the view-model/action contract is agreed.

**Boundary:** document content/identity survives Plan→Play. Runtime choices,
initiative and HP belong to the Run. A full PC character-builder, universal rules
evaluator, pagination convergence or spatial workspace is not a prerequisite.

For the assigned Plan-to-Run transition, start only from a clean, saved World
Plan bound to its exact committed WorkRevision ID, `revision_n`, and digest.
Dirty or stale Plan state blocks Start. Reopening an existing Run after its Plan
is edited or discarded must load the originally pinned historical revision
without rebasing the Run or copying the Plan.

## DEMO-J6 — act, record and resume

**Acceptance:** Record a choice, modify combat HP, enter a physical roll, resolve
the selected table entry and record the outcome. Navigate, reload, restart and
resume the same Run with the same outcomes and selected content. No implicit
reroll when reopening a table.

**Inherited evidence:** APP-STATE durability, current Run identity and relevant
roll/combat code. Table parsing alone does not prove durable recorded results.

**Likely owner:** DEMO Run/Tools.

**Boundary:** preserve table identity/version, submitted roll and resolved result;
define unsupported/out-of-range input visibly. No need for Rules/Jev reasoning
to resolve an explicit table. Do not mutate canonical mechanics to record HP.

## Final acceptance

Perform J1→J6 twice from a resettable environment without console/SQL/manual-ID
repair, including real generation, graph read-after-write and restart/resume.
Each journey begins with the first-customer World/blank-Plan path above; fresh
World identities may provide isolated rehearsal state under the existing fixed
DB URLs, without deleting old Worlds or requiring a corpus before Plan is usable.
Use production code and declared exact dependency versions. Record meaningful
limitations and failures. The operator then accepts legibility, coherence and
usefulness; technical test success does not self-award that judgment.

The evidence bundle contains corpus identity, repository/dependency pins, minimal
setup/reset instructions, durable-data location, recovery instructions, recorded
journey results and owner-routed residuals. Prefer existing scripts and reports;
avoid creating a new platform to run one rehearsal.

Label the first accepted outcome **LOCAL DEMO ACCEPTED**. SERVER's
hosted gate additionally proves login, world authorization, remote storage,
logout/login and deployed-service restart. Hosting consumes the same product
journey, rather than redefining or reimplementing it.
