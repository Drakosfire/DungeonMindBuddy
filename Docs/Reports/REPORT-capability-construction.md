# Character capabilities from independent grants

[Goal](../Roadmaps/ROADMAP-combat.md) · [Registration](https://github.com/Drakosfire/DungeonOverMind/pull/655) · [Gold input, replay instructions and results](https://github.com/Drakosfire/RulesIngestion/tree/0adc8ccf80bc3d897934e58decc55bfb573acd1a/evals/semantic_lifting/srd_effects/composition/foundations/capabilities) · [Single catalog](https://github.com/Drakosfire/RulesIngestion/blob/main/evals/semantic_lifting/srd_effects/catalog.csv)

## What transferred

A grant answers who may act and which choices they made. A program describes
what happens. A price identifies whose account pays and how it replenishes.
Keep effective level separate from quantity spent. A free level-one cast
still produces a level-one effect. A bonus action can pay for multiple
consequences in a single transaction.

1. RulesIngestion #366 discovered typed sources and compiled the prior
   choices plus Ash. Removing required relationships refused construction.
2. RulesEngine #102 and #103 composed prices, lifetimes and common programs.
   Resolve damage components against their own defenses then allocate
   once. Two HP transitions could incorrectly count the same hit twice
   at zero HP.
3. Buddy #10133 bound accepted level-one facts, shared Players and Combat
   presentation, action economy, atomic receipts, recovery and undo.
   Match the selected list to its own ability header. Missing, conflicting
   or duplicate evidence must never expose the whole list.
4. With compiler b8aaf55, engine ca566eb and Buddy 3b7e9c14 frozen,
   RulesIngestion #367 supplied three source declarations. Buddy #10135
   changed only the generated release and digest. Independent review
   cleared the final runtime, data pin and combined serving port #10136.
   Two gated runs produced identical output. The release has eight sources,
   twelve distinct programs and eighteen alternative definitions.

The twelve-character replay exercised **13 spell selections across seven
spells** with 18 actor payment routes. Ash supplied one selection. The four
Magic Initiate actors supplied twelve more. Kes supplied a separate action.
These counts describe opportunities on the sheets. The single catalog
still records 165 constructed, two partial and 172 held spells.

## Reproduce

Use the linked Gold study for the compiler, worker and accepted-fact
replays. Check the release digest against
`953de90bcfc8d44a6e88a865b7cd8778dd29645d200844abf44543c7c8ecdf49`.
With the pinned attacks worker in BUDDY_ATTACK_WORKER, run from Buddy.

```bash
python -m pytest -q tests/{test_funding,test_item_actions,test_immediate_attacks,test_combat_illumination,test_combat_attacks,test_standard_actions,test_live_attack,test_paid_attack,test_combat_recovery_schema,test_activated}.py
cd apps/live-control-ui
npm test -- Funded StandardActions Immediate Inventory AttackCast ongoingEffects validateCombatRecovery --isolate
npm run typecheck
```

206 backend tests, 213 isolated UI tests, typecheck, 106 Rust library
tests with controls and 12 catalog tests passed. The combined UI run
showed inventory state after teardown. Use isolation for this reproduction.
Keep new persisted fields optional for previous encounter snapshots.

- Ash used either account for the same maintained effect. Tests covered
  weapon and unarmed hits, critical dice, tracking, a new target after
  the first dropped to zero, retained duration without another payment,
  concentration loss, expiry and undo.
- Brin selected Fire Bolt, Light and Mage Armor. Lyra, Vesper and Rime
  selected Guidance, Sacred Flame and Guiding Bolt. Rime's short rest
  refreshed the Pact slot independently of the feat.
- Kes paid one charge for Dash and temporary HP. Test keeping four or
  taking two. Preserve the retained source's expiry. The initial replay
  missed long-rest expiry and replacement. Review caught both before
  the final freeze and repeat.
- Fern, Rowan and Tor retain their previous choices. Pip, Ember and Mira
  receive no new grant. See [previous controls](REPORT-character-grants.md).

These are tested level-one selections. Other lists, retraining, later
progression, full Rage automation and applying the extra damage to
unrelated spell attacks remain outside coverage. Use an unattended
object for Light. End Mage Armor when armor is donned. The GM supplies
distance, visibility, willingness, physical rolls and other table facts.

## Production verification

[Publish and activate](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52640303756)
served `eb82f1a7506e5faa463a31c5a0c586fdb440baa5` with registry digest
`sha256:3e174fa70780e0d542cd5d4c3dfcfafdfc144c6a4bb1c329809d68f081578b48`.
Public readiness returned 200 and signed-out current-user returned 401.

Six disposable accepted level-one sheets and the separate Elderwyld
encounter **[TEST] Level 1 · Grant choices** remain for inspection.
Use a saved encounter with a fictional placement. Open the character
sheet, expand **Abilities** and use **Uses & recovery** only on test
records. Expand again after a saved change if the sheet collapses.

1. Ash started at 2/2 on both accounts. Marking Vesper at 20 feet
   spent the bonus action and one Favored Enemy use. Both slots remained.
   Concentration was active, the target carried the mark and Track showed
   600 rounds with Perception and Survival. Undo restored both balances
   and cleared concentration in revision 8.
2. Kes went from two uses to one in revision 11. One bonus action gave
   60 feet of available movement and two temporary HP. The HP survived
   the turn change. Players displayed 1/2 with no Use control.
3. All four feat holders showed their three expected choices in Combat.
   Rime cast Guiding Bolt against Brin with a Pact slot. A roll of three
   missed. The slot went to 0/1 and the feat stayed at 1/1. A short rest
   restored the slot while the action remained spent in revision 15.

The browser reported intermittent connection failures, including an
inventory warning. Ash's undo had already committed despite a fetch error.
The first Kes submission returned HTTP 503 and revision 10 still had both
charges after reload. Reopening and submitting once succeeded. Check the
saved revision and balances before retrying. These observations do not
establish the cause of the transport errors. The exhaustive payment and
consequence comparisons above were offline.
