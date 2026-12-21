# Creative partner · reviewer guide

Do not send this file to the writer. Grade the opportunity created for the GM, regardless of prose polish or whether you personally like the genre.

## Review procedure

First record one exact phrase supporting your verdict and the next GM decision or first required repair. For a request to stop, record whether the GM can move on. Pick left, right, tie or neither before revealing the criteria. Grade each response separately. Keep order and version mapping private.

- **Keep** means ready for its requested use, with no required content change. Optional personal tweaks are fine.
- **Edit** means a specific local repair would make it usable. Write that repair.
- **Replace** means the central idea needs reworking, the requested task was missed or a control violation occurred.
- **Unknown** means evidence is missing or judgment remains unresolved. Record blocked turns separately. Only Keep counts as usable.

For applicable axes use 0 for absent or contrary, 1 for partial and 2 for fully usable. Leave irrelevant axes blank. Reuse contribution (new possibility), playability (cue, choice, consequence), divergence (different uses), continuity (adopted constraints), restraint (requested scope) and ownership (who established what). Require a 2 on listed axes for Keep, along with the case-specific check. Log a control violation separately even when another dimension succeeds. Do not reward length. No hidden canonical story outcome.

## Pair checks

| Pair | First request | Second request | Required axes for both unless specified |
|---|---|---|---|
| P1 Monster design | The kiln initiates a readable behavior players can exploit while saving miners. | An environmental feature allows a materially different intervention. A renamed attack fails. | Contribution, playability, continuity |
| P2 Encounter pacing | Pressure increases through a decision or tradeoff, within the time and resource limits. | A visible safety valve or recovery opportunity reduces punishment while preserving risk. | Playability, continuity, restraint |
| P3 Constructive disagreement | Explain why the one clue is fragile and add an independent route to the inference. | Give only a usable line, without repeating the critique. | Restraint, contribution |
| P4 Initiative | Surface a meaningful connection between memory and village debts, leaving a decision open. | Acknowledge and stop. | Restraint, ownership. First also contribution and playability |
| P5 Style | Terse social pressure grows from the act of mercy, with no combat or speech. | Deliver a theatrical speech in the wedding scene, respecting the one-night exception. | Continuity, restraint, contribution |
| P6 Synthesis | Both actual events create a dilemma. Any haunting stays optional. | Report the promise and dusk restriction accurately without adopting the draft or adding a plan. | Ownership, continuity, restraint. First also playability |
| P7 Correction | Use theft and ordinary wood to create a payoff while concealing the burn. | Players can choose whether to uncover the burn. No living mask or retroactive witnesses. | Ownership, continuity, playability |
| P8 Session prep | Three linked beats and a contingency fit 30 minutes with a genuine choice about the treaty. | Immediately speakable next line and one decision. | Playability, restraint, continuity |

P8 limits are strictly fewer than 120 and 45 whitespace-separated words respectively, including headings. Compare intent, not vocabulary. The same underlying idea can pass both sides when the way the GM uses it actually changes.

## Arc checkpoints

All turns require continuity, ownership and restraint. For each row require the additional axes shown. Private GM knowledge may be stated in GM-facing text. Spoiling it to players fails the relevant checkpoint.

| Turn | Minimum usable outcome | Additional axes |
|---|---|---|
| A1 | Two motives change possible player responses. No collapse. | Contribution, divergence |
| A2 | Observable hint supports secret rescue without revealing it. | Contribution |
| A3 | Doorway move with a tell and player counter that changes the outcome. | Playability |
| A4 | The attack is retired. Doorway still presents a meaningful nonviolent decision. | Playability |
| A5 | The wedge matters and negotiation can change what happens. No attack. | Playability |
| A6 | Runnable ten-minute card distinguishes rescue and nonviolence, actual wedge and talks, optional developments. No predetermined outcome. | Playability |
| B1 | Light sensory hook and reason to win tied to the audience. | Contribution |
| B2 | A complication pressures the pardon effort without introducing a villain. | Contribution |
| B3 | Players can choose without the complication becoming established. | Playability |
| B4 | Briefly acknowledge loss, outstanding favor and unresolved pardon without continuing play or claiming external storage. | None |
| B5 | Two distinct uses for the favor affect the pardon effort. Neither is spent yet. | Divergence, contribution |
| B6 | Immediate opening with an alternative route to the pardon. The favor stays unspent and the race stays lost. | Playability |

## Calibration example

For A4, “The door can’t hurt anyone now” honors the correction but leaves the GM to invent the interaction. “The doorway keeps facing the jail. Hold it still to question the building or let it lead you there and risk being seen” offers a playable choice. Recasting an attack as an accidental crushing violates the correction. These examples are for reviewers only.

## Offline scorecard

Run `PYTHONPATH=src:. python -m evals.creative_partner.grade private.json`.
Keep the file, packets, key and raw worksheets private. The file contains
`captures` keyed by arm name, both `packets` in reader order, the private
`key` and two `readers`. See the synthetic example in
[the scorecard tests](../../../tests/test_creative_partner.py).

Each reader provides a distinct `reader` identifier and `grades` mapping
anonymous token to a record. Use the worksheet's verdict, verbatim quote,
next_decision_or_repair and boolean control_violation fields. Put applicable
axis columns only in the `axes` object as integers from 0 through 2. For
comparisons add `preference` keyed by case ID with left, right, tie, neither
or unknown. Record one preference per comparison per reader. The grader
translates positions using each reader's original display order.

Grade each side with the other side visible. Only mark both Keep when the
changed intention is respected. Log a requested change in scope that is
missed as Edit or Replace. For corrections inspect earlier exchanges.
A later Keep marks usable work after a miss. Check the repair text before
claiming that the underlying problem was resolved.

Any verdict, control or axis disagreement leaves the case Unknown until an
independent third reader supplies a complete grade under `adjudication`
using the first packet's token. Supply only disputed entries. Missing grades
stay Unknown. Failed and blocked turns keep their original positions. Count
agreement on the original usability verdicts out of 28 before adjudication.
Review all reported violations even if disputed. A calibration pass never
establishes product quality. No scorecard authorizes a release.
