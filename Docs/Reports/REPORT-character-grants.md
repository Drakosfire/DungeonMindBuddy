# Source grants and recovery

[Research and reproduction](https://github.com/Drakosfire/RulesIngestion/tree/713e27ce83c16cef0c72c76a6f240953e142046a/evals/semantic_lifting/srd_effects/composition/foundations/grants) · [Single catalog](https://github.com/Drakosfire/RulesIngestion/blob/main/evals/semantic_lifting/srd_effects/catalog.csv)

## Run it at the table

Use a saved standard encounter with a fictional placement and a current,
accepted level-one sheet. Open the actor’s sheet and choose **Abilities**.
Players shows the same capability, sources and balances read-only. In Combat,
**Uses & recovery** lets the GM enter an observed count, start an unknown
account full, correct a count or record completion of a rest for that actor.
Refresh uses after a change in a different encounter. An unknown balance
blocks a debit. A rest cannot grant another action this turn.

- Fern, a Forest Gnome Druid, has two sources for Speak with Animals.
  One route pays a level-one slot from the shared slot account. One pays
  a lineage use. The ritual requires the GM to confirm the additional
  ten minutes of continuous focus. It costs neither stock. All three
  spend the relevant turn action and end Hidden. The resulting effect
  lasts 100 rounds. The GM handles actual speech and audibility.
- Rowan, a Fighter, enters only a d10 result for Second Wind. The worker
  adds one and caps the gain. It uses a bonus action and one use.
- Tor, a Barbarian, attests to being outside heavy armor. Rage pays one
  use and a bonus action. End the marker manually. Duration, resistance,
  damage, extension and restrictions are still manual.
- A short rest gives Rowan and Tor one use each, bounded at two. A long
  rest fills all covered accounts for the chosen character. Recovery
  applies to this profile’s accounts only. It does not simulate sleep,
  party-wide resting or every other effect of a rest.

## What changed

The trusted host selects grant predicates from the saved class, total
level and species on a PC revision with an accepted reading. The program
supplies the accounts, prices, resulting effects and recovery amounts.
The shared crew transfer runs offline. The production binding is per
character in a native World, separate from encounter-local turn receipts.
A new encounter never establishes full stock. This profile does not
project higher levels, class combinations or arbitrary species aliases.

Persist the request identity, qualifying witnesses, occurrence, placement,
round and mechanical cursor with the before/after receipts. Recheck the
sheet and latest sequences under the Players lock. Compare-and-swap the
entire encounter. Exact retries of the current operation return the saved
result. Undo appends compensating pool sequences only if all affected
receipts are current. Historical placement describes where a GM recorded
a change. It does not reorder writes in other encounters.

Several failures informed the implementation. A stale high balance from a
higher-level sheet must remain correctable. Unknown and zero differ.
A verbal spell still has to close Hidden on a non-attack route. Match undo
to the exact revision as well as the operation identity. The prepared
sheet cache needs its own refresh after another encounter spends stock.

## Evidence

[Backend #10117](https://github.com/Drakosfire/DungeonMindBuddy/pull/10117),
[sheet #10121](https://github.com/Drakosfire/DungeonMindBuddy/pull/10121)
and [serving #10119](https://github.com/Drakosfire/DungeonMindBuddy/pull/10119).
Independent review cleared 27f471d, d010301 and 52cab4a after fixes.
The generated recovery schema and component tests travel with the changes.
Use forward recovery from the first write. A pre-release reader rejects
the new optional receipt fields.

Build the pinned RulesEngine controls worker and set BUDDY_ATTACK_WORKER
to the absolute attacks executable. Run the following focused checks from
the Buddy checkout with locked dependencies.

```sh
python -m pytest -q tests/test_funding.py tests/test_combat_recovery_schema.py tests/test_activated.py tests/test_standard_actions.py tests/test_immediate_attacks.py
cd apps/live-control-ui
npm run typecheck
npm test -- src/players/Funded.test.tsx src/players/Immediate.test.tsx src/players/Inventory.test.tsx src/combat/AttackCast.test.tsx
```

66 backend checks, 116 UI checks and TypeScript passed. At 340 CSS pixels
the isolated forms fit their available width. The disposable App PostgreSQL
clone passed test_persistent_recovery in tests/application_state/test_funding_postgres.py.
The isolated test launcher strips ambient worker settings. The run used
a task-local pytest wrapper setting BUDDY_ATTACK_WORKER in the test process
before importing the case. Verify a pass rather than a skip. Recovery in
encounter A, debit in B, stale undo refusal in A and compensation in B
were exercised against persisted receipts.

## Production verification

[Publication](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52629720502)
and [activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52630266356)
served revision `691cbd9f76b858df5be68d9b4564b10e6c5937ae` with digest
`sha256:02bceeb1860202be92b73d68a5555d41f6a4f1009c91815511f6efbdab0cfd0c`.
Readiness returned 200 and the signed-out identity check returned 401.

The signed-in check used three disposable level-one sheets in Grants A
and the same Fern in Grants B. Repeat on fresh test records. Saved balances
belong to the character across encounters.

1. In B, a completed long rest established two lineage uses and two slots.
   Cast with lineage. Undo restored both the action and the use. Recasting
   left one lineage use and two slots. A opened with those counts.
2. In A, Fern paid a slot. Both balances then read 1/2. Rowan corrected
   Second Wind to one use, entered 7 and healed from 6 to 12 HP at the cap.
   Uses fell to zero. Short rest restored one and long rest filled both.
   The bonus action stayed spent through both recovery events.
3. Tor's long rest returned a browser fetch error. Reload showed the
   committed rest at revision 12, up from 11, with two uses. No resubmit
   was needed. The cause of the lost response is unknown. Check the saved
   revision after a transport failure before issuing another command.
   Rage saved at revision 13, leaving one use, a spent bonus action and
   a manually removable marker.
4. Back in B, end the prior effect and advance the turn. Confirm the test
   ritual. A fresh effect appeared and the action was spent. Both balances
   stayed at 1/2. Players showed the same balances, both grant sources and
   all three payment routes together.
