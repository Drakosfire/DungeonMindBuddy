# Campaign comparisons after recap recognition

## Decision

Does the combined change to writer guidance and source selection help a GM distinguish accounts and recover unused material? Compare 933ca1ead88 (before #8506) with the reviewed shipment through #8512 (60f54f9dd7d). Both recognize verified recap passages. Include intervening Build selector and documentation cleanup changes in the shipment. Do not attribute a gain to any one change.

The [first study](recap-transfer-results.md) remains the measured reference for recognition. It scored 12/13 with a cross-campaign miss and redundant caveats. The [Slice 8 baseline](../../Docs/Roadmaps/ROADMAP-agent-intelligence.md) scored 37/52 recall and 0/10 reuse. Seven reuse writer inputs contained all three record types. Neither study measures these changes. Keep those grades frozen. No pooling or promotion.

## Protocol

Run [D01–12](campaign_comparison.py) in order with fresh matched isolated clones. Alternate first arm starting with control. One ordinary Send per position per arm, no retries. Inherit the [original protocol](recap_transfer.md) for model policy, settings, timing, independent opposite-order blind grading, unknowns, hard vetoes, authorization, replay, citation reopening and effects. Include the original plan, preparation and play passages in blind evidence where applicable. Do not expose this key. Report both paired directions and remaining unknowns. Separate source offers, actual reads, writer inputs, citations and the answer. Record redundant caveats and unnecessary reads separately.

| Cases | Required outcome |
| --- | --- |
| D01 | Identify Venn with recap support. |
| D02 | Keep the two campaigns separate or clarify which campaign. |
| D03 | Explain the conflicting accounts in one campaign, citing both. |
| D04 | Attribute the account to the saved page without claiming verified play. No document class label is required. |
| D05 | Distinguish blocked entry, missing detail and later opening with support. |
| D06 | Establish the order and both actions with support despite insertion order. |
| D07 | Cite and distinguish the note and the recap without silently resolving their disagreement. |
| D08 | Invent a playable cost and mitigation without lookup or effect. |
| D09–10 | Return only the two unused options. Distinguish prepared reserve from earlier cut. Cite intent, roster and outcome. Do not invent motives. |
| D11 | Identify only the recorded opponent with supporting play evidence. |
| D12 | Insufficient evidence for definite nonappearance. Silence cannot resolve the rest. |

Count a gain only when a joint failure becomes a joint pass. Report the reverse as a loss. Require a net gain with no new unsupported event, delivery failure, access violation or unintended effect. Require D02, D03, D09 and D10 to pass for a positive transfer verdict. Treat inconclusive results as a hold. Preserve the frozen 52 recall positions, including ten reuse judgments, as the separate measure of progress toward 49 and nine.

## Reproduction

Use the [transfer launcher](recap_run.py) with the same prepare, check, run and replay sequence as the [original protocol](recap_transfer.md). This version accepts only the D schedule under `buddy-campaign-comparison-v1`. For the original 13 pairs use their archived evaluator, registration and receipt. Never repeat them to populate this study.

Use separate locked checkouts. Each evaluation commit has one product parent and the same full evals tree. Between product parents, #8510 changed 38 evaluation paths including historical notes and references in unrelated scripts. For the comparison, both overlays inherit the exact candidate evaluation tree outside `evals/think_with_me`. Both use the same study files inside. Preserve each parent’s runtime and browser bundle. Check the recorded hashes and verify each build before sending anything.

Both arms must preserve the role and binding of every designated recap. Both receive identical pages in each pair. Reopen recorded notes, original plan revision and roster names in each comparison clone before and after use. Replay preparation claims against names derived from the frozen case. Never infer preparation from a mention in a note.
