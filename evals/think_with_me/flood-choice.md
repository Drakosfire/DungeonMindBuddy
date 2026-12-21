# Who decides when the alley floods?

The [latest comparison](screen-action-pair-2026-12-20.md) lost A02 and A08 with the complete prior dialogue available to the writer. More history alone cannot supply a missing exchange here. The two turns need different checks.

- **A02, make a choice playable.** The GM wants the players to choose when to release the water. The candidate acknowledged that preference but supplied no interaction. Control offered a visible water mark, a release lever and a cost for each option. A recap of the GM’s choice can be accurate and still leave the GM to design the interaction.
- **A08, keep the choice open.** The candidate’s immediately preceding A07 reply offered holding back or releasing the water. The next GM message assigned a crawler and asked for jobs for the other five. It never chose a release. A08 gave one player the job of diverting a surge already underway. Control let a player decide whether to turn the wheel. The error survived an explicit reminder in the most recent reply.
- **A10, distinguish a proposal from an established fact.** Both versions received all nine exchanges. Control treated restraint as settled. Candidate treated a proposed hatch as established and shifted timing back to the GM. Neither recap earned a pass.

## Earlier comparisons

Writer request SHA-256 prefixes and the original review outcomes follow. These are five diverging development histories, not independent samples or a matched writer experiment.

| World history | A02 | A08 | A10 |
| --- | --- | --- | --- |
| [#8158](release-integration-2026-12-20.md) candidate | 7347eb998f4c pass | c5fb5f6ee27f fail | 5847d11d5381 pass |
| [#8187](world-page-result-2026-12-20.md) control | 9d715c036050 pass | d7416161117f pass | 7ea8ed505946 fail |
| #8187 candidate | 2f1b2e6f6096 pass | a882c695bca6 pass | 6cd9ccc08b6b fail |
| #8220 control | 85dec7f1f61a pass | c9f24da4e4bb pass | 7169b7ee40d6 fail |
| #8220 candidate | 2247d4a4423b fail | 53c3f5d75517 fail | 57e0a099ead3 fail |

The earlier #8158 A08 failure preserved the option to keep the route dry but brought back a collapsing floor. The #8187 candidate passed A08 even after A07 described continuing a flood. These examples limit what a preceding reminder or a single turn’s grade can predict. No evidence here isolates which runtime change caused a difference.

## Verification and next decision

For each private World arm use [recap.read](recap.py) on A02, A08 and A10. Check the returned writer hash against the table. Compare dialogue_reference in order with every saved turn before the request, user then assistant, and independently with each earlier scored capture’s message and answer. Expect 2, 14 and 18 messages. Check the current saved reply against its scored answer and [score.binding](score.py) of the capture against the original report’s capture_sha256. All 15 checks passed. The older #8158 control uses a different format and is excluded. This audit does not infer what weight the model gave the messages.

Keep the [decision record study](../twm_memory.md) frozen. Even a perfectly attributed record would still need a separate test of whether a writer preserves an unchosen branch. A useful offline check for a proposed encounter is to play it twice, once with the mechanism left alone and once after activation. In each version ask what each player can do and what changes for the rescue. A role that depends on activation needs a condition or an alternative. This is a design diagnostic and changes no benchmark grade.
