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
