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
