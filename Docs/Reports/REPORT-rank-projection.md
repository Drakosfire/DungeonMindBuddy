# Rank projection

[RulesEngine 107](https://github.com/Drakosfire/RulesEngine/pull/107)
admits the exact [rank program](https://github.com/Drakosfire/RulesIngestion/pull/430).
The [full replay](https://github.com/Drakosfire/RulesIngestion/pull/433)
covers distinct source ranks and total progression. To reproduce the
file, run the two registered seeds and copy the unmodified program.json
to apps/live_control_server/services/attack_bundle/progression.json.
Preserve its exact bytes. Test with BUDDY_ATTACK_WORKER pointing at the
matching controls binary. A changed file at this path prevents startup.

This work includes material from the System Reference Document 5.2.1
(“SRD 5.2.1”) by Wizards of the Coast LLC, available at
https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed under the Creative
Commons Attribution 4.0 International License, available at
https://creativecommons.org/licenses/by/4.0/legalcode.

The advancement tables were converted to data. Absent values are null.
A rank alone grants no capability.

## Comparing a saved revision

Players and the Combat pin read the same authorized roster. Each
revision keeps its own class ranks and total. The optional response
adds only the total and the worker's comparison bonus. It does not
change the printed sheet, digest, accepted reading, offers or resources.
Reuse only successful public rank lookups in the immutable process.
Recheck access and binding even on a cache hit. Skip the comparison
for ambiguous, missing or unsupported ranks. Stop querying on a worker
outage for the rest of that read and retry on the next read.

Open Ability scores. A matching printed bonus stays compact with an SRD
level title. A missing value shows the SRD source. A disagreement shows
both values. In the local Chromium fixture with a four plus two split,
the discrepancy fit one line at 1150 and 340 CSS pixels and the missing
value fit at 360. Dark ink remained legible on the sheet background.
No extra request, panel or interactive control. These are component
checks. Roster history, access changes, unsupported inputs, read failures
and the installed worker are covered separately in test_rank_release.py.

## Production

[Worker and program](https://github.com/Drakosfire/DungeonMindBuddy/pull/10205),
[shared sheet](https://github.com/Drakosfire/DungeonMindBuddy/pull/10206)
and [serving port](https://github.com/Drakosfire/DungeonMindBuddy/pull/10207)
were reviewed and merged in order.
[Run 52700724413](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52700724413)
activated d95d41046d5ea22def8b4d1a9dc03b2425847a8a over 33ebfe5477c3.
The live image ID was
`sha256:5930f65fc75fa2ae5b0985833cfc04743dd11651da40ec4ec53c73e2cfa425be`.
Readiness returned 200 and anonymous current-user returned 401.

In signed-in [Combat](https://buddy.dungeonmind.net/combat?world=elderwyld#sheet-timing)
use the existing **[TEST] Level 1 · Automatic binding** encounter,
revision 16. After preload, open each of the twelve sheet icons in
initiative order. All twelve rendered +2 with the SRD 5.2.1 level 1 title.
The timing display reported 19, 16, 16, 16, 15, 15, 17, 15, 16, 17, 17,
15 ms with zero later changes at sampling. This measures a warm paint
opportunity only. A first exact-text selector missed the nested value.
The rendered heading and source title established the selected revision.

In [Players](https://buddy.dungeonmind.net/players?world=elderwyld),
Rowan v1 matched Combat. Caelynn v2 showed +3 for level 6. Arc Test
Wizard v1 showed Sheet +3 · SRD +6 at level 17. No sheet, encounter,
inventory or resource was edited. Missing values were verified locally.
This slice adds no new completed spell, feature or legal build.

For both branches run test_rank_release.py with the pinned worker,
test_combat_attacks.py and the CI classification check (19 cases).
The first hosted inventory check exposed a missing classification.
The two test_players_owner_routes cases passed with disposable App
storage after replacing a dictionary stub with an actual revision.
The serving branch predates the App database launcher. In a separate
checkout use only run and scripts/{ci_app_database,ci_contract,dev_app_database}.py
from 9f123f80272b for that harness. Both databases were removed.
PlayersPage, combatSheetRead and importSheet passed 59 UI tests in
each isolated UI tree. Both typechecks passed. Earlier-component
agreement cannot establish multiclass entry at a past level.

## Prospective score checks

[RulesEngine 108](https://github.com/Drakosfire/RulesEngine/pull/108)
and [the entry replay](https://github.com/Drakosfire/RulesIngestion/pull/438)
supersede the coordinate-only release above. Use the unmodified
[entry compiler output](https://github.com/Drakosfire/RulesIngestion/pull/436)
for progression.json. Verify its hash and run tests/test_rank_release.py
with the matching worker. The 786,048 judgments cover every nonempty
proper subset and each omitted class at the five score boundaries.

Expand Ability scores, then Multiclass requirements. The first line
lists the candidates meeting the combined check. Rows explain each
class's individual requirement. A low current class score can rule out
every new choice even when its own row says Met. Incomplete observations
remain unknown where the worker cannot decide. The saved revision
provides scores for this comparison only. No character history or
actions change. Whole entry results stay out of the process cache.
The roster supplies them alongside the public bonus without another
browser fetch. No score, no open track, a cap or a rejected response
leaves the existing view intact.

In the local Chromium fixture the two current classes appeared first.
The twelve rows fit a 303 px column at 340 px viewport width and a
464 px column at 1150 px. The list of matches wraps, the missing
Intelligence score stays legible and closing the disclosure reclaims
the list space.

## Live entry checks

[Shared sheet](https://github.com/Drakosfire/DungeonMindBuddy/pull/10210)
and [serving port](https://github.com/Drakosfire/DungeonMindBuddy/pull/10212)
passed independent review. The serving branch moved during checks.
Rebased onto 11b77953, verified the nine files against main and
repeated review and the affected checks. [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52705965267)
reported 55fe461974691ed91158a5934da528423345a7f4 live and ready.

In Elderwyld open [Combat with sheet timing](https://buddy.dungeonmind.net/combat?world=elderwyld#sheet-timing)
and select **[TEST] Level 1 · Automatic binding** revision 16.
Open the twelve sheets in order, expanding Multiclass requirements
each time. The heading, current class and new list followed the
selected row. The first open displayed 28 ms and the other eleven
14–18 ms. Each showed zero later changes when sampled. This is a
warm read of the encounter, not a measure of cold load latency.
Players showed the same result for the saved Fighter revision 1.
Both listed Barbarian and Rogue and showed the Fighter alternative
as met. Unmet current requirements and partially missing observations
were verified in isolated worker and UI tests. No live mutations.
The check remains advisory.

## Slot capacity

[Worker 109](https://github.com/Drakosfire/RulesEngine/pull/109) admits
the exact [capacity program](https://github.com/Drakosfire/RulesIngestion/pull/441).
Place that program.json in the same progression.json path. Run the
[capacity replay](https://github.com/Drakosfire/RulesIngestion/pull/442)
and tests/test_rank_release.py with its matching worker. The two prior
payloads still return the same answers. [The catalog](https://github.com/Drakosfire/RulesIngestion/pull/443)
records capacity evidence separately from execution.

The roster caches only public schedules keyed by ranks and total.
Each revision carries the resulting comparison to the existing Spells
section. Blank recorded spellcasting can still show capacity. No
payment, offer, permission, sheet revision or current balance changes.
A missing or malformed response leaves the existing sheet intact.

At 340 CSS pixels a sample live balance of 1/4 stayed in the header.
Ordinary L1 × 4, L2 × 3 and L3 × 2 occupied one line with the independent
Warlock L1 × 2 below. At 360 pixels the unresolved rounding text
wrapped without obscuring the separate schedule. At 1150 pixels both
capacity lines stayed together above the spell list. Changing from
the temporary sheet to a saved reading needs no extra capacity fetch.

## Live capacity checks

[Main #10215](https://github.com/Drakosfire/DungeonMindBuddy/pull/10215)
and [serving #10218](https://github.com/Drakosfire/DungeonMindBuddy/pull/10218)
reached production at c443aec75f4a in [52710557682](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52710557682).
The live readiness probe returned 200. Independent reviews cleared
020d10cfaa82 and 85662c330a8a. The Magic shortcut now distinguishes
a capacity-only panel from a populated list while the reading settles.

Use Combat with #sheet-timing and the binding test encounter at
revision 16. Open the twelve sheets in order and repeat. Seven
displayed two first-tier slots, one displayed one independent slot
and four had no slot line. The initial pass measured 15–20 ms with
one later change each on the Paladin and Wizard. The repeated pass
measured 15–18 ms with zero changes at sampling. The counter alone
cannot attribute individual changes to a component. Players matched
the Wizard and Warlock. A level-six Sorcerer showed 4, 3 and 3.
No encounter or resource edits. No live multiclass claim.

Two existing recovery tests also failed on unmodified main. The
server omits empty change history. [#10216](https://github.com/Drakosfire/DungeonMindBuddy/pull/10216)
aligned the generated validator while retaining checks on present
receipts. The serving line lacked that field. The combined main
tree passed 105 focused UI tests and type checking. Serving passed
79 UI, 25 backend and two isolated database checks.

## Class choices

Open a saved sheet in Players or Combat. Under Spells, expand a class
then a level. Inspecting a name opens its reference. Only the original
sheet rows can carry an action. A book requirement does not establish
ownership. A class limit does not tell us what has been prepared.
Additional grants, replacements and acquisition history need separate
proof. Unknown or malformed responses leave the existing sheet intact.

[Gold](https://github.com/Drakosfire/RulesIngestion/pull/446),
[worker comparison](https://github.com/Drakosfire/RulesIngestion/pull/447),
[catalog](https://github.com/Drakosfire/RulesIngestion/pull/448)
and [RulesEngine](https://github.com/Drakosfire/RulesEngine/pull/110)
agree on 54,240 decisions for 339 spells across eight sources and
twenty ranks. Seven source pairs have unresolved evidence, affecting
140 decisions. Keep those visible apart from ordinary options. The
other four classes have no ordinary list. No new spell execution claim.

Pin the release worker with progression.json
`fcc1bd36809a1579315d2f8f79c694d5cf92215027607f676ec0ce109725bc14`.
Run tests/test_rank_release.py with BUDDY_ATTACK_WORKER set to the
built attacks binary. For Ranger 4 and Sorcerer 3 verify ceilings
one and two even though the shared pool reaches three. Check the
book requirement on Wizard 1 and independent Warlock capacity.
The comparison uses only the rank vector. Retain the printed spells
and actual balances. Run PlayersPage, combatSheetRead, importSheet
and SummonAction with the UI type checks. Main passed 29 backend
checks, two isolated route tests and 81 UI tests. Inspected mixed
capacity, source differences and nested lists at 340, 360 and
1,150 pixels with synthetic input. No horizontal overflow observed.

## Live class choices

[Main #10222](https://github.com/Drakosfire/DungeonMindBuddy/pull/10222)
and [serving #10223](https://github.com/Drakosfire/DungeonMindBuddy/pull/10223)
shipped in [52716157667](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52716157667).
The live revision was 3ec0ed063a28 and readiness returned 200.
Independent review found an omitted owner could be cached and
inspection lacked a source edition. The fix retries incomplete
responses and cites the SRD on these options. Re-review cleared
0c9e9c41ae82 and the updated serving port c2ac1fc199d1.
The serving checks passed 28 backend, two database and 81 UI
tests plus type checks.

Repeat with #sheet-timing on the automatic binding test encounter
at revision 16. Open all twelve sheets in initiative order twice.
Seven shared casters and one independent caster showed their own
lists at tier one. The four other classes had no ordinary list.
The first pass measured 14–21 ms and the second 13–17 ms, with
zero later changes at sampling on either pass. This measures warm
selection, excluding initial roster download.

In Players and Combat, the Wizard test revision showed base limits
of three cantrips and four prepared spells, with 15 cantrip options
and 30 leveled options requiring the book. A school discrepancy
and a missing row stayed separate. In Players, Alarm opened the
SRD 5.2.1 citation on page 107 with no Cast control. A level-six
Sorcerer showed five cantrips and ten prepared as base limits, with
21, 24 and 21 ordinary choices at levels one through three. No
live mutations, multiclass verification or preparation claims.

## Ordinary replacements

Expand a class in Spells on a saved sheet. The line below the
limits describes a general rule. It does not report an event.
A Ranger can swap one prepared spell after a Long Rest. A Wizard
can swap any number after a Long Rest, subject to the book.
A Sorcerer can swap one when gaining a Sorcerer level. Even when
all three share slots, the source clock and counts remain local.

[Gold evidence](https://github.com/Drakosfire/RulesIngestion/pull/450)
joins each class rule with the printed summary. [RulesEngine #111](https://github.com/Drakosfire/RulesEngine/pull/111)
consumes the new policy in progression.json
`09a667bc28dc0e5716e0e1ffe775b3d13e46bfdfabe1ed1e054e6c9a328cd166`.
[Process replay](https://github.com/Drakosfire/RulesIngestion/pull/452)
covered 312 change windows, eight starting lists and 11,188 leveled
option coordinates in proposed sets. Growth does not count as removal.

Buddy reads only the public policy. The worker can compare a proposed
pair but the sheet has no complete owned roster or acquisition ledger.
No rest inference, character mutation, cantrip changes or extra grants.
Missing policy leaves options and balances alone. Re-run the prior
rank suite and UI checks with the new worker. Main passed 34 backend,
two isolated database and 81 UI checks plus typecheck. A synthetic
switch at 340 px and wide Player view both fit the new text.

## Live replacement windows

[Main #10226](https://github.com/Drakosfire/DungeonMindBuddy/pull/10226)
and [serving #10228](https://github.com/Drakosfire/DungeonMindBuddy/pull/10228)
shipped as cb4f4d850881 over 7b8859a2227a in [run 52720198707](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52720198707).
The first signed-in visit failed to fetch the Combat module. Reload
recovered. Cause unknown. Exclude this cold load from warm timings.

In the isolated automatic binding encounter, open all twelve sheets
twice with the sheet timing fragment. All 24 readings reported
13–26 ms with zero later changes when sampled. Inspect the class
under Spells in both Combat and Players. Both showed one replacement
on advancement for three sources, one after a Long Rest for two and
any number after a Long Rest for three. Four sheets showed no policy.
Caelynn at level six showed the Sorcerer rule through spell level
three in Players. Read only. No roster, encounter or resource edits.

## Class progression

[Compiler](https://github.com/Drakosfire/RulesIngestion/pull/455)
and [worker replay](https://github.com/Drakosfire/RulesIngestion/pull/456)
matched 240 local coordinates and 25,080 ordered pairs. [RulesEngine #112](https://github.com/Drakosfire/RulesEngine/pull/112)
admits progression.json
`6de76a40e5d988ea7aef13138a6fb482c03b38fdd6243ed8b55257d598808cd4`.

Expand Class progression between Ability scores and Saving throws & skills. Compare by class
level. An entry may repeat at a later level. A printed heading is
insufficient to establish every benefit behind it. The worker accepts
explicit subclass observations but these snapshots have no structured
choice field. Send an empty observation list even for a source with
only one printed option. This leaves subclass features out of the
comparison. It does not invalidate features on the sheet.

The shared view uses the saved class ranks and the existing batch
response. Cache immutable answers by rank vector, copy the answer
per view and exclude actor identifiers, attachments and balances.
Never use this display to authorize an action. Failed schedule
validation must leave the rest of the snapshot usable. Exercise
test_rank_release.py with BUDDY_ATTACK_WORKER, the Players owner
database checks, PlayersPage tests in both modes and typecheck.
Repeat the isolated twelve-class check and inspect a higher class
rank without changing the encounter or sheets.

## Live class progression

[Main #10233](https://github.com/Drakosfire/DungeonMindBuddy/pull/10233)
and [serving #10234](https://github.com/Drakosfire/DungeonMindBuddy/pull/10234)
shipped as ed590e7101bf over 0ee85338555d in [run 52724267309](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52724267309).
Both the served revision and readiness check matched. The first
Combat load succeeded this time.

In the signed-in automatic binding encounter, the twelve class entries
matched between two Combat passes and the corresponding Players
sheets. All 24 Combat samples reported 15–19 ms and no later changes
at observation. The level-six Sorcerer in Players showed the class
choice milestone at three, the base features through five and a
missing-choice explanation. No inferred subclass or invented
sixth-level benefit. No edits or resource use.

## Earned Hit Dice and fixed base HP

[RulesIngestion #459](https://github.com/Drakosfire/RulesIngestion/pull/459)
and [worker proof #460](https://github.com/Drakosfire/RulesIngestion/pull/460)
use [RulesEngine #113](https://github.com/Drakosfire/RulesEngine/pull/113).
The host passes the normalized ranks and current Constitution, with
a starting source only for single-class snapshots. Display order
does not establish starting class. A level in each of Fighter and
Wizard earns one die of each size in either order. At Constitution
14 the order changes the fixed base between 18 and 16.

Show the comparison inside Class progression in both hosts. Unknown
order, score or a low ambiguous gain leaves only the earned dice.
This does not reconstruct historical rolls, add species or subclass
bonuses, change HP, grant a rest or establish unspent dice. The
comparison is read per revision. No character score cache. A previous
worker or missing port may omit it without affecting the sheet.
Check test_rank_release.py against the installed worker, the Players
owner route, both sheet modes and typecheck. Compare all twelve
binding sheets and a higher rank on the deployed revision.

## Live growth checks

[Main #10240](https://github.com/Drakosfire/DungeonMindBuddy/pull/10240)
and [serving #10242](https://github.com/Drakosfire/DungeonMindBuddy/pull/10242)
shipped as 58198ddd4719 over c37de79bccb1 in [run 52728531537](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52728531537).
Readiness returned 200. Both Combat passes in the isolated binding
encounter matched Players for all twelve classes. Twenty-four opens
reported 15–21 ms with zero subsequent changes at observation.
The level-six Sorcerer showed 6d6 earned and 44 fixed base HP.
No encounter or character edits. No spending or recovery tested.

A review caught an unrelated spell lookup failure hiding the dice.
Refusing slot, selection or replacement data now preserves growth.
The worker regression uses a first-level Wizard with Constitution 14
and expects 1d6 and 8 in each case.

## Goal · Explicit choices on a sheet revision

1. Reuse [the domain replay](https://github.com/Drakosfire/RulesIngestion/pull/463)
   and the unchanged compiled program. Load only options eligible at
   each class rank. Keep duplicate positions when the anchors differ.
2. Read optional starting source and subclass observations on the
   immutable sheet. Unchanged records must serialize identically.
   Release this reader with writes disabled so rollback remains safe.
3. Expose optional choices during Players review. Bind the menu to
   the current ranks. Never seed the first class from ordering or pick
   a singleton subclass. Validate observations through the worker
   before reserving an operation or creating a PC.
4. Check that a correction produces a distinct revision, the old one
   retains its features and HP comparison, an exact retry does not
   create another revision and mismatched retries fail. Verify the
   shared view in both hosts. Preserve balance and acquisition holds.

## Reader rollout

The [existing schedule](https://github.com/Drakosfire/RulesIngestion/pull/464)
is sufficient for eligibility. [RulesEngine #114](https://github.com/Drakosfire/RulesEngine/pull/114)
adds the request for labels. The compiled program stays at 31a43165ff56.
The source order and selected keys are observations of this revision.
An omitted observation emits no new JSON key, preserving earlier
request digests. Reject writes of populated keys until the rollback
image understands them. A reader deployment alone does not enable
the editor.

Previously, strictly increasing table positions discarded valid
responses. Every eligible singleton here shares a table position.
Use owner, local level, index and distinct anchor. A later repeated
anchor must retain its owner and title. Options from another source
cannot authorize a feature. Only public schedules and menus are cached.
Read the selected occurrences separately for each revision.

Run the rank release suite with the installed worker, private revision
lineage and Players owner tests, both sheet modes and typecheck. Keep
the saved observation gate until the reader has been verified live.

## Saving a starting class and subclass

On a leveled sheet, open Class choices during review. For a split
character, choose the class taken first only if known. Check an
eligible subclass only if selected. A single published option does
not establish that the player chose it. A correction creates a new
revision. Existing pins and the original PDF retain their identity.

The private menu reads only the proposed class string and level after
World binding and ownership checks. Reopen it after editing ranks.
Changes invalidate the outstanding request. A mismatched choice
requires a correction or explicit clear. Switching to a sheet without
levels clears the choices on save. The server rechecks the worker
domains for populated observations even when the menu was never
opened. A missing worker holds that write. Older sheets with no
observations still work. No new power or resource is granted here.

Deploy the reader before the editor. The editor's rollback image
must read both revision shapes. Test with the installed attacks
worker on PATH for isolated app-db tests. In addition to
test_players_owner_routes and test_private_revision_lineage, run
test_class_choice_revisions. Check the revision number on retry,
reject changed observations under the same operation ID, and reread
the original revision with the starting class still unknown. Validate
both the hosted route policy and private handler. Registering just a
handler leaves the menu inaccessible in hosted mode.

## Live class choices

Reader #10246 and #10247 shipped in [52731378395](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52731378395).
Both surfaces matched for all twelve test sheets. Combat reported
15–20 ms and zero later changes at sampling. The level-six Sorcerer
had 6d6, 44 base HP and an unresolved subclass.

Editor #10248 and #10250 published in [52733753580](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52733753580).
The connection timed out before staging. The host still ran the
healthy reader matching its live receipt and lacked the candidate
image. The protected receipt file was inaccessible to the operator.
[52734472016](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52734472016)
activated the same digest without rebuilding. Staged and live image
IDs matched. Ready 200, signed-out 401. Retain the reader as rollback.

In Players, Edit sheet offered Draconic Sorcery unselected on the
sixth-level Sorcerer. A disposable Fighter at level one had no
eligible branch. Changing its draft to Fighter 3 / Wizard 3 gave an
unknown starting class, both classes as options, and independent
Champion and Evoker checkboxes. Choosing Wizard and both branches
changed the draft difference count from two to five. Clear restored
two. Discarding left revision one untouched. Real persistence was
tested in isolated Postgres with the worker, including replays.

All twelve Combat sheets showed progression in 14–20 ms. Two of
those samples recorded one later change each. The opt-in probe
counts visible text, control geometry and disabled-state changes.
It cannot identify which one changed. Do not claim zero staged
changes for the editor run. Repeat on warm switches.

Review found that a cached menu could let a starting-only choice
through during a worker outage. Always validate a fresh schedule
before reservation. A first rejection leaves the draft editable.
If an earlier attempt had an uncertain outcome, retain the identical
request even if a subsequent validation fails.

## Class saving throws

Use [the compiled terms](https://github.com/Drakosfire/RulesIngestion/pull/466)
with [RulesEngine #115](https://github.com/Drakosfire/RulesEngine/pull/115)
and [the previous host replay](https://github.com/Drakosfire/RulesIngestion/pull/468).
The program and worker must move together. This is the class contribution
at this revision's current scores. Other sources can legitimately change
a save. Do not spend resources, turn the class value into an effective
combat modifier, or replace a sheet observation.

Under Saving throws & skills, show a shared value once. If the two
differ, label the sheet and class values separately. A missing score
keeps the contributing class names. A missing first class on a split
shows only recorded saves. Keep independently verified saves even if
the growth comparison fails. Use the existing roster projection. No
new request on switching, expanding a section or viewing a prior pin.

Run the rank release tests with the installed worker, including both
class orders, an overlapping passive benefit, a missing score, malformed
responses and absent growth. Run both CharacterSheet contexts in
PlayersPage.test.tsx and typecheck. Check deployed pairs and repeat warm
Combat switches before closing the rollout.

## Live class saves

[Main #10253](https://github.com/Drakosfire/DungeonMindBuddy/pull/10253)
and [serving #10254](https://github.com/Drakosfire/DungeonMindBuddy/pull/10254)
shipped together in [run 52738066182](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52738066182).
The live receipt matched 6ec05e62e95f and readiness returned 200.

Open the twelve-class binding encounter in Combat with
`#sheet-timing`. Open each sheet in initiative order twice without
interacting with the sheet. First open took 21 ms and showed one
later change at sampling. The other eleven took 14–17 ms. Repeat
switches took 15–17 ms, all with zero later changes at sampling.
The timing tool counts content, geometry and enabled-state changes.
The first change remains unattributed.

Expand Saving throws & skills and compare the equivalent roster
entry in Players. The trained pairs, class names and all 72 displayed
values agreed. A separate level-six Sorcerer showed +6 for Constitution
and Charisma in Players. No new revision, resource or combat mutation.
This checks the contribution display. Conditional bonuses, optional
rerolls and the actual save outcome are separate.

## Class resource limits

Use [the existing progression port](https://github.com/Drakosfire/RulesEngine/pull/116)
and [the measured resource columns](https://github.com/Drakosfire/RulesIngestion/pull/473).
The executable and program pin must move together. Keep the previous
image available. This read introduces no stored format change.

In Players and Combat, expand Class progression. Show the maximum
below its class name, inside the existing disclosure. Two sources with
the same heading remain separate. The earlier ranks show no maximum
until the underlying class rule applies. The source keys survive on
the revision-bound response. No browser fetch on expansion or switch.

Check the installed worker with test_rank_release.py. Include a mixed
Cleric and Paladin and an earlier revision, a Fighter and Barbarian,
a malformed limit and a repeated read after mutating the view. Exercise
both sheet contexts in PlayersPage.test.tsx. Check the test roster on
the deployed reader and measure warm switches. Remaining uses, action
authority and rest decisions continue through their own paths.

## Live resource limits

[Main #10258](https://github.com/Drakosfire/DungeonMindBuddy/pull/10258)
and [serving #10259](https://github.com/Drakosfire/DungeonMindBuddy/pull/10259)
shipped in [run 52741366435](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52741366435).
The live receipt matched 53db9019154e and readiness returned 200.

In the twelve-class binding encounter, open each sheet twice in
initiative order with `#sheet-timing` before interacting with it.
First open took 18 ms with two later changes at sampling. Second
took 14 ms with one change. The other ten took 14–17 ms without
later changes. Repeat switches took 16–17 ms with zero later changes.
Check what changes during initial load separately.

Expand Class progression on each and compare the same character in
Players. All twelve sections agreed. Second Wind, Rages and Favored
Enemy each showed Max 2. The other nine showed no maximum. Two
level-six Players records showed Second Wind Max 3 and Sorcery Points
Max 6. The resource line fit the side panel and a 390 px Players
viewport. Explanatory notes were faint against parchment. Keep
contrast and switching issues open. No changes to characters,
resource balances or encounters.

## Ranked funding

[Terms](https://github.com/Drakosfire/RulesIngestion/pull/476),
[quantity proof](https://github.com/Drakosfire/RulesIngestion/pull/478),
[grant dependencies](https://github.com/Drakosfire/RulesIngestion/pull/481)
and [eligibility proof](https://github.com/Drakosfire/RulesIngestion/pull/483)
travel with [the payment worker](https://github.com/Drakosfire/RulesEngine/pull/117)
and [the grant check](https://github.com/Drakosfire/RulesEngine/pull/118).
Roll back the whole image together. No migration.

A resource limit and a complete activation have different boundaries.
Tactical Mind shares a pool with Second Wind. Tactical Shift adds a
movement option on use, so healing alone would lose a consequence from
Fighter 5. Keep that activation unavailable there. A separate origin
grant can still qualify. Six other funding sources retain first-rank
scope. These checks require an accepted reading on the pinned revision.
They do not certify character legality.

Use the installed worker with test_funding.py, test_rank_release.py
and test_item_actions.py. The 107 checks include a Wizard 10 / Fighter 4
with an Orc origin. Three uses and +4 to healing come from Fighter.
Five uses and 5 temporary HP come from total level. Keeping these numbers
different catches a swapped basis. A stale quote cannot spend and a
balance above a revised limit requires a new observation or full
recovery. Preserve the stored receipt. Unknown classes and a failed
optional worker read keep inventory and ordinary turn controls available.
Revalidate before every write.

Use a disposable App database and put the installed worker on PATH as
`buddy-attacks`. The isolated runner strips the worker variable.
Run `./run app-db test tests/application_state/test_funding_postgres.py::test_persistent_recovery`.
Both cases exercised recovery, spending in a second encounter,
refusal of an older Undo and restoration of the last spend.

## Live ranked funding

[Main #10263](https://github.com/Drakosfire/DungeonMindBuddy/pull/10263)
and [serving #10264](https://github.com/Drakosfire/DungeonMindBuddy/pull/10264)
match on all seven files. [Publish](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52748029316)
built the image. SSH timed out before staging. The host still served
the healthy prior image and had no candidate image. The
[activation retry](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52748835152)
used the identical registry digest. Live revision 5db845a75c66
and readiness 200 confirmed.

Signed-in check on the twelve-character binding encounter at revision
16, with no edits. After preparing the encounter, two passes of twelve
Combat switches returned 15–21 ms and 15–17 ms with zero later
changes on either pass. This does not rule out cold preparation
changes. Rowan showed Second Wind healing 1d10 + 1 and Kes showed
Adrenaline Rush for Dash and 2 temporary HP. Players showed the same
benefits. A level-six Fighter showed the progression and Tactical
Shift without the healing-only activation. Only the isolated tests
establish the higher-rank spend and boundary on accepted inputs.

## Live starting scores

Players → level-one character → Edit sheet → Build starting scores.
Choose the method, assign the values or observed dice, then choose
the background increases. Apply fills the draft. Saving a revision
remains explicit. A later manual edit to a score, background or level
removes the calculation witness. The accepted reading is independent.
Combat reads the referenced revision without a separate editor.

[Gold replay](https://github.com/Drakosfire/RulesIngestion/pull/487)
and [ordered dice](https://github.com/Drakosfire/RulesEngine/pull/120)
matched the existing comparison byte for byte. Reuse the same worker
calculation to derive totals from observations and validate the
ordered assignment again on save. The earlier worker checked a
multiset, which alone cannot verify which dice went to each ability.

Main #10268 and serving #10269 put the compatible reader in place
before writes. Run 52751400726 activated 2694404f8748. Initial Combat
pass 14–23 ms with one later change on the Ranger. Repeat 14–18 ms,
zero later changes. Main #10270 and serving #10271 then enabled the
editor. Run 52753751032 activated a1963f2b00ae. Readiness 200, signed
out 401. Use the reader release for rollback compatibility.

With the installed worker, run test_rank_release.py and
test_hosted_native_graph_access.py::test_players_owner_routes beside
test_funding.py and test_item_actions.py. Both heads passed 113 tests,
97 frontend checks and typecheck. The disposable App DB passed five
cases, including test_player_sheets.py::test_starting_score_revisions
with the worker on PATH as buddy-attacks. Replaying either request
returned that revision. A changed payload on the same key conflicted.

Signed in on the twelve-character test encounter, revision 16. Two
passes reported 15–20 ms and 15–18 ms with zero later changes. Cold
loading remains separate. On the disposable Fighter, all three methods
with Soldier +2 Strength and +1 Constitution gave 17, 14, 14, 8, 12, 10
in sheet order. Point buy left zero. The dice comparison showed groups,
totals and increases. Manual fallback restored zero differences. Closed
without saving. No live witness persisted. In an isolated desktop and
360 px render, the selected method had a gold outline on dark chrome,
legible labels, two columns of inputs at narrow width, and stacked
background controls without clipping. Advancement and complete character construction remain open.

## Live starting skills

The [Gold evidence](https://github.com/Drakosfire/RulesIngestion/pull/489),
[worker](https://github.com/Drakosfire/RulesEngine/pull/121) and
[replay](https://github.com/Drakosfire/RulesIngestion/pull/491)
cover 5,032 starting combinations across twelve classes and four
backgrounds. In 1,628 combinations at least one selection overlaps a
fixed grant. Show both sources and count the bonus once. This is the
class and background subtotal. Leave printed skills unchanged. Check
each prior revision with its own values.

In Players, edit a sheet with one class at level 1, a supported
background and all six ability values. Expand Starting skills. Fixed
awards appear above the class choices. Apply or discard the draft
before saving. A background, class or level change clears stale
choices. The server validates the program, owner and selection before
reserving a revision. Open Saving throws & skills on either surface
to compare. An outage in these optional lookups preserves the
existing roster and all class limits. Finish existing lookups first.

Main #10273 and serving #10274 installed a compatible reader before
enabling writes. Publish 52756827307 succeeded but the activation
connection timed out. The previous image was healthy and the new
one absent. Deploy 52757608816 activated the same image at 87735fe21617.
The signed-in disposable Fighter retained the score editor. All 24
warm sheet changes on the twelve-class test encounter rev 16 reported
15–21 ms and zero later changes. Use this reader for rollback.

Main #10275 and serving #10276 enabled the editor. Reuse the test
commands under Live starting scores with the new worker. Both heads
passed 118 backend checks, 101 UI checks and typecheck. Five isolated
database tests passed, including skill and score correction, retry
and prior revision reads. Local desktop and 360 px checks confirmed
a two-column list collapsing to one, visible keyboard focus and
a count on Apply. No encounter resource changes.

Run 52759006663 activated 0fd230a14010 with readiness 200 and
unauthenticated current-user 401. Repeat on Combat with #sheet-timing
in the twelve-character test encounter. Two passes showed 15–20 ms
and 15–18 ms respectively, zero later changes at sampling. On the
disposable Fighter, Soldier showed Athletics and Intimidation. Selecting
Athletics and Insight disabled saving until applied. The draft showed
one change, then zero after clearing. Closed without saving. No live
skill choice was persisted. This checks the interaction and existing
revisions. The isolated database checks cover the write path.

## Live additional training

The [Gold relationships](https://github.com/Drakosfire/RulesIngestion/pull/493),
[worker](https://github.com/Drakosfire/RulesEngine/pull/122) and
[replay](https://github.com/Drakosfire/RulesIngestion/pull/495) cover
ten sources and twelve award occurrences. The replay covered 240
class and level positions and all 26,235 Skilled triples with one
fixed Fighter example. It treats elective ownership and acquisition
rank as observations. A proposed feat, including the Human suggestion,
never establishes ownership. Check the award order and qualification
for an upgrade before calculating the contribution. Preserve both
sources on overlap and number repeated grants independently. A tool
selection records proficiency only.

In Players, edit one ranked class with a background and six scores.
Expand Starting skills. Report a known feat and when it was earned
under Other training. Continue through the eligible selections.
Check Saving throws & skills on the shared sheet. Printed values
remain authoritative for play. A missing subclass can leave additional
training pending. Rechoose training after changing the class, level,
subclass, background or species. Multiclass award order remains open.

Main #10278 and serving #10279 installed the rollback reader at
db80b261c4a7 in run 52762958900. This preserves the new records
and refuses new writes. The signed-in Fighter still offered the
Soldier grants. In the twelve-character test encounter rev 16,
24 Combat switches took 15–21 ms. Ash had one later change on
the first pass. The second pass had none at sampling.

Main #10280 added the read-only decision endpoint. Main #10281
uses it during editing and rechecks the complete sequence before
reservation. The final response updates only the training field.
Review reproduced lost inventory edits with a delayed response.
The regression changes HP during that request and checks the
saved payload. Re-review checked both fields. Preserve the old
comparison when reading a revision without grant selections.

Repeat the commands under Live starting scores with the release
worker. Both heads passed 123 backend checks. Main passed 102 UI
checks and typecheck. Desktop and 360 px checks covered the list
and feat chooser. Five isolated PostgreSQL tests exercised retries,
history and a Human Wizard advancing from 1 to 2. Omitting Scholar
was refused before reservation. The corrected request preserved
earlier skill choices and printed values. A separate worker test
requires Lore training only with its subclass selected.

Serving #10282 and run 52764917460 activated 6088f771ae66 with
readiness 200. In signed-in Players on the disposable Fighter,
choose Athletics and Insight, report Skilled at origin, select
Dice, History and Nature, then Perception for Human. Save stayed
disabled during selections. Three changes appeared in the draft.
Clear restored zero changes. Close without saving. No production
record was written. In Combat with #sheet-timing the same twelve
subjects took 14–21 ms on pass one. Rowan and Pip each had one
later change. Pass two took 15–18 ms with zero later changes.
Ash took 16 ms both times with zero later changes. The earlier
change was not specific to Ash. Inspect first-pass readiness
before claiming no visible pop-in. No new live save or combat
bonus application was tested in this release.

## Live feat choices

[Gold](https://github.com/Drakosfire/RulesIngestion/pull/497) and
[the worker](https://github.com/Drakosfire/RulesEngine/pull/123)
compose the prior schedule with the categories, prerequisites and
selection history. [The installed replay](https://github.com/Drakosfire/RulesIngestion/pull/499)
covers 17 definitions, 33 sources, 72 occurrences and 240 class
positions. Candidate tests made 5,032 accepted proposals over 669
windows. Four exceptional sources remain held. Keep benefits
separate from qualification. Mixed-class chronology and unsupported
origins remain open. Unmatched species receive no species feat.

Buddy #10284 and serving #10285 installed a compatible reader in
run 52769896597. Use that reader as the rollback floor for sheets
with these records. #10286 checks the exact World binding and
owner. An initial owner test returned 403 until the endpoint
was added to the same hosted resolver as starting skills. #10287
uses that endpoint for review and validates all choices on save.
Independent review caught a late dependency on the Fighter subclass
after four selections at level seven. The initial request now
surfaces that dependency while Class choices is still accessible.
A test checks the transition from six to seven and the Champion
selection. An isolated database test checks the seventh Wizard
revision, refusal without a qualifying acquisition score, retry,
training and older snapshots. Printed values stay unchanged.

Serving #10288 and run 52771726372 activated ee584a89cb41 with
public readiness 200. Reproduce on the disposable Human Fighter
with Soldier in Players. Open Edit sheet, Feats & styles and Choose
feats. Verify Savage Attacker, pick Skilled and Archery. Save stays
disabled until Apply feats. Starting skills offers training from
Skilled without another report. Choose Athletics and Insight, Dice,
History and Nature for Skilled, then Perception from Human. Review
six changes. Clear feats and training restores zero. Close without
saving. This signed-in check wrote no live records.

In Combat on the twelve-character fixture at revision 16 with
#sheet-timing, pass one took 14–20 ms. Pip had two later changes
and Tor had one. Pass two took 14–17 ms with zero later changes.
The reader build had two changes on Mira on pass one. The counter
does not identify whether they were visible. Do not treat stable
repeat switches as proof of a pop-in-free first pass. No live
benefit beyond eligibility and training is established here.

## Live score advancement

[Chronological score changes](https://github.com/Drakosfire/RulesIngestion/pull/504)
now reach the shared sheet. Reader #10290 shipped via #10291
in run 52776220609. This is the rollback floor for the saved
assignment and election history. #10292 and #10293 shipped via
#10294 in run 52778325507 at a8764e3f180b with public readiness 200.

To repeat the signed-in draft check, edit the disposable Human
Fighter Rowan in Players. Set Fighter 4 and level 4. Build starting
scores with 15, 14, 13, 12, 10, 8 in sheet order and the Soldier
increase of two Strength and one Dexterity. Apply scores. Choose
Skilled, Archery and Ability Score Improvement. Split the increase
between Strength and Wisdom. Verify Strength 18 and Wisdom 11.
Apply feats. Starting skills now includes Skilled. Close without
saving. The original printed scores remain distinct.

The editor passed 109 UI checks and typecheck, 131 backend checks
on each head and five isolated database checks including eight
Wizard revisions. Desktop and 360 px checks used real Fighter
options. Group split increases by the first choice to avoid showing
every pair at once. Compare assignment values independent of key
order so reapplying a choice preserves training and elections.

On the twelve-character automatic binding encounter at revision 16,
open each sheet in order twice with #sheet-timing. The reader
recorded one later change each on Tor and Ash during pass one.
The deployed editor recorded 15–20 ms then 16–17 ms, all 24 with
class progression and zero later changes. These are warm samples.
The counter cannot explain the earlier first-pass changes.
Multiclass histories and unrelated feat benefits remain open.

## Live HP gains

[RulesEngine #126](https://github.com/Drakosfire/RulesEngine/pull/126)
and the [frozen replay](https://github.com/Drakosfire/RulesIngestion/pull/506)
use the same score assignment and chronological increases. Gains
use the preceding modifier. A later increase credits the attained
levels without erasing earlier minimums. The comparison excludes
other bonuses and never replaces printed maximum or current HP.

The reader (#10296 and #10297) shipped in run 52782561580 at
6f9ddf033d9a. Keep this rollback floor after saving observations.
Both save formats on that release refuse new gain histories.
Existing Fighter Rowan retained 1d10 and 12 fixed base HP. In the
disposable twelve-character Combat encounter at revision 16, both
passes showed progression, 15–20 ms and 16–18 ms respectively,
with zero later changes.

The writer (#10298 and #10299) passed 132 focused backend checks
on each head, 113 UI checks, typecheck and five isolated database
tests. The Wizard test saved ten revisions. The ninth combined a
fixed gain and two ones, reached 20 base HP, and kept 40 printed
maximum and 9 current HP. The tenth started with Constitution 8
and reached 10 at level four after three rolls of one. It gave
12, while reloading the ninth still gave 20. Invalid or incomplete
observations failed before saving. Reusing a request with a changed
roll conflicted. Reviewed desktop and 360 px layouts with real
Fighter decisions.

A comparison can fail independently of earned Hit Dice. Preserve
the dice pool without silently replacing a missing history with
a fixed reference. Reapplying feats or discarding a pending check
keeps recorded rolls. Changing the assignment or class context
clears the dependent choices in the draft. The comparison requires
a complete single-class assignment and election sequence. Missing
observations stay absent until explicitly applied. A fixed gain
below the supported minimum remains unresolved.

Run 52784087624 activated a598aa89cf9b with public readiness 200.
Repeat on the disposable Rowan draft from the score check. Choose
Constitution +2 at level four instead of splitting the increase.
Apply feats and open HP gains. Leave level two fixed. Enter 1 at
levels three and four. Apply rolls and fixed gains. The breakdown
showed 18, 20 and 26 with four points of credit only at level four.
The printed maximum stayed 12. Close without saving. Rowan remained
level one.

The automatic binding encounter had an active editor lock on the
writer run. Leave that view open. The alternate Grant choices
encounter at revision 15 showed progression for all six characters,
14–17 ms then 15–17 ms and zero later changes. Both releases used
#sheet-timing. The second sample covers fewer characters.

## Live class acquisition order

[The ordered comparison](https://github.com/Drakosfire/RulesIngestion/pull/508)
uses the observed class at each level. Save order and observations
on the exact sheet revision. Never reconstruct past scores from the
current sheet. A failed comparison explains a reported history.
It cannot grant or remove a feature.

Reader #10302 and #10303 shipped in run 52787471514 at c5f27d402089.
This is the rollback floor after the first order save. Both write
formats refused the new field on this release. Each score compares
individually on rollback. Rowan retained 1d10 and 12 fixed base HP.
The reader passed 134 backend checks per head and 114 UI checks.

Writer #10304 and #10305 shipped in run 52788939684 at d7e7b2a0f5d8
with public readiness 200. Both heads passed 135 backend checks.
The UI passed 117 checks and typechecking. Five isolated database
tests included five class revisions with retries, the earlier
unobserved sheet, an unknown, a shortfall and a correction.
Backtracking now requests the input fields from just the order.
An invalid score retained from an earlier step stays editable.

Reproduce with an unsaved correction to the test Rowan Bind sheet.
Enter level 3 and Fighter 2 / Wizard 1. In Class choices select
Fighter first. Record Wizard then Fighter. Only level two asks for
entry scores. Empty observations showed Unknown. DEX 13 satisfied
Fighter with blank STR. INT 12 failed Wizard. Editing INT to 13
removed the stale decision and Check scores satisfied both. Use
order showed the three levels and two scores in the comparison.
Closing without a save left Rowan at Fighter 1.

The twelve-character encounter was locked by another view. Use
Grant choices revision 15 for both samples with #sheet-timing.
Two passes across six characters gave 14–18 and 15–16 ms on the
reader, then 11–16 and 12–16 ms on the writer. All 24 samples
showed progression and zero later changes. These are warm switch
samples. They do not measure cold loads or the larger party.

## Live mixed-class awards

[The worker comparison](https://github.com/Drakosfire/RulesIngestion/pull/510)
places awards on the recorded path. #10311 and #10312 carried
RulesEngine #128 to production at 917da080a82a in run 52792796609.
The serving base included #10309. Independent review confirmed all
nine changed files matched the main patch. Both passed 137 backend
checks. Typecheck, 118 UI tests and five isolated database tests
passed. Seven revision cases included a rejected stale award after
reordering and a correction that preserved the earlier revision.

In Players, edit the disposable Rowan Bind Fighter without saving.
Enter Wizard 4 / Fighter 1 at level five. Start as Wizard, enter
Fighter at level two, then return to Wizard for three levels.
Leave historical scores unknown. Under Feats & styles choose Alert
for Human, then Archery from Fighter 1 at two. At Wizard 4 the
next choice correctly showed level five. Defense was available,
Archery was absent and Grappler needed evidence. Apply feats
recorded the draft. Closing left the original Fighter 1 unchanged.

Two passes through the six Grant choices sheets in Combat at
revision 15 with #sheet-timing took 14–25 and 12–21 ms. All
twelve selections showed Class progression and no later changes.
This release compares choices only. Mixed training, score
advancement and gains need separate qualification.

## Live earned history

[Offline replay](https://github.com/Drakosfire/RulesIngestion/pull/512)
covered 26,534 mixed histories. Buddy #10315 and #10316 carried
RulesEngine #129 and #130 to production at 8717071a78ad in run
52797020013. Independent review covered both heads. All 15 changed
files matched. Both passed 139 backend checks. Five isolated database
tests covered eight revisions. Typecheck, 121 UI tests and desktop
and 360px checks passed. Without a worker 68 tests passed and 38
skipped. No storage change.

In Players, edit the disposable Rowan Bind Fighter as an unsaved
Wizard 4 / Fighter 1 at five. Record Wizard, Fighter, then Wizard
three times. Select Evoker. Leave reported entry scores unknown.
Use the array 12, 8, 15, 14, 10, 13 in standard order, Soldier
+1 DEX and +2 CON. Choose Alert, Archery and +2 STR. The draft
showed STR 14 and an unmet Fighter entry at level two. At entry
STR was 12 and DEX 9. A later increase cannot change that decision.
Apply fixed gains. The breakdown showed Fighter at two, Wizard at
three through five and 39 base HP. Close without saving.

Combat initially reported a failed fetch. A reload succeeded.
Cause undetermined. Two passes through the six disposable Grant
choices sheets in revision 15 with #sheet-timing took 14–18 and
15–17 ms with zero later changes at sampling. These timings describe
warm openings only. Mixed skill and tool training is still separate.

## Live earned training

[Offline replay](https://github.com/Drakosfire/RulesIngestion/pull/516)
compared 26,775 paths, including 481 with insufficient choices.
Buddy #10318 and #10319 brought RulesEngine #131 to production
at 5df68f451def in run 52802012019. The first publication failed
registry lookup before activation. The second passed both stages.
The 12 changed files matched across the two reviewed heads.
Each passed 142 backend tests. Five isolated database tests covered
nine revisions. Typecheck, 122 UI tests and desktop and 360px checks
passed. Without a worker 68 passed and 41 skipped.

In Players, edit the disposable Rowan Bind Fighter at level three.
Record Wizard → Rogue → Wizard. Select Arcana and Insight from
Wizard, then History from Human. Take Stealth at Rogue entry. It
was immediately eligible for Expertise. Select Insight and Stealth
there, then Arcana for Wizard Scholar. The revision comparison
showed Rogue skill and Expertise at level two, Scholar at three.
The four training picks excluded fixed grants. The test closed
without saving. Existing values and current resources stayed intact.

Two passes through the six Grant choices test sheets at revision
15 with #sheet-timing took 25 ms on the first opening and 14–17 ms
on eleven switches. Every sample reported zero later changes.

## Live class spell lists

[Comparison](https://github.com/Drakosfire/RulesIngestion/pull/519)
covered all 160 ordinary class ranks and 10,223 complete sets.
Reader #10322 and serving #10324 deployed in run 52806021600
at b3a571922dc7 before enabling revision writes. Matching Vesper
choices through level one and two level-one slots appeared in Players
and Combat. One early Kes opening accumulated four later changes.
Twelve warm switches after preload took 14–17 ms with no later changes.
Cold openings remain a separate performance issue.

Revision checks #10325 and Players editor #10326 shipped in serving
#10328 at 371ec0803da5 in run 52809461100. All nine files matched main
after the intervening corpus release. Both writer heads passed 144
backend checks, the UI passed 125 tests and typecheck, and five isolated
database tests covered 12 revisions. Worker-absent run had 80 passes
and 64 skips. Checked desktop and 360px layouts locally.

For the signed-in check, start a draft from disposable Rowan Bind.
Set level three and Wizard 1 / Sorcerer 2. Expand Spell lists and
select three cantrips and four prepared spells for Wizard. Use list
remained disabled until confirming the prepared spells were in the
book. Sorcerer allowed four and four without that confirmation.
Three shared cantrips appeared on both lists in the draft comparison.
Escape from search restored focus to Edit Sorcerer spells. Closed
without saving. The stored list reports a current observation only.
It grants no actions and establishes no rest or change history.

Grants B showed Fern at 20 ms with no later changes. With #sheet-timing
on Grants A revision 13, four passes over Fern, Rowan and Tor took
14–17 ms per opening. All twelve samples had progression visible
and zero later changes. Grant choices was locked in another editor.
No live encounters or resources were edited.

## Independent class replacement limits

[Separate clocks](https://github.com/Drakosfire/RulesIngestion/pull/521)
ship with API #10332, shared sheet and editor #10333, serving #10334.
Run 52813907314 activated 8c6ef510d1de over 36f632eb4e7c.
All twelve serving files matched main. Both heads passed 146 backend
checks. The smaller worker-absent run passed 79 and skipped 65.
Typecheck and 127 UI tests passed, including late responses.
The isolated fixture compared one cantrip change against zero allowed
and one prepared change against five allowed at desktop and 360px.

In a disposable, unsaved Wizard 1 / Cleric 2 draft, Wizard showed
three cantrips, four prepared and both replacement windows on a Long
Rest. Cleric showed three and five with separate advance and rest
windows. Closing left revision 1 unchanged. Combat showed Druid limits
of two and four and the Warlock advance rule for both groups. A sheet
correction never asserts that a rest or class advance occurred.

Grants B opened Fern in 18 ms with no later changes. The H59 Wizard
and Warlock alternated 12 times in 14–22 ms. Every switch recorded
one or two subsequent changes and one exposed a loading message.
Measure settling separately from first display. This misses the
no-pop-in requirement. Leave locked test encounters alone.

## Earned spell grants and warm sheets

[Preload](https://github.com/Drakosfire/DungeonMindBuddy/pull/10336)
and [serving port](https://github.com/Drakosfire/DungeonMindBuddy/pull/10337)
landed in run 52816784129. Unplaced encounters still need reading
and balance data. After the change, a twelve-switch sample in H5 Rays
showed 12–20 ms with no later changes. The earlier H59 baseline was
14–22 ms with one or two later changes. A lock prevented using H59
again. These samples cover different encounters.

[Fixed grants](https://github.com/Drakosfire/DungeonMindBuddy/pull/10338)
and [serving port](https://github.com/Drakosfire/DungeonMindBuddy/pull/10339)
use RulesEngine #134 with the RulesIngestion #523 projection. The
shared sheet keeps grants outside preparation capacity. Local worker
checks preserve both sources for Aid on a Paladin 5 / Cleric 3.
Reading either source confers no additional cast. Both heads passed
156 backend checks, shared typecheck and 154 UI tests. The separate
worker-absent run passed 78 and skipped 61.

Run 52818184343 activated 9bbcaeaba012 with readiness 200. Signed in
at Combat with the sheet timing indicator, open H5 Rays revision 57.
Cycle the six player sheets twice after preload. All twelve switches
showed Class progression in 13–17 ms and zero later changes. Open
Always prepared on Source Test Ranger for Favored Enemy and Hunter’s
Mark and on Armor Test Druid for Druidic and Speak with Animals.
Players showed the same Druid grant on Fern - Bind at level one.
No saves or resource use. These are warm timings only.

## Spellbook gains and observations

[Rank schedules](https://github.com/Drakosfire/RulesIngestion/pull/525)
describe eligible additions. [Observed entries](https://github.com/Drakosfire/RulesIngestion/pull/526)
are positive evidence only. The worker already accepted a larger
collection. Equating that collection with prepared spells in the host
discarded the distinction. Use the recorded book, prepared list and
earned gain schedule separately. Neither the book nor the choices
grant new casting permissions. Access, copying and historical
acquisition remain separate.

1. #10345 and serving #10346 shipped in run 52822336404 at
   f2a0ebdf46c7 with RulesEngine #135. In the disposable H5 Rays
   encounter, open Iris Test Wizard, Wizard choices and Spellbook.
   Level 5 offered two additions. Earlier levels exposed 4 through 1.
   Twelve warm switches with #sheet-timing took 14–16 ms without
   later changes. Both heads passed 170 backend tests and the UI
   passed 156 plus typecheck.
2. Compatible reader #10348 and serving #10350 shipped in run
   52825428865 at aef1937a08c8. SSH timed out before staging.
   Retry of the failed job activated the same image. This is the
   rollback floor once larger books have been stored. It displays
   those books and blocks editing them. Both heads passed 171
   backend checks, the UI 159 and typecheck. Early openings on the
   live encounter showed four loading messages and three samples
   with later changes. After preload, all twelve switches took
   12–16 ms without later changes. Cold loading remains open.
3. #10351 and serving #10352 shipped in run 52826741851 at
   f804dba7fff1. Seven matching files on both reviewed heads.
   Each passed 171 backend tests. Without the worker 91 passed
   and 63 skipped. Five isolated database tests covered revision
   history and retry. An initial UI run had an unrelated inventory
   callback after test teardown. Both serial and parallel reruns
   passed 161 tests plus typecheck. Local desktop and 360px
   controls preserved the same twelve checked entries in the count,
   filtered list and revision after an explicit addition.

All three activation receipts recorded readiness 200. To repeat
the final signed-in check, use H5 Rays revision 57 and cycle its six
preloaded sheets twice. All twelve switches took 14–16 ms with zero
later changes. In Players, edit the disposable Mira Bind Wizard.
Choose three cantrips and four prepared spells including Alarm.
Add those four to the book and record Color Spray and Comprehend
Languages there. In Preparation swap Alarm for Color Spray. Use
list. Confirm the comparison shows all six book additions and a
separate list of four prepared spells. Close without saving. The
isolated database test covers the actual save and retry path.

## Earned feature observations

[Derivation](https://github.com/Drakosfire/RulesIngestion/pull/527)
found the existing option identities and prerequisites in Gold. The
[worker replay](https://github.com/Drakosfire/RulesIngestion/pull/528)
used [RulesEngine 136](https://github.com/Drakosfire/RulesEngine/pull/136).
Across twelve tracks, twenty ranks and every ordered split, eligibility
followed local level. The two affected classes supplied 288 single-class
and 11,988 mixed submissions including omissions. Same-name options
cannot satisfy each other's prerequisites. Sixteen catalog annotations
changed, with no new execution claims.

An eligible heading does not identify a choice. Keep missing observations
blank. The worker checks observed identities under the earned group.
A corrected revision can record a different observation. It does not
perform retraining or apply a benefit. Training, cantrip capacity,
ability bonuses, damage and triggered effects still need execution proof.

1. Buddy #10354 and serving #10356 installed the reader before admitting
   writes. Review caught that a direct save could otherwise make the prior
   release unable to read history. The temporary route gate rejected valid
   submissions before reservation. The reader also tolerates loss of the
   optional worker response without losing the class schedules.
   [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52831713906)
   served ca7245d0dc67. In H5 Rays revision 57, Armor Test Cleric and
   Armor Test Druid each showed the right first choice as unrecorded
   at local level six. Neither showed a level-seven choice. Twelve warm
   switches took 14–17 ms with zero later changes. This excludes cold load.
2. Buddy #10358 and serving #10360 populate the existing Class choices
   panel on demand. If the public schedule cache evicts independently,
   an invalid worker reply now gives a recoverable error. The original
   error handling covered only a cold menu. A regression verifies retry.
   Reviewed 345 and 720 px layouts. Correcting Blessed Strikes on a
   Cleric 14 / Druid 6 preserved Primal Order. Aligned subclass controls
   with their labels and darkened progression hints on parchment.
   All eight files matched after the independent Make change.
3. With the released worker, run the rank release, funding, item actions
   and Players authorization tests. Run the Players and shared Combat
   sheet tests and type checks. In the isolated application database
   run test_class_choice_revisions in tests/application_state/test_player_sheets.py.
   The two local level-seven selections survived retry. A level-fourteen
   correction rejected a stale second owner. Correcting it qualified
   only the Cleric improvement and preserved the earlier nine revisions.
4. [Editor activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52833451295)
   served 87382b78f41b with readiness 200. Twelve warm H5 Rays
   switches took 14–16 ms with zero later changes. For a signed-in
   repeat, open Players, Armor Test Cleric revision 1, Edit sheet,
   Class choices. Select Protector and then Thaumaturge. Exactly
   one change remains. Close without saving. For Armor Test Druid
   revision 1, verify only Primal Order at six. Change the unsaved
   draft to Druid 7 and level 7. Reopen Class choices. Select Warden,
   then Potent Spellcasting and then Primal Strike. Warden remains.
   Close without saving. The saved sheet still shows level six,
   revision 1. No live character or encounter changes were needed.


## When a choice can change

Use Players → Edit sheet → Class choices. Select a subclass explicitly.
A Ranger 6 Hunter can choose Hunter’s Prey. Defensive Tactics appears
at Ranger 7. Select a current answer in each group, then open **Check
a swap**. Mark either change or both and choose the event to check.
This comparison uses the unsaved draft as its starting point. A
correction edits the draft directly. Neither operation witnesses
a rest, applies a benefit or spends an opportunity. The saved
projection on both sheets shows the current choice and its timing.

[Compilation](https://github.com/Drakosfire/RulesIngestion/pull/530)
and [worker replay](https://github.com/Drakosfire/RulesIngestion/pull/531)
cover both printed windows and all 464 valid exchanges under
[RulesEngine 137](https://github.com/Drakosfire/RulesEngine/pull/137).
The previous four decisions have identical terms. Verify the original
program and unchanged subset before reading those observations. A
revision using that program cannot supply one of the new choices.
Updating its draft to the new program requires an explicit click.

[Buddy 10364](https://github.com/Drakosfire/DungeonMindBuddy/pull/10364)
and [serving 10365](https://github.com/Drakosfire/DungeonMindBuddy/pull/10365)
matched across 11 files. Review identified a boolean passing an integer
comparison on the final reply. The reader now validates each reply
strictly. Independent review cleared both revised heads. Each passed
187 backend checks. Without the worker, 92 passed and 62 skipped.
Five isolated database checks passed before the final read-only
validation fix. UI coverage included 166 tests, types, a crew fixture
and layouts at 345 and 720 px.

[Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52837785443)
served 26dd4e43b2f3 with readiness 200. In Elderwyld, Source Test Ranger
started with no chosen subclass. The level-six and level-seven unsaved
drafts showed the expected groups. Check both Colossus Slayer to Horde
Breaker and Escape the Horde to Multiattack Defense. Short and long
rest each allowed both changes while leaving the original answers
selected. Close without saving. Revision one still showed Ranger 6.
No live rest, sheet write or effect was exercised.

Two Players reads reported “Failed to fetch”, once on opening the
editor and once when reopening the new level’s choices. Retry
recovered both. Cause unknown. The separate six-sheet Rays check
at revision 57 produced 12 warm switches at 14–19 ms with no later
changes at sampling. This excludes cold requests and editor latency.

## Class equipment training

[Gold](https://github.com/Drakosfire/RulesIngestion/pull/532) and
[the worker replay](https://github.com/Drakosfire/RulesIngestion/pull/533)
establish 26 independent sources over 38 weapons and 13 armor table rows.
On either sheet expand **Class progression → Equipment training**.
The count is distinct items with positive evidence. For a mixed character,
class order comes from the saved starting class. A recorded Protector or
Warden choice can still grant training independently if order is missing.
The list describes class training. It cannot establish possession,
an equipped item, a selected mastery, final attack totals or AC.

[Main 10367](https://github.com/Drakosfire/DungeonMindBuddy/pull/10367)
and [serving 10368](https://github.com/Drakosfire/DungeonMindBuddy/pull/10368)
use [RulesEngine 138](https://github.com/Drakosfire/RulesEngine/pull/138).
Finish annotating all feature choices before an optional training call can
time out. The first review caught that coupling. Independent re-review
cleared the matching nine files after a two-revision regression test.
Each build passed 191 backend checks. Without the worker, 93 passed
and 65 skipped. UI checks passed 168 tests and types. A synthetic
Fighter and Protector overlap retained both sources, one copy of
each item and no horizontal clipping at 345 and 720 px.

[Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52842453435)
served e733cda39647 with public readiness 200. Rays was open elsewhere.
Leave that lock alone. Used the disposable Automatic binding encounter
revision 16 in Elderwyld. All twelve sheets showed training in Combat.
Rowan had 51 and Pip 22. Brin showed 23 with Divine Order unrecorded.
Fern showed 18 with Primal Order unrecorded. Players agreed on Brin
and Rowan, including the incomplete state. No revision or turn changed.

The first Rowan open reported 16 ms then three later changes, with
spells and features loading separately. Another three first-pass samples
included a loading or alert line. The second pass over all twelve
reported 14–19 ms and zero later changes at sampling. This confirms
warm switching only. Track first-pass hydration separately.

**Qualification question** · Verify mastery choices by rank, training and independent
grant. The old accepted-widget path has no grant attribution on mixed
sheets. Preserve ambiguity and separate tactical effect support from
selection validity.

## Ranked weapon choices

[Gold domains](https://github.com/Drakosfire/RulesIngestion/pull/534),
[independent replay](https://github.com/Drakosfire/RulesIngestion/pull/535)
and [RulesEngine 139](https://github.com/Drakosfire/RulesEngine/pull/139)
establish how choices relate to current training. A grant belongs to
its class, even when another grant supplies training for a weapon. The
number of choices follows local rank. Proficiency follows total rank.
The same property can occur on many weapons. Keep every granting
source when a weapon appears under several of them.

[Main 10372](https://github.com/Drakosfire/DungeonMindBuddy/pull/10372)
and [serving 10373](https://github.com/Drakosfire/DungeonMindBuddy/pull/10373)
add **Class progression → Weapon Mastery**. Rendering a menu never grants
a selection. A pending training source can leave the current selection
domain incomplete. An unanswered Divine Order cannot make an already
complete set of 38 incomplete. Independent review caught that case.
Validated the corrected projection with 295 checks on each branch,
94 offline with 67 skipped, 170 UI tests, both type checks and local
345 and 720 px sheets. Simulate an outage at the last lookup and ensure
the complete roster retains its previously verified training.

[Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52846637865)
served 30b8f97ac809 with readiness 200. On the isolated Automatic
binding encounter revision 16, open each test sheet and expand the
two disclosures. The five menus matched the following observations.

| First class | Choices | Eligible | Changes per Long Rest |
| --- | ---: | ---: | ---: |
| Fighter | 3 | 38 | 1 |
| Rogue | 2 | 19 | 2 |
| Barbarian | 2 | 28 | 1 |
| Ranger | 2 | 38 | 2 |
| Paladin | 2 | 38 | 2 |

The other seven had no menu. Players matched the Fighter and Rogue.
The level-six Fighter in Players had four choices among 38 with one
replacement. All twelve warm switches reported 15–18 ms with zero
later changes at sampling. The first Fighter reported 18 ms and two
subsequent changes. No save, exchange or rest occurred.

## Accepted weapon choices

[Main 10374](https://github.com/Drakosfire/DungeonMindBuddy/pull/10374)
uses the same sealed domain for accepted weapon fields. A complete
set, matching printed class and bonus, unambiguous source and verified
eligible items are required. Never infer source ownership from field
order. Mixed-class observations need explicit grant keys. Keep the
observed revision and current review version in the stock check.
Only a ready, recognized, trained instance can inherit an admitted
property. A review, stale observation, disputed widget or exhausted
item cannot supply it.

Reproduce with the worker built at 208893a and the installed bundle.
Run tests/test_equipment_selection.py, tests/test_interventions.py,
tests/test_equipment_recognition.py, tests/test_item_actions.py,
tests/test_action_economy.py, tests/test_character_binding.py,
tests/test_rank_release.py and tests/test_funding.py plus the Players
owner route tests. On both branches 336 passed. The private PDF fixture
was absent. The accepted synthetic PDF, authorization, and 3,220 rotating
selections give one witness per eligible item per class rank. The original
first-class domains are the independent comparison. Eighteen of the
38 weapons can use the current tactical subset. No new property is
complete solely because a menu displays it.

The first pass settled one opening per strike. One opportunity must
settle all qualifying openings together. Check Loading per parent action
and distinct item identity. Independent review caught three additional
risks. A malformed reply could enlarge the Rogue domain. Restoring an
Action could reopen a spent follow-up. A paid adjustment could avoid its
die debit. Verify the entire eligible domain against the sealed training
source. Persist a zero-cost turn occurrence and separate payment, so
Undo restores the die and the openings. Verify 2–4 regular strikes,
Vex into Sap, a Precision Attack on the follow-up, same-turn restoration,
next turn and Undo.

[Serving 10377](https://github.com/Drakosfire/DungeonMindBuddy/pull/10377)
[activated 2c25b84576d3](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52848936730).
Readiness was 200. The first signed-in attempt returned 409 on the
shared inventory read. Players reported “World changed. Refresh
inventory.” During independent read-only checks, the World revision
and source epoch advanced between observations. A changed World
must invalidate a read. The sampling does not establish which concurrent
change caused each conflict. Do not weaken the authorization or revision
checks to hide this. Recheck during sustained publication separately.

After five consecutive samples of the same epoch, reopen the isolated
Automatic binding encounter at revision 16. Rowan had Mace · Sap,
Dagger · Nick and Handaxe · Vex in Combat and Players. Pip had
Dagger · Nick and Shortbow · Vex in Combat. Off turn, the melee
entries offered Opportunity and the ordinary bow attack was disabled.
The first pass still had three pending equipment reads. The next
twelve switches took 14–18 ms with zero later changes at sampling
and no loading or equipment errors. This checks warm projection only.
The later attempt to open the level-six sheet retained the previous
sheet with an alert. Higher-rank positive qualification and spending
remain isolated tests. No encounter or revision edits in this check.


## Owner-scoped equipment choices

[Reader 10381](https://github.com/Drakosfire/DungeonMindBuddy/pull/10381)
and [serving 10384](https://github.com/Drakosfire/DungeonMindBuddy/pull/10384)
preceded [editor 10385](https://github.com/Drakosfire/DungeonMindBuddy/pull/10385).
This order matters. The old reader validates every row against a closed
schema, so even one unexpected field can block an entire roster or history.
The reader accepts both shapes and omits absent choices when serializing
retries. It refuses observation writes and edits to a revision carrying
them before reservation. Recover to a compatible image after enabling
writes. Earlier images cannot safely read this data. Preserve the records
and repair forward when a compatible recovery image is unavailable.

The initial publication 52851554032 failed before build because its
rollback image argument was empty. Check the exact image length and the
entire live receipt, including its end, before dispatch.
[Reader activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52851735420)
served 1884441f9395. Six isolated database tests passed. After a fetch
retry the signed-in roster had 66 entries and the disposable Fighter
still showed three properties on revision 1.

The class editor loads equipment only on disclosure. The server obtains
training and limits again when saving. The observation contains only
a program digest and keys grouped by granting source. A class may be
unanswered. Each answered source must have a complete distinct legal set.
The same weapon may appear under both sources. An invalid observation
cannot erase valid training on other records. A failed equipment lookup
must not disable unrelated feature or subclass editing. Independent review
caught that coupling and an implicit sheet submission when pressing Enter
in search. Both have regression tests.

Run test_recorded_equipment_is_owned_by_source, test_unavailable_equipment_does_not_disable_other_choices,
test_players_owner_routes and test_class_choice_revisions against the installed
worker. Reopen history, retry the operation, and try increasing Fighter 3
to Fighter 4 without a fourth choice. The incomplete revision was refused.
Both editor branches passed 338 focused checks with one private fixture
skipped. The offline suite passed 94 with 69 skipped. Five database cases
and 171 UI tests passed with both type checks. A local Fighter 4 / Rogue 2
selected Dagger independently under both limits in the narrow editor.
No overflow at 345 or 720 px.

[Serving 10386](https://github.com/Drakosfire/DungeonMindBuddy/pull/10386)
[activated 4075c41f6e99](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52852921846).
On the signed-in disposable Fighter open Edit sheet. After a source
fetch failure, Retry and reopen the editor. Enter Fighter 4 / Rogue 2,
level 6 and choose Fighter first. Open Class choices → Equipment choices
and filter for Dagger. Both groups offered Nick. Selecting it twice
changed the independent counts to 1/4 and 1/2. Close without saving.
The original revision remained 1. This verifies the editor. Saving a
mixed revision and reloading history were tested in isolation.


## Shared ownership on an attack

A recorded source set can be complete while a printed weapon line is
unusable. Check class training, printed totals, item readiness and the
current eligibility domain separately. An unscoped mixed PDF still
cannot assign sources. An accepted PDF with explicit recorded owners
must match the class and bonus. If it also lists choices, reconcile
the list against either the distinct items or their full multiplicity
across grants. Never resolve a conflicting or disputed observation by
ordering its fields. A manual sheet can supply a positive observation
directly. Do not use an unaccepted import as a manual observation.

Use test_recorded_mixed_owners_share_one_tactical_result,
test_explicit_owners_check_accepted_printed_fields and the owners case
of test_recognized_attack with the installed worker. The PostgreSQL
runner did not propagate the worker variable and the old miss fixture
omitted the critical flag. Use the same installed buddy-attacks discovery
as in the sheet tests. Keep the miss fixture aligned. Replay all attack
cases and require zero skips with the installed release.

For a Fighter 1 / Rogue 5, both sources included Shortbow. The shared
action applied one Vex window, took the target from 12 to 8 HP and
spent one of 20 arrows. Retry preserved 19 arrows. Undo twice left
20 arrows, 12 HP and no active window. Keeping the same item union but
changing which source chose an item changed the training token. The
payment and result were exercised only against a disposable database.


[Main 10387](https://github.com/Drakosfire/DungeonMindBuddy/pull/10387)
and [serving 10388](https://github.com/Drakosfire/DungeonMindBuddy/pull/10388)
[activated 9c9cbeb2f39d](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52854501224).
Both trees passed 340 focused checks with one private fixture skipped.
All 14 disposable database cases passed. Review caught two omissions.
A failed property lookup must preserve the rest of Players inventory
and a mixed selection must have actual positive training.

On the twelve disposable characters, revision 16, the Fighter had
Sap, Nick and Vex on both surfaces. The Rogue had Nick and Vex in
Combat. Opening the Fighter and Rogue before preload finished showed
temporary placeholders. Two casters still showed loading during the
first pass across the party. The second pass measured 15–17 ms
on all twelve, with zero later changes or loading states. Do not
use the first paint time alone as proof of a warm switch.

## Check a swap against a saved choice

[Main 10390](https://github.com/Drakosfire/DungeonMindBuddy/pull/10390)
and [serving 10392](https://github.com/Drakosfire/DungeonMindBuddy/pull/10392)
provide a hypothetical comparison in the correction editor. A swap
needs matching owners, a complete selection before and after, and
one compatible event. Changing training hides the comparison.
Restoring the same subclasses or unordered feature choices in another
order restores eligibility. The worker qualifies both endpoints in one
context. It records neither a rest nor a new entitlement.

Run test_equipment_exchange_uses_one_context_and_each_local_limit and
the equipment exchange tests in PlayersPage.test.tsx. With a saved
Fighter 4 / Rogue 2, replace Dagger with Club for the Fighter and
preserve both for the Rogue. The isolated editor showed permission
after a long rest without recording one at 345 and 720 px. The server
also accepted simultaneous changes of one and two respectively. A
second Fighter swap, a short rest, incomplete sets and a stale program
were refused. A revision correction remains separate from this check.

Both server trees passed 341 checks with one private skip. Without
the worker 94 passed and 70 skipped. The UI passed 173 tests and both
type checks. A one-second wait for the Plan heading timed out in CI
and in an isolated test. The full App file passed on both base and
head with all 34 tests. CI passed on the same head on retry. No test
or timeout was changed to bypass the failure.

[Activation 52856460749](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52856460749)
served 573aacc07816 on attempt two. The initial connection timed
out before staging. The running container and last healthy receipt
agreed on c69a654fc8f9. The monitor briefly returned the earlier
attempt after observing the retry, so check the explicit attempt
and its deployment receipt before taking any further action.

In signed-in Players edit the disposable Fighter, enter Fighter 4 /
Rogue 2 at level 6, choose Fighter first and open Equipment choices.
The initial source took several seconds to open. Both swap limits
were visible in the unsaved draft. Closing preserved revision 1.
This checks the live menus. Comparison with an earlier saved set
was exercised in isolation only.

## Selected class benefits

[Graph comparison](https://github.com/Drakosfire/RulesIngestion/pull/537) ·
[Worker replay](https://github.com/Drakosfire/RulesIngestion/pull/538) ·
[Rank reader](https://github.com/Drakosfire/RulesEngine/pull/140) ·
[Bundle](https://github.com/Drakosfire/DungeonMindBuddy/pull/10473) ·
[Sheet](https://github.com/Drakosfire/DungeonMindBuddy/pull/10475)

Reproduce the worker study, then copy the exact compiler output
to option_contributions.json in the existing attack bundle. Match
the engine archive in Dockerfile.production. Test both sheets with
the installed worker and tests/test_option_benefits.py.

A Cleric 1 / Druid 1 with Thaumaturge and Magician gets four Cleric
cantrips and three Druid cantrips. Open Spell lists in the revision
editor. The extra pick belongs to that list. It grants neither a
specific spell nor another spell slot. The shared sheet shows the
source under each class list and the conditional bonuses under
Saving throws & skills. With Wisdom 16, each contribution is +3
on the specified Intelligence checks. Both include Arcana. No
stacking decision has been verified.

The old editor sent only class ranks. A count checked against those
ranks rejected an expanded list. Scope the request and saved observation
to the same picks, then ask the worker for the complete roster. Public
tables stay unchanged. Never cache an individual's answer by class.
Earlier base-count observations remain visible after a feature selection.
The extra cantrip is marked unrecorded until chosen. A complete correction
does not prove a legal swap. Suppress base-only swap checks when either
version carries an extra allowance.

Both trees passed 351 focused backend checks with one private sheet
skip. The Players suite passed 120 checks and type checking. Coverage
includes 40 class ranks, malformed replies, removing the choice, older
base counts and independent ownership. The first inventory check caught
the missing test classification. Run scripts/ci_contract.py inventory
when adding a test module.

In a local browser the shared component rendered the worker's two
independent +3 sources and the 4 and 3 cantrip counts at panel widths
345 and 720 px. The compact view wrapped the skill names. This used a
synthetic revision, without changing any campaign record.

[Serving runtime](https://github.com/Drakosfire/DungeonMindBuddy/pull/10474)
and [sheet](https://github.com/Drakosfire/DungeonMindBuddy/pull/10476)
landed at 4bc7786710b5. [Publication](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53072107061)
is separate from activation. SSH and public requests timed out before
activation. Confirm the healthy predecessor and matching receipt, then
verify the editor against disposable records. Select both options on a
Cleric 1 / Druid 1 draft. Open both lists and check their counts.
Remove one option and verify only that owner's extra pick disappears.
Close without saving. Confirm the revision stays unchanged.

## Retained choices

[RulesEngine](https://github.com/Drakosfire/RulesEngine/pull/141) ·
[Replay](https://github.com/Drakosfire/RulesIngestion/pull/539) ·
[Editor](https://github.com/Drakosfire/DungeonMindBuddy/pull/10478) ·
[Serving change](https://github.com/Drakosfire/DungeonMindBuddy/pull/10479)

In Players, correct a saved Cleric 3 with Thaumaturge and four
cantrips. Keep that choice, advance to Cleric 4, select five cantrips
and complete the prepared list. Open **Spell lists** and choose
**Check Cleric level gain**. Keeping three of the original four
uses one replacement. The extra pick comes from growth. Repeat with
Druid Magician, replacing two cantrips and gaining one. **Over limit**
still allows a sheet correction. Checking writes nothing.

Both endpoints must show the same verified choice for that class.
Never subtract an arbitrary cantrip to fit a base table. Review caught
a draft upgrade that kept the choice but changed the rules revision.
Validate each revision independently before comparing the local picks.
A changed grant or an incomplete list cannot establish a legal swap.
The same-level check permits no cantrip exchange for either class.

Run tests/test_option_benefits.py with the pinned BUDDY_ATTACK_WORKER
and the PlayersPage tests. Both branches passed 362 focused backend
checks with one private sheet skipped on each. The 121 Players tests,
type checks and CI inventory passed. The local browser rendered both
examples above from synthetic records and recorded worker responses.
The [signed-in Cleric check](#signed-in-slot-and-level-checks) also passed.
No spell gained execution credit.

## Base casting values by source

[Graph comparison](https://github.com/Drakosfire/RulesIngestion/pull/540) ·
[Replay](https://github.com/Drakosfire/RulesIngestion/pull/541) ·
[Worker](https://github.com/Drakosfire/RulesEngine/pull/142) ·
[Shared sheet](https://github.com/Drakosfire/DungeonMindBuddy/pull/10483) ·
[Serving port](https://github.com/Drakosfire/DungeonMindBuddy/pull/10484)

Expand the class under **Spells** on a saved revision. The class supplies
the ability, total level supplies proficiency, and the sheet supplies
observed scores. The comparison uses the same revision in Players and
Combat. Printed attacks and exceptions remain separate. A class menu
never authorizes a cast or spends a slot.

The previous Gold links were sufficient. The printed comparison matched
eight ordinary sources, 240 individual ranks, 25,080 ordered pairs and
4,800 score cases. Only 36 catalog evidence fields changed. Run the
registered worker replay with both seeds, copy program.json unchanged
to apps/live_control_server/services/attack_bundle/ranked_offsets.json
and use the exact worker specified in Dockerfile.production. A bad
response with one incorrect source must leave every original list
available without publishing a subset of the base values.

For a local check, render the shared Spells component with a synthetic
Cleric 3 / Wizard 2 comparison from the installed worker. Wisdom 16 and
Intelligence 12 gave Cleric +6 and DC 14, Wizard +4 and DC 12 at 345
and 720 px. This deliberately tests two different observed inputs
independently of entry eligibility. The record makes no claim that
the multiclass choice was legal. For a legal example use Intelligence
14 instead and expect +5 and DC 13. Clear Intelligence and only Wizard
should need a score. A previous value must never follow a new revision.

An early version ran the comparison after optional equipment work.
An equipment timeout hid both rows. Check the scores independently
and preserve the other comparison when either worker call times out.
Both branches passed 370 focused backend checks with one private sheet
skipped each, 121 Players tests and both type checks. Independent review
cleared the main and serving patches. No spell gained execution credit.

Production acceptance remains open. Readiness and signed-out probes
timed out on the predecessor. Verify the held earlier changes in order
and check both sheet widths signed in once release health recovers.
Use disposable records. Keep the accepted spell occurrence, its
actual class source, overrides and funding separate when reconciling
the base values against the live cast reader.

## Ordinary class occurrences

[Earlier gaps](https://github.com/Drakosfire/RulesIngestion/pull/542) ·
[RulesEngine](https://github.com/Drakosfire/RulesEngine/pull/143) ·
[Replay](https://github.com/Drakosfire/RulesIngestion/pull/543)

The class menu constrains the accepted single-class source at the
current level in Players and Combat. Keep printed references, the
occurrence and revision, and recheck at submit. Existing unranked
grants on older sheets retain their accepted reading contract inside
that menu. They do not establish book ownership. A recorded roster
takes precedence and must validate as a whole. A negative preparation
marker always holds a paid class spell.

For newly supported combinations, prove selection from the accepted
cantrip, positive preparation or verified list. For a collection spell
require the recorded book as well. Compare printed ability, proficiency,
attack or save DC as applicable, and exact shared capacity for paid
actions. Never infer a balance from capacity. Do not use shared payment
for new independent pools. Multiclass payment, exceptional sources and
the mechanics of the installed actions keep their existing limits.

Run tests/test_cast_permissions.py with BUDDY_ATTACK_WORKER set to the
Dockerfile worker. Exercise a second-level Druid with Poison Spray and
a third-level Druid with Hold Person and four first-level and two
second-level slots. A failed save produces a recurring DC 13 condition.
Changing preparation before submitting must leave the slot untouched.
Retry, reload and Undo must preserve the effect and payment contract.
A Wizard with a third-level slot header alone cannot select Fireball
at levels one through four. Compare the same row at five. Check the
accepted spell note in PlayersPage.test.tsx. Local rendered checks at
380 and 1080 pixels showed the existing note below the expanded spell
without horizontal overflow. Signed-in verification remains pending.
The 478 gaps and 276 exclusions are worker results only.

Review caught a copied Dexterity save on the Wisdom fixture. Check
an explicit row against the program and page DC. When that row is
absent, use the verified page value. No payment may precede the check.

Run tests/test_class_occurrences.py to reproduce the synthetic sweep
across all 7,200 installed class levels with positive printed fields.
The binder rejected all 5,268 ineligible cases. It accepted 360 free
and 1,508 paid cases. The other 64 eligible cases need an independent
payment source. They are Bane (20), Hold Person (18), Blight (14)
and Hold Monster (12) on the Warlock track. Keep that balance separate
from the shared tier, including after revision changes and Undo.
These tests check acceptance only. No spell completion count changes.

## Independent account ownership

[Compiler](https://github.com/Drakosfire/RulesIngestion/pull/544) ·
[Worker](https://github.com/Drakosfire/RulesEngine/pull/144) ·
[Installed comparison](https://github.com/Drakosfire/RulesIngestion/pull/545)

The menu comparison missed one payment gap. Level-one Bane already
had permission. Verify the account even when permission exists.
The single-class replay now matches 360 free, 1,508 shared and 64
independent choices. All 5,268 outside the ordinary menu remain
unavailable. Positive cases assume matching observations. The replay
does not execute every outcome or qualify mixed funding.

Use the owner and resource as the stable address within a native PC.
A higher rank can change the tier without creating a fresh balance.
An old shared tier receipt cannot establish how many independent uses
are left. Leave that balance unknown until observed or restored.
Undo still checks the exact latest receipt. The selected grant and
ordinary spell pathways now read the same independent address.

Run tests/test_class_occurrences.py, tests/test_cast_permissions.py and
tests/test_funding.py with the installed worker from c9bcc622 and the
bundle from the same checkout. Compare Hold Person under Druid 3 and
Warlock 3. Replay the request, reload the receipt, check the recurring
save and Undo. Check that a prior ordinary tier cannot fund the cast.
At rank one use an Acolyte with the selected Cleric spells to verify
the earlier short-rest route reaches this same balance.

The previous option release reached 4bc7786710b5 in deployment
53083578676. Its successor 06cb32af6ce7 reached production in
53084107369. Signed-in Players opened in Elderwyld but the roster
request failed. Readiness subsequently timed out. Keep deployment
and signed-in verification separate from the local payment checks.

Independent review of 63c17ad6 found an existing balance in the staged
Sleep path and an existing printed header outside the numeric fixtures.
Keep its historical `pact` address across all tiers, including selected
grants. No receipt conversion is needed. A later staged rest invalidates
a stale spell refund. Accept `2 Pact OO` only on this independent source.
A missing account artifact must hold payment. The first rest fixture
accidentally retained server turn evidence. The staged writer rejected
it correctly. After fixing the fixture, 608 checks passed with one
private sheet skipped.

### Recovery and visible balances

[Payment #10491](https://github.com/Drakosfire/DungeonMindBuddy/pull/10491)
landed on main at 5b7f50ddd6dd. Independent review cleared the
corrected 274c525eb3e1 against 618f060a3975.

An account can exist with no grant in the original funding menu.
Render its balance even when there is no action button. In Combat
open Uses & recovery to record a completed rest or correct a balance.
Players shows the same balance read-only. A printed count cannot
determine the remaining uses. The casting panel names the resource
and leaves rest recording to the character.

The host sends each event to the programs that own the affected
accounts. Compare decisions when both readers cover the same account.
The event writes one receipt per affected pool. A later spend
invalidates an older quote. Undo of a rest on an unobserved account
returns it to unobserved. Keep mixed spending held.

In the focused local run 613 backend tests passed with one private
sheet unavailable. The earlier Undo fixture lacked the transaction
connection required by the lock. The corrected harness exercised
both rest kinds at all 20 local levels, an independent source alongside
a species resource, and a selected grant sharing its balance. The UI
passed 237 tests and type checking. At viewport widths 380 and 1080
a local synthetic exhausted account showed its own level and emitted
the short rest event without horizontal overflow. No live rest or
casting was performed. Repeat on a disposable sheet after activation.

Review found the casting panel could show three remaining out of two
after a rank correction. Both surfaces now show an unknown balance in
that case. Corrections retain the original receipt and its sequence.
The regression brought the focused backend result to 614 passed with
one private sheet skipped.

## Mixed class spells

[Registration and limits](https://github.com/Drakosfire/DungeonOverMind/pull/881)
· [Frozen comparison](https://github.com/Drakosfire/RulesIngestion/pull/546)

For an ordinary class spell, compare the printed source with its own
menu even on an older accepted grant. Read the full class split through
the same roster reader as Players. The printing of a higher slot is
never evidence that the class has earned the spell. Pay at a supported
level from the verified combined schedule. Keep the existing accepted
Bard and Fighter contract within that menu. Require a positive marker
or a verified roster for newly qualified paid spells. Check collection
ownership separately. Use total proficiency, the casting class's own
ability and total cantrip scaling. A cantrip needs no printed slots.

In tests/test_class_occurrences.py the unchanged single-class control
covers 7,200 observations. The mixed control compares all 45 installed
actions for eight sources at levels 1 through 19 with one level in
another ordinary casting class. The local menu remains the oracle.
Of 6,840 printed rows, 342 free and 1,094 shared paid rows bound.
5,024 were outside the local menu. The first run expected a prepared
Wizard spell to bind without book evidence. All 320 such rows must
remain held. A separate verified Wizard 5 and Cleric 1 book control
binds Scorching Ray. The other 60 rows involve an independent account.
Keep mixed independent payments held until the payment carries both
tier and account. Do not route them through an ordinary slot.

Run tests/test_cast_permissions.py against the pinned attack worker.
Bard 1 and Cleric 4 can use Healing Word, including in reverse order.
Compare transferred payment with Bard 1 and Sorcerer 4. Reject a changed
source or preparation before committing, repeat a successful request
without spending again and Undo it. Check Mass Healing Word against
the local level and Fire Bolt against character level. These are local
tests. They do not certify 45 complete spells or all legal builds.
On a healthy serving release inspect the shared slot choices with
disposable records. Keep live resources untouched.

## Mixed account recovery

An independent pool follows its owning class rank. For a mixed character,
check the accepted class split against the printed class field and compare
the account with the worker's complete schedule. Missing or contradictory
class evidence hides the independent balance without hiding unrelated grants.
The previous single-class restriction also hid recoverable balances.

Run tests/test_funding.py with the installed attack worker. Short and long
rest controls cover all 20 single ranks and 19 ranks with one additional
Bard level, including unknown starting balances, stale writes and Undo.
On Bard 3 / Warlock 3 a short rest advances the independent receipt while
the tier-two shared receipt survives unchanged. Players and Combat also
exercise a noncasting second class. This verifies recovery only. A mixed
spell still needs its own payment selection and admission proof.

## Selecting a slot account

A spell's source sets eligibility, attack bonus and save DC. The slot
source pays for it. Keeping only the level loses information when the
same level exists twice. The [worker](https://github.com/Drakosfire/RulesEngine/pull/145)
qualifies the directions. The [frozen replay](https://github.com/Drakosfire/RulesIngestion/pull/548)
found 22,888 alternatives across 30 actions, including 12,708 at the
same level. The 838 unresolved schedules remain holds.

Buddy checks the printed schedule before offering a choice. In a mixed
schedule each button carries both the level and the account. The first
quote asks which levels have funds. Its maximum per level is only an
availability check. Adding balances would invent capacity. On selection
the server rebuilds the choices, checks all receipt versions, binds the
selected account into the request and quotes its own balance. Changing
accounts invalidates the previous answers. The receipt records the
actual pool. Ready pays once and release consumes the held use.

### Repeat the checks

Run tests/test_class_occurrences.py, tests/test_cast_permissions.py,
tests/test_standard_actions.py and tests/test_funding.py with the
pinned attack worker. Run the AttackCast UI suite and typecheck.

* The unchanged single-class sample has 7,200 observations. Of 6,840
  mixed observations, 342 free and 1,094 shared cases still bind. The
  60 independent cases held in the earlier comparison also bind now.
  The same 320 missing books and 5,024 outside-menu rows stay held.
* The separate account test uses class ranks 5 and 9 for tiers 3 and 5.
  It visits each installed action on the qualifying lists, supplying a
  verified book when required. All 30 eligible action identities expose
  both account types in at least one split. This is a binding test.
  No new complete spells are credited.
* Bard 5 / Warlock 1 uses Healing Word. Warlock 3 / Bard 3 uses Hold
  Person with DC 14. Each test pays from either pool, retries and
  undoes without changing the other pool. Wizard 5 / Warlock 3 readies
  Scorching Ray from Pact Magic. Release and Undo of release both
  preserve the prepaid cost. The first exhausted-account fixture omitted
  higher tiers, so the stale-version check fired first. Supply the
  complete version map and assert the specific account refusal.
* Inspect equal-tier choices, change source, correct counts and check
  a singleton alongside an unknown balance. In the narrow local view
  the first two buttons split a level number from its label. Giving
  account choices a wider minimum keeps each on a separate line.
  A live cast against a real party member is outside this check.

### Signed-in editor check

[Release 53093376135](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53093376135) published and activated 633661a4fb93.
The live receipt matched the candidate, readiness returned 200 and the anonymous identity probe returned 401.
Signed-in Players opened the saved PDF and editor for a disposable level-one Druid.
With a second class added in the draft, Thaumaturge and Magician gave Cleric 4 and Druid 3 cantrips.
Removing Thaumaturge yielded 3 and 3.
Both preparation limits stayed at 4.
Closed without saving and verified revision 1.
The editor still took several seconds to open.
This check establishes functionality only.

### Signed-in slot and level checks

[Retained choices](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53094726087)
and the [account selection release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53096690430)
were exercised with isolated records. The first Undo exposed a missing
level in the receipt and the request failed during service pressure.
The [label correction](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53101023353)
activated a2dfa41e10eb with matching staged and live images.
Readiness returned 200 and anonymous identity returned 401.
The label can show the tier only when the receipt carries it.
That presentation change does not explain the earlier HTTP 500.

In a one-actor practice encounter a Bard 5 / Warlock 1 cast Healing
Word on itself. Two rolls of 2 and 3 plus 4 raised HP from 20 to 29.
The independent choice left 0/1 Pact Magic and 4/4, 3/3, 2/2 shared.
Reload showed “Spent 1 slot”. Undo at revision 7 restored 20 HP,
the bonus action and every pool. Repeating with a shared level-one
slot saved revision 8. Reload showed “Spent 1 level 1 slot”, 29 HP,
bonus spent, Pact Magic 1/1 and shared balances 3/4, 3/3, 2/2.
Undo at revision 9 restored 20 HP, bonus ready and all four pools.
Only this spell and split were exercised live. Other actions remain
binding or isolated checks.

In Players, the saved Cleric 3 retained Thaumaturge and a complete
list of four cantrips and six prepared spells. Drafting Cleric 4
allowed five and seven. Keeping three original cantrips counted one
replacement and one new pick. Keeping two correctly reported two
replacements against a limit of one. The totals stayed the same.
Closing the draft left level 3, revision 1. Druid replacement limits
remain an isolated test.

### Slow sheet saves

A create request timed out and eventually completed in 631 seconds.
A second test left a committed graph identity without a saved sheet
after a release. The editor linked the PDF to that exact existing
identity. The linked save timed out in the browser and returned 200 on
the server after 154.7 seconds. Both records were verified before
accepting the readings separately. The server sampled full graph
materialization during the linked save. A timeout is an unknown
outcome. Check saved revisions and graph identity before retrying.
A roster display result cannot authorize a write.

### Equipment prerequisites

[All 258 magic-item headings](https://github.com/Drakosfire/RulesIngestion/pull/550)
compiled through the selector port. [The worker replay](https://github.com/Drakosfire/RulesIngestion/pull/551)
compared 789 observations including 56 unresolved for missing facts.
The 21 restricted definitions now carry evidence in the single catalog.
A successful recipient check does not create an active bond.
No item or spell changed execution status.

### Current character on save

At the save boundary, request all admitted classifications for the
exact ID selected or returned by character creation. The only accepted
set is the singleton player-character type. Filtering by desired type
would conceal conflicts. Recheck the World binding, head, source epoch
and support generation, then keep the existing owner and binding check
before appending. Never trust the picker, previous receipt or display
cache. Keep the full check for hosts without a supported pinned reader.

The fixture in test_combat_inventory.py compares both application
paths on the same 1,005 assertions. Exactly one scoped read per save
returned 2, 2, 0, 1 and 0 classification facts for duplicate, conflicting,
name-only, item and missing IDs. For a local timing check, repeat each
path on the duplicate case after one warmup. With no model, network
or database and 100 samples, median and p95 were 1.503 and 1.560 ms
for full presentation versus 0.010 and 0.011 ms for the scoped check.
This is a projection comparison only.

[Publication 53105286769](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53105286769)
staged the image but returned 502 during activation. The host rolled
back to e0bfdf725c05. After confirming the rollback and health,
[image-only activation 53106008353](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53106008353)
served 2440f78887e6 with the same published digest. Both receipts
matched. Readiness returned 200 and the anonymous user probe 401.

On a disposable linked Cleric, change both level fields from 3
to 4 in Players. Keep the recorded extra cantrip choice. Remove
one of four cantrips, add two and add one prepared spell. Check
the gain against the saved revision. It showed one replacement
of one allowed, one new cantrip and one new prepared spell. Save
once. Response started at 4,480.9 ms with HTTP 200. Revision 2
appeared in about 6.1 seconds and reopened at level 4 after reload.
A read-only check found exactly one row at each revision. This was
a revision of an existing sheet. The earlier 154.7 s save attached
the initial source to an existing character. These samples do not
estimate speedup or cover new character creation. The level-three
PDF was not certified as a level-four reading.

### Observed equipment capacity

[Compiled terms](https://github.com/Drakosfire/RulesIngestion/pull/552)
and [RulesEngine](https://github.com/Drakosfire/RulesEngine/pull/147)
separate who qualifies from space for one more instance.
[The replay](https://github.com/Drakosfire/RulesIngestion/pull/553)
compared 258 headings. The 140 required definitions have capacity
evidence. The 118 others do not acquire a requirement. At Rogue 12
and Fighter 1 the ordinary total is three. The earned Thief feature
at Rogue 13 raises the total to four and still blocks another copy.
The comparison includes all 240 single ranks and 25,080 ordered
two-track splits. All 616 increases also rejected a second copy.

Keep these checks offline until Buddy can report one actor's active
instances at an observed instant and resolve a focused rest, transfer,
prerequisite loss and termination. A sheet entry alone cannot prove a
current bond. A missing active list cannot prove a slot is available.
No new executable item or live grant is claimed.

### Observed instance lifecycle

[Gold](https://github.com/Drakosfire/RulesIngestion/pull/554) preserved
both page fragments. [RulesEngine](https://github.com/Drakosfire/RulesEngine/pull/148)
recomputes qualification and capacity before proposing a transition.
[The replay](https://github.com/Drakosfire/RulesIngestion/pull/555)
exercised 258 headings with 3,842 observations. The 140 requirements
each produced a start and a voluntary release, plus mandatory exits
for death, transfer and separation. All 21 qualified headings also
exercised prerequisite loss. The 882 unknowns were retained.
The live bundle has no new permission or item benefit.

### What the host must establish

The [inventory reader](../../apps/live_control_server/services/player_inventory/README.md)
scopes a sheet line to a revision. A GM observation can cover an entire
stack. A World identity establishes an entity, which may itself be a
stack. None alone establishes the same individual copy across time.

Start with a read-only comparison. Establish whether a reviewed, single
instance has a stable World identity, a supported definition and current
custody for the exact actor at the encounter time. Hold ambiguous stacks,
duplicates, stale revisions and conflicting observations separately.
Do not attach a bond by label, infer a free slot from a missing list,
or let a revision change move a bond to a new sheet line. Check two
indistinguishable items, a reorder, a split, an explicit handoff and
a missing history. Preserve transfers without changing past observations.

An actual write also requires a unique interval and evidence of focus,
contact, interruptions and any use for identification. An ordinary rest
recovery event cannot prove those facts. Preserve exact actor and item
identity through concurrent changes, replay, Undo and reload. Recheck
both owners on transfer. A curse blocks voluntary release. It cannot
overrule a mandatory exit. Use observed continuous separation, never
the sum of disconnected periods.

### Individual copy comparison

[RulesIngestion #556](https://github.com/Drakosfire/RulesIngestion/pull/556)
called the actual Players and Combat placement readers at Buddy #10524.
Two like-named World entities stayed distinct. An old sheet line did
not survive a reorder as evidence of the new line. During a session
handoff the start and end returned different custody. An encounter
without ordering could not choose between them.

A quantity of one may be the last unit of a stack. An explicit split
requires a fresh individual declaration for the new World entity.
A count can override the displayed state while the underlying custody
reports still conflict. Check both. Keep the physical token independent
of holder, revision and label. Scope it to the native World binding and
entity. Revalidate the actor, campaign, review version, sheet revision,
source and evidence at the encounter cutoff. A new holder needs a new
review. Neither a transfer nor custody alone establishes attunement.

None of the 43 installed action bindings identified any of the 140
required definitions. The worker accepted 140 synthetic starts and
rejected 140 wrong-copy attempts. The other 118 headings stayed
unspecified. The synthetic declarations, 25 refusal categories and
worker checks are offline results only.

Next give a reviewed individual a source reference in the shared
inventory observation. Derive available references from the compiled
relationships. Keep source identity separate from permission to use
an item. An unreviewed or unresolved copy must remain readable.
Retain the [interval and write requirements](#what-the-host-must-establish).

### Signed-in item references

[Main #10528](https://github.com/Drakosfire/DungeonMindBuddy/pull/10528)
and [serving #10529](https://github.com/Drakosfire/DungeonMindBuddy/pull/10529)
installed the [verified export](https://github.com/Drakosfire/RulesIngestion/pull/557).
The [release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53111657768)
staged and activated the same image on serving commit 04dab95e1f06.
From Players, expand Inventory, open a held World item and choose
Update item → Identify a single item. Signed-in verification found
258 choices, Staff of Healing on PDF page 245 and Bag of Holding on
page 212. Cancel returned to the existing entry. No party data was
saved. The save and placement checks used isolated fixtures.

[Reviewed copy replay](https://github.com/Drakosfire/RulesIngestion/pull/558)
replaced the earlier simulated declaration with Buddy's review code.
The two readers agreed on 258 synthetic handoffs. All 516 copies stayed
distinct in pairs with the same label. The worker checked 3,096 pairs
of source and printed class rank. Of the 252 restricted pairs, 40
established membership and 212 lacked decisive evidence. All 140
sources requiring attunement still had unknown capacity with an
incomplete active set. No benefit or permission changed.

Next use the installed heading and verified sheet evidence for a
read-only prerequisite check in the shared inventory. Reuse the Rust
recipient decision. A printed class can establish membership. It
cannot prove a spell source, another active bond or absence of other
qualifications. Keep the current card readable on unsupported sheets.
Do not request a worker decision on every reference during preload.

### Signed-in prerequisite check

[Main #10534](https://github.com/Drakosfire/DungeonMindBuddy/pull/10534)
and [serving #10535](https://github.com/Drakosfire/DungeonMindBuddy/pull/10535)
shipped in [run 53114760033](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53114760033).
Serving b756ab7ae490 staged and activated the same image. Public readiness
returned 200 and signed-out access returned 401.

The saved level-six Sorcerer displayed the class on the sheet. Players
also showed Accept reading for that revision. Selecting Staff of Fire
temporarily on a held World item left the class requirement unverified.
Pearl of Power asked for a spell source from a feature or trait. Cancel
restored the original item with the five-foot light and session note.
The disposable Sorcerer's sheet-only gear had no World reference picker.
No live positive match, new reading, saved observation or activation
was claimed. The positive checks used isolated fixtures.

[The baseline](https://github.com/Drakosfire/RulesIngestion/pull/559)
admitted every new source when two active copies of a different source
exceeded its limit. [The correction](https://github.com/Drakosfire/RulesEngine/pull/149)
kept individual instances addressable so a mandatory exit can still
resolve the conflict. [Both replays](https://github.com/Drakosfire/RulesIngestion/pull/560)
held all 19,460 conflicts and preserved all 140 valid starts. This
program is still offline.

### Goal for active item observations

Compare a reviewed copy with the items the GM reports active on this
actor at this point. Bind observations to one saved revision, World,
inventory evidence and fictional position. A complete inventory cannot
establish a complete active list. Require an explicit completeness
decision, including for an empty list. Reject duplicate identities and
stale comparisons. Use RulesEngine for limits and earned exceptions.
Keep qualification distinct from capacity. Use both inventory readers,
check all 140 requirements after the controls, exercise a nonstandard
limit, and preserve all 118 unspecified headings. Show the result on
demand, with no extra worker calls during preload. No writes, inferred
intervals, active grants or item completion credit in this comparison.

### Observed active copies

[RulesIngestion #561](https://github.com/Drakosfire/RulesIngestion/pull/561)
compared the same actor and reviewed copies through Players and Combat.
Use the catalog's source_family column for this population. Ten of
258 item headings also serve as action or trait evidence. Filtering
on kind alone would miss them. The 119 unconditional and 21 restricted
requirements produced 1,680 paired comparisons. Both runs rejected
2,240 stale or invalid submissions each. All 118 headings without a
requirement stayed outside this control. All 174 prior programs and
25,080 progression checks held. No new complete item.

[Server #10539](https://github.com/Drakosfire/DungeonMindBuddy/pull/10539)
and [card #10540](https://github.com/Drakosfire/DungeonMindBuddy/pull/10540)
share the authorized dated read. In Players select the campaign and
session. In Combat use a placed encounter. Open a reviewed individual
item and choose Check attunement slots. Closing the check or changing
the session discards the selection, even with a request in flight.
No active set or item benefit is saved.

With synthetic World custody at session 8, the rendered inventory sent
selections to Buddy's comparison code and the actual Rust worker using
the serving bundle. None attuned showed 0 of 3. List incomplete left
capacity unresolved. Selecting another Amulet of Health reached the
copy limit. The fixture supplied the inventory and transport. The
worker decided each result. The disposable placement test used main
because the serving branch predates its database launcher. Both the
service and the placement test matched byte for byte.

[Serving #10541](https://github.com/Drakosfire/DungeonMindBuddy/pull/10541)
activated 84beb4da9ea5 in [run 53118896176](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53118896176).
Readiness returned 200 and signed-out access 401. Signed-in Players
retained the dated custom item's light, consumption note and citation
without displaying an attunement control. An unplaced disposable
encounter correctly requested a position. No eligible reviewed item
was exercised in production. The positive checks above used fixtures.

### Placement review after a binding change

A live pinned encounter still showed the expected campaign and session.
Reopening the sheet and retrying both failed before item comparison.
A read-only comparison established a matching native World and a
different binding version. The saved position had a location, no event
and the expected earlier cutoff. This is not an equipment load failure.
A revision check prevents an older authorization from silently carrying
forward. The full placement picker also failed to load on that visit.

[Main #10543](https://github.com/Drakosfire/DungeonMindBuddy/pull/10543)
and [serving #10545](https://github.com/Drakosfire/DungeonMindBuddy/pull/10545)
use fresh, owner-authorized evidence on each review and submission.
Select all campaign, location and event classifications, then all their
names, competing classifications and timeline links. Recheck access,
source generation and revision. Keep the existing resolver. Test
changed support, duplicate edges, ambiguous locations, failed reads
and the absence of any write after a projection error. A saved
placement still requires explicit review. Retry cannot renew it.

[Run 53121046411](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53121046411)
activated ff70c1de47c8. Readiness returned 200 and signed-out access 401.
Signed-in review loaded the saved campaign, session, within-session
precision, location and earlier cutoff. Two similarly named locations
were distinct choices. After cancellation the sheet showed the new
placement guidance, kept printed gear visible and withheld World items.
No live placement or resource changed. This verifies the review path.
Restored custody after a live save remains unverified.

### Focused intervals from reviewed inventory

[RulesIngestion #562](https://github.com/Drakosfire/RulesIngestion/pull/562)
connected the observed copy set to the existing lifecycle port.
The worker, compiler and Buddy stayed frozen. Two process orders
agreed on 2,100 paired decisions. Both readers used synthetic
custody and a manual class witness. Of 140 requirements, 132
supported starting, retaining and releasing a bond with the
corresponding observations. Seven require evidence that a spell
comes from a feature or trait. One requires a species or a bond
with another item. All 140 still admitted mandatory endings for
death, confirmed replacement and sustained separation. A missing
positive qualification cannot establish its loss.

Project the worker's decision at the same position on the
shared card. Separate a focused rest from routine resource recovery.
Only an explicit observation can establish activity, interruptions,
contact, competing focus and prior identification. A voluntary release
also needs evidence about any block. Do not assume continuous distance
from endpoints. Preserve unknown outcomes, cancellation and exact
identities. Do not infer a saved activation, grant a benefit, spend
a resource or mark a completed item from an advisory decision.


### Checking an observed rest

[Server #10548](https://github.com/Drakosfire/DungeonMindBuddy/pull/10548)
and [sheet #10549](https://github.com/Drakosfire/DungeonMindBuddy/pull/10549)
use a single worker response for both capacity and the decision.
A complete list with space opens the option to check a short rest.
An observed active copy offers a check for continuation or release,
even when the rest of the list is incomplete. Editing or closing
clears the answer. The message describes the observation only.
The same actor, time, source and instance must still match on submit.

On the docked sheet a long option hid the identification clause.
The revised card puts the explicit confirmation in wrapping text
and pairs the two numeric fields. At desktop width the selector
and labels remained legible. In the local rendered fixture, the
actual worker accepted 60 minutes with sufficient starting HP,
rejected 59 and blocked an interruption. With lost contact it
asked about interruption first. Once the rest was confirmed
otherwise uninterrupted, it rejected the attempt. Do not treat
one adverse observation as an answer about another. Review also
caught contradictory worker replies. Verify the returned witnesses
and correlation without computing a second set of thresholds.

#### Reproduce the serving comparison

Use the [observed interval replay](https://github.com/Drakosfire/RulesIngestion/tree/b4787ef8b815dcc9f754c97c930487b89122876d/evals/semantic_lifting/srd_effects/composition/foundations/rank_observed_intervals)
and its controls and transfer results. Use the serving Buddy tree
at 16cc3df5 with RulesEngine 12b844c and the installed attack bundle.
In the same synthetic exercise, preserve both dated readers and the
printed actor. For each decision_cases entry, use the observed view,
first instance, complete list and active IDs in active_items.Observation.
Pass the intent, dead and confirmed no_replacement in check. Include
blocked only for release, separation only for active copies. Remove
id, actor, clock and focus from rest. The reader rebinds them.
Compare the returned check outcome and reason against the original
pair for the same source and case.

Each reader matched 132 starts, 132 continuations, 412 ends,
528 blocked and 616 unknown decisions across 140 headings.
Exclude the wrong-focus case because the server fixes the focus.
Exclude replacement because an independent actor is required.
All 118 other headings omitted the control. Neither the UI nor
the comparison grants a benefit. No catalog status changed.

[Serving #10553](https://github.com/Drakosfire/DungeonMindBuddy/pull/10553)
matched the reviewed executable changes and tests byte for byte.
[Run 53123289705](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53123289705)
staged and activated 780015e3545f with the same image ID. Readiness
returned 200 and signed-out authentication returned 401. Signed-in
Players showed the dated custom item, its light, consumption note
and source without an unrelated slot prompt. Combat retained the
placement warning, withheld World items and kept printed gear.
No live inventory or encounter changed. A positive check on an
eligible reviewed production item is still unverified.

### Earned item prerequisites

[Buddy #10556](https://github.com/Drakosfire/DungeonMindBuddy/pull/10556)
supplies the same actor facts to the item card and the slot and rest
checks. A saved class rank may earn a fixed spell. A subclass grant
requires the explicit saved branch on a manual sheet. An accepted
PDF class field alone cannot supply that branch or extra capacity.
The slot check can also use a different selected active instance.
Possession, slot balances and the focused copy cannot satisfy that
second observation.

The narrow local sheet used a synthetic inventory and the installed
worker. Pearl of Power named Druidic and Speak with Animals. Dwarven
Thrower asked for evidence. Selecting the Belt of Dwarvenkind as the
only active item showed one occupied slot and named the Belt. With
5 starting HP, 60 minutes and no interruptions, the focused rest
qualified without saving a bond.

#### Replay against earned sources

Take the two input and result pairs from the
[registered comparison](https://github.com/Drakosfire/RulesIngestion/tree/30262a3aed6f62ac5bd57bf0e2e81eecfe10216c/evals/semantic_lifting/srd_effects/composition/foundations/rank_earned_recipients).
Use the same worker and both dated projections. Follow project through
construction of the observation, then call active_items.compare
directly. Do not add any facts to the worker request. Match check.outcome
against after for each heading and link. Require a witness exactly when
before and after differ. For the 118 omitted headings require no view.

Each reader matched 462 starts and seven unknowns. Of the starts,
132 already had sufficient evidence, 329 used an earned grant and
one used an active item. Each of seven spellcaster items saw all
47 links across ten features. Several links can be earned at once.
The sheet names one verified example. A Wizard with no verified
grant stays unknown. These cases prove neither every spell origin
nor a mechanical benefit. The single catalog retains its prior
completion counts.

[Serving #10558](https://github.com/Drakosfire/DungeonMindBuddy/pull/10558)
at 9c3951d7 retained all 1,820 prior decisions per reader. The seven
runtime and test files match main. The same test classification
was inserted into the serving manifest. No worker pin changed.

[Run 53126354700](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53126354700)
staged and activated c7719dc48251 with the same image ID. Public
readiness returned 200 and signed-out authentication returned 401.
On a level-six Sorcerer still offering Accept reading, selecting
Pearl of Power in the editor requested a feature or trait. Cancel
restored the original five-foot light, consumption detail and session
note. Old Bath House revision 328 showed the changed World link and
27 sheet entries. No placement, item or party record changed. The
positive cases are isolated fixture evidence only.

### Dated bond replay

[RulesIngestion #564](https://github.com/Drakosfire/RulesIngestion/pull/564)
matched five decisions for each of 140 requirements on both readers.
The serialized submission passed after rebuilding the same view.
Moving it between Players and Combat was rejected. Each view carries
different context. A durable record must preserve the copy, source,
actor and position independently of that submission token. A transfer
withheld the reference in both views. That does not establish whether
the previous bond ended. A correction must leave earlier evidence
available without silently reusing it as a later fact.

### Recording a dated list

[Reader](https://github.com/Drakosfire/DungeonMindBuddy/pull/10560) ·
[Writer](https://github.com/Drakosfire/DungeonMindBuddy/pull/10564) ·
[Shared sheet](https://github.com/Drakosfire/DungeonMindBuddy/pull/10565)

In Players, choose the campaign and Through session in Filters. Open
one reviewed copy and check the current list. It starts from the
last supported report. Confirm the complete set or correct the
selection first. A qualifying rest offers Record attunement. A verified
end offers Record end. The comparison itself has no side effects.
Open the same session to undo its latest standing decision. A later
standing decision leaves earlier sessions inspectable. Combat can
check the same copies but has no save controls.

The owner route reconstructs a fresh selection from admitted records
and rechecks the installed worker. Both views pin the actor, reviewed
copy, source evidence, campaign and session. An exact retry returns
the original version. Uncertain delivery asks the GM to reload.
Undo appends a correction. The first implementation rechecked the
focused copy only on save. Undo can restore other active copies.
Check every restored claim under the same lock as the journal append.

Run the managed inventory and owner route tests and the shared UI
inventory suite. With the installed worker on PATH as buddy-attacks,
use the disposable App database for
`test_dated_attunement_save_release_retry_and_undo` in
`tests/application_state/test_player_inventory_postgres.py`. Verify
the test ran. Its two characters, conflict, duplicate requests, Undo and
later sheet revision exercise real storage. The World records are
fixtures. A separate narrow browser fixture with an in-memory journal
exercised the Druid and Pearl of Power through start, reload, observed
death and Undo. Never use that as production-write evidence.

For the release check, use the five control and 253 transfer inputs
from [the dated replay](https://github.com/Drakosfire/RulesIngestion/pull/564).
Keep the scenario's reviewed copies, class selections, starting
active set and session 8. Rebuild Players and placed Combat from
the same serialized journal after each write. Retry each operation
unchanged. Check the active list after start, voluntary release
and Undo. Session 7 excludes the start. Session 9 withholds the
list after the handoff. The installed worker and both readers agreed
for four controls and 136 transfers. The other 118 offered no slot
check. Storage and authorization were substituted for this population
check. No spell or item status changed.

A saved list is a report at a fictional position. It proves neither
continued possession nor wear. Bonuses require separate evidence,
including whether the recorded statistic already includes them.

[Release #10566](https://github.com/Drakosfire/DungeonMindBuddy/pull/10566)
activated 1322a8a50320 in [run 53130404838](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53130404838).
Staging and production matched. Readiness returned 200 and signed-out
identity returned 401. Signed-in Players showed the five-foot light
and consumption note in the Session 5 read-only view without a bond prompt.
The linked encounter at revision 328 still requires World placement
review. Its 27 sheet items remained readable. No party record changed.
The positive write and correction checks used isolated fixtures only.

## Comparing equipment bonuses

[Shared reader](https://github.com/Drakosfire/DungeonMindBuddy/pull/10572) ·
[Sheet control](https://github.com/Drakosfire/DungeonMindBuddy/pull/10574) ·
[Replay](https://github.com/Drakosfire/RulesIngestion/pull/567)

At a dated position open a reviewed, individually held item in Inventory.
Confirm the complete current attunement list including that copy. Equipment
bonuses asks for the relevant observations and which adjustments are
already on the sheet. Select a choice again to clear it. Check bonuses
compares AC with the printed value and shows the change to saves and
checks. Neither the saved attunements nor possession alone establishes
wear. A result expires with this comparison. It changes no rolls.

Cloak of Protection was the control. Ring of Protection, Stone of Good
Luck and Bracers of Defense used the same installed logic. Of 258 headings
the other 254 lacked a complete supported modifier program. Each reader
checked the four individual sets, all ten allowed pairs and triples,
14 already-included cases, 28 missing facts and 28 stale requests.
The population trial used simulated storage and the installed worker.
Keep the catalog unchanged for this comparison.

Reproduce with the pinned replay, the focused inventory tests, the
owner route checks and the shared sheet tests. Verify at 355 and 960
pixels with the real worker and a disposable worn cloak. Printed AC 12
became 13 in the comparison and the save adjustment was +1. The control
fits both widths. Confirm that clearing the printed basis leaves the
wear choice intact. Ship the paired items and binding manifests together
with [the compatible worker](https://github.com/Drakosfire/RulesEngine/pull/151).
An items-only update passed the isolated trial but failed full startup.
Retain the crossed-pair rejection tests.

[Release #10575](https://github.com/Drakosfire/DungeonMindBuddy/pull/10575)
activated 091b57deb022 in [run 53134844642](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53134844642).
The staged and live digests matched, readiness returned 200 and anonymous
identity returned 401. Signed-in Players showed the mushroom light and
Session 5 note without an attunement offer. Old Bath House revision 328
showed the placement warning and 27 printed items. No World link or
party data changed. The positive comparison used isolated inventory.

### Placed equipment in Combat

Players keeps the read-only comparison. In a saved, placed standard
encounter, open Inventory and expand an item’s attunement check. Confirm
the complete set, then open Equipment bonuses. Specify use and whether
the printed numbers already include each source. Check bonuses stays
read-only. Apply in Combat appears only after a resolved comparison with
applicable sources. Replacing the set replaces all its contributions.
Changing a choice discards the offer.

The summary sits immediately above Inventory and wraps on narrow sheets.
Clear bonuses is available even after a custody change. The curved arrow
undoes the latest equipment change on its saved revision. The sheet stays
open and no new modal or global toolbar is needed. The tracker shows
effective armor. Enter printed check and save bonuses. The worker uses the
difference that still applies on that roll. A stale source hides the
affected total and requires correction or clearing. Players and the World
remain unchanged.

In an isolated browser with the installed worker, the cloak changed 14 AC
to 15 and added one to saves. Clear restored 14 and Undo restored 15 at
355 and 960 px without horizontal overflow. A pale hint on paper needed
the surrounding text color. Keep the use questions on separate lines from
the printed basis at narrow widths. See [the full transfer replay](https://github.com/Drakosfire/RulesIngestion/pull/568).

#### Release and recovery

The serving branch needed the change ledger reader before it could save
a new contribution. [Compatibility release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53140143868)
86d98a1c is the rollback target. Preserve the guest-play-media-documents-serving
mode and document digest from that run. [Equipment release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53140700329)
a5113dbd matched its staged digest, returned 200 on readiness and 401 on
anonymous identity. The reviewed serving head passed 177 UI, 212 service,
nine database and two access checks.

On a signed-in disposable encounter the old World reference withheld
equipment. Reconfirming its existing campaign and session without adding
a location restored inventory. All twelve actors survived reload. The
Fighter had five sheet items, zero World items and no bonus offer.
An unplaced encounter asked for placement. Neither check exercised a
positive World bonus. Do not treat refreshing a test encounter as authority
to reassign a campaign encounter.

During review, checking only the saved revision missed a changed World
reference. Invalidate the displayed total on refresh even when the revision
is unchanged. Check again for delayed rolls. In isolation a printed total
of 8 plus one failed the DC 10 concentration check and 9 plus one passed.
