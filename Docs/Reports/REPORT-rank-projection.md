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
