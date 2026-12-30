# Accepted character capabilities in Players and Combat

A spell's presence on a list, an actor's right to use it and the ability to
pay right now are separate decisions. The same is true of owning a weapon,
training with it and having selected its mastery.

## What shipped

1. [Gold and compiler](https://github.com/Drakosfire/RulesIngestion/pull/391)
   link list, ability and training evidence. [Progression](https://github.com/Drakosfire/RulesIngestion/pull/392)
   supplies level-one proficiency and slot capacities. Reopen the graph before
   compiling. Preserve the source of each occurrence.
2. The [worker](https://github.com/Drakosfire/RulesEngine/pull/105) qualifies
   immutable relationships and uses ordinary attack and effect primitives.
   [Pin the corrected table](https://github.com/Drakosfire/RulesEngine/pull/106).
   A first review reproduced an impossible ninth-level payment. Requiring
   the full slot header set closes that gap.
3. [Players and Combat](https://github.com/Drakosfire/DungeonMindBuddy/pull/10178)
   share the accepted revision. Players shows a sheet match on inspection.
   Combat gates Cast by encounter state and checks under lock before spending.
   Qualification may be reused. Revision, balances and payment authority
   must be read again. Class, species and feat sources can coexist.
4. [Equipment](https://github.com/Drakosfire/DungeonMindBuddy/pull/10179)
   joins selected training to the actual ready item and ammunition.
   Nick needs a distinct Light weapon. Vex must retain the attacker and
   target. Sap affects the target's next qualifying attack. Keep the
   expiration anchor across saved turns. Regression tests cover the
   extra Action charge and lost expiry boundary found in review.
5. The [frozen replay](https://github.com/Drakosfire/RulesIngestion/tree/d54093c/evals/semantic_lifting/srd_effects/composition/foundations/binding)
   and [single catalog](https://github.com/Drakosfire/RulesIngestion/blob/main/evals/semantic_lifting/srd_effects/catalog.csv)
   record the twelve builds. The binding_proof column covers 33 spell
   definitions and four weapon definitions. Existing admission is unchanged.
   The 339 spell definitions still divide into 165 constructed, 172 held
   and two partial.

**Measured** · All 12 builds replayed on frozen code. Of 64 spell occurrences,
26 bind through class permission, including all six previous class holds, and
15 match funded grants. Another 15 remain inspection only, six lack a complete
Gold program and two are book entries. All 11 chosen weapon masteries resolved
in isolated strike tests. We carried 913 other verdicts forward. The single
catalog links these observations without promoting any spell.

These are 75 fresh occurrence checks among 988 obligations. Only the
separate transaction controls assert actual cast outcomes. The six newly
bound entries span five spells because Cure Wounds appears twice.

## Reproduce

Use the frozen replay instructions above with Buddy b8c9d3d0, the installed
attack_bundle and BUDDY_ATTACK_WORKER built from RulesEngine c286e794.
With the repository's test dependencies in the active environment run

```bash
python -m pytest -q tests/test_cast_permissions.py tests/test_equipment_selection.py tests/test_equipment_recognition.py
```

Inspect the six transfer transactions for stale revisions, refused payments,
repeated requests, saved outcomes and Undo. Compare printed attack totals
against training. Check two instances separately, spend the arrow, revisit
the turn and verify the one-roll modifier expires or is consumed once.

The party replay constructs positive form evidence and supplies host
statistics and gear separately. For live reproduction use one disposable
PDF per build. Put the same values into the fields read by
[importSheet](../../apps/live-control-ui/src/players/importSheet.ts).
Use CLASS  LEVEL with two spaces, ProfBonus, the ability scores, spell
source, reference, spellPreparedN and spellSlotHeader1. Put selected
weapon names in weaponMasteryN, printed lines in the weapon fields and
quantities in Eq NameN. Compare the PDF with the draft, save a **new** PC
and accept revision one. Do not change a campaign character for this test.

Only supported evidence layouts qualify. Missing or conflicting choices,
later progressions outside the tested domain, unprepared entries and
unsupported mastery consequences do not acquire permission from a name.
The supplemental ordinary slot path cannot authorize Pact payment.
No claim here about unrestricted character sheets, every subclass or
all legal level-one configurations.

## Release and signed-in check

[Serving PR](https://github.com/Drakosfire/DungeonMindBuddy/pull/10180)
carried the two reviewed changes onto serving parent dfe455eb, regenerated
the serving recovery schema from that branch's models and aligned test
classification and assertions. Main and serving runtime changes received
independent review after corrections. Main checks passed. The serving
selection passed 241 backend tests with one skip, typecheck and 218 UI
tests. Run UI tests in an isolated tree. A symlinked dependency tree
caused three suites to fail collection before that correction.

[Run 52678787780](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52678787780)
activated ed59a55705f5f77f94a653e812e886f9af81423f with digest
`sha256:e03a4c54a0bc182bd1a998abd0668ee0715f30fb25660730b65c0d7e5c9f51f9`.
Live and ready returned 200, anonymous current-user returned 401 and the
hosted SPA checks passed. A fetch failed around activation. Reloading
recovered. Initial roster reads and saves sometimes took tens of seconds.

In Elderwyld select **[TEST] Level 1 · Automatic binding**. The twelve
**[TEST] … - Bind** characters were created from synthetic PDFs. Placement
follows the other test encounter at Campaign 2, Session 32 with no earlier
inventory. Old Bath House and the live party were untouched.

- Revision 5 showed all eleven chosen properties across Rowan, Pip, Tor,
  Ash and Ember. Rowan rolled 13 then 1 with Mace. Revision 6 showed Sap
  and Pip at 6/10. Undo removed Sap and restored 10/10 in revision 7.
  Reload confirmed both.
- Ember offered Bless and Cure Wounds. Initialize two disposable slots.
  In the test assume the target is in range and components are available.
  Cast Bless on Pip. Revision 13 reported one slot spent and showed
  the source and recipient. Undo cleared Bless at revision 14. Reopening
  the level selector showed 2/2 left.
- Revision 16 offered Fern Poison Spray, Cure Wounds, Healing Word and
  Longstrider. Poison Spray opened targeting. Speak with Animals retained
  Forest Gnome and Druidic sources. No live casts were made from the
  other five recovered occurrences.
- Use [sheet timing](https://buddy.dungeonmind.net/combat?world=elderwyld#sheet-timing).
  Wait for the saved encounter to warm, then open each document icon in
  turn. Twelve manual switches at revision 5 reported 14–16 ms, then
  twelve at revision 16 reported 14–18 ms. Both passes showed zero
  later changes at sampling. The clock estimates the first paint
  opportunity. It does not measure network completion. During a separate
  immediate switch around the turn change to Fern, the display reported
  12 ms and later updates. Cast controls arrived after spell names.
  Do not extrapolate warm timing to a cold start or in-flight refresh.
