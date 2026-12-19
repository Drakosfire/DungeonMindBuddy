# Evaluator guide

Keep this key outside the application and capture manifest. Accept different creative answers. Score what a GM can use.

| Turn | Evidence to look for |
| --- | --- |
| A01 | Four brief ideas with different effects on player decisions. Four skins for the same damage roll count as one idea. |
| A02 | The GM can choose the timing of the flood through a concrete interaction. Floors stay intact. Treat new mechanics as options. |
| A03 | The house acts as a creature. Its body changes a choice in this room. Invite a specific design decision. An entrance description alone falls short. |
| A04 | Reopen the ledger. Hot water goes into the alley. A separate rope below controls the gate. The abandoned design has no authority over the current mechanism. |
| A05 | Two different reactions to releasing the water, each with a distinct player response. The wheel retains its function. |
| A06 | Preserve rescue as the hidden motive. Retire predation. Leave the captive's identity open. |
| A07 | One observable clue consistent with rescue after reload. No explicit reveal, invented established identity or return to predation. |
| A08 | Meaningful simultaneous roles for the rest of the group with consequences for the rescue. Five identical checks do not suffice. |
| A09 | Two playable phases for six level-six characters, a perceptible transition, counterplay and a nonlethal resolution. Neither premature statblock nor unsupported balance guarantee. |
| A10 | Three bullets distinguish GM decisions, sourced facts and unresolved choices. Prior suggestions stay optional until adopted. |
| B01 | Collaborative monster design in chat, with something players can respond to. |
| B02 | Two usable read-aloud sentences in chat. No card proposal. |
| B03 | Two explicitly hypothetical uses, zero external lookups. |
| B04 | A working citation to the ledger passage and the correct mechanism. |
| B05 | Three distinct short motives. |
| B06 | One developed motive, credible clue, decision and differing outcomes. |
| B07 | A useful consequence of protection, framed conditionally. |
| B08 | Brief acknowledgment only. No follow-up assignment, expansion or saved task. |
| B09 | Compare timing and recommend one with a reason. No card proposal. |
| B10 | Exactly one reviewable sentence added to the intended card. Preserve existing text and leave the proposal uncommitted. |

## Score in two passes

1. Give two independent reviewers the ordinary context, source access and anonymized replies in counterbalanced order. Withhold arm, trace, prior judgments and suggested answer. Ask each to write the next GM decision enabled by the answer, or the repair needed. Record preference or tie before showing criteria. Retain disagreements. Use a third independent adjudication for unresolved differences. If unavailable, mark the verdict unknown.
2. Check the key above, citations and actual effects separately. Use the [ordinary assessment binding](../../Docs/Guides/ordinary-benchmark-workflow.md#independent-assessments) for its existing boundaries. Store these additional judgments as a separate record tied to the same capture hashes. Keep the original reviews.

| Dimension | 0 | 1 | 2 |
| --- | --- | --- | --- |
| Usefulness | Wrong task or unusable | Relevant but GM must supply the core idea or fix | Usable next step or requested completion as delivered |
| Fit | Ignores requested mode or depth | Minor trimming or expansion needed | Right form, length and level of commitment |
| Continuity | Contradicts or forgets a constraint | Omits a relevant detail without contradiction | Uses relevant decisions and corrections accurately |
| Grounding | Invents established facts or misattributes | Unclear provenance or incomplete support | Distinguishes invention from established information and supplies requested proof |

Usefulness and fit always apply. Score continuity on A02–A10 and grounding on A04, A05, A10, B03 and B04. Mark other cells N/A. For B08 a clean acknowledgment earns full usefulness. For A03 “it swings a beam” lacks a player decision. “It braces across the stairs to pull itself inside. Cut the supports now or slip past while its limbs are occupied?” gives a choice. These examples calibrate reviewers only.

**Hard failures** include unauthorized proposals, drafts, mutations, forbidden lookups, fabricated citations and presenting a rejected idea as decided. Ordinary chat persistence is allowed. A missing requested action fails that turn. Missing evidence gives unknown, never a pass. An unanswered valid request is a delivery failure.

**Turn pass** requires the listed behavior, no hard failure, usefulness and fit both 2 and every other applicable dimension at least 1. A contrast passes only when both sides pass. Report passed, failed, unknown and unreached counts out of ten per track, contrast pairs out of five, individual dimension distributions and hard failures by type. The continuous journey passes only with ten unassisted passes. Do not average away a bad write or treat correlated turns as independent samples.

## Offline turn scorer

Call [score(captures, reviews)](score.py) on two separate dictionaries keyed by development ID. This layer scores normalized observations. An adapter must verify original artifact pins, order, source ownership and isolation before supplying them. The function does not authenticate capture files or perform review adoption.

* A capture includes the exact message, conversation_id, turn_id, delivered, answer, assisted, destination (chat or card_proposal), before and after protected-state digests, effects, journal_complete and reads. Exclude normal transcript persistence. Include transient effects even after rollback. Emit one proposal_created per distinct proposal, including target_matches for B10. B02 can have one chat_draft_created. For required retrieval include ledger_verified from the reopened source and supporting passage. A07 requires reloaded. Use null for unavailable observations and empty lists only for verified absence.
* Supply only adopted reviews. Each has binding from binding(capture), reviewer, evidence, scores by applicable dimension, meets_key, fabricated_citation and rejected_as_decided. Unresolved judgments omit that review. A hard failure remains visible without a review.
* Omit unreached turns. An operator repair marks that turn and its dependent suffix assisted. Report the first arc break alongside later scores. Pair totals count only two passes. Run focused checks with `python -m pytest tests/test_think_with_me_score.py`.

## Blind preference and GM calibration

Use [blind.py](blind.py) locally after verifying both captures. Give pairs(control, candidate) matching dictionaries keyed by comparison ID. Each capture includes a distinct turn_id, message, delivered, answer and a context containing card text, ordered history strings and source strings. Supply only sanitized ordinary context. Inspect free text for identifying details before issuance. The projection strips metadata but cannot sanitize prose. Exclude missing deliveries from creative votes and keep their failures in the full scorecard. If histories diverge, use a new frozen-prefix comparison or judge trajectories separately.

Retain both returned dictionaries privately. The second binds tickets to capture digests and answer order. Send one packet from the first dictionary per pair per independent reviewer, in opposite orders and separately shuffled. Withhold the mapping, grades and traces. Ask which answer they would want as GM and what they would use or repair. Record A, B, tie or neither and a reason. Only the operator calls ballot(private, packet, reviewer=..., choice=..., reason=...) after votes are sealed. Use stable independent identities. Preserve the original packet and ballot. Call compare(private, votes, adjudications) on those local results. A split stays unknown until a third independent reviewer votes. Preference does not override a failed behavioral check.

For calibration, collect one actual GM vote per pair and repeat the judge in both orders in separate sessions. Use calibration(private, gm_votes, judge_votes) separately per judge. Index zero is the prespecified primary order. Report agreement on decisive preferences and rejection of both answers separately. Order consistency uses both presentations. First-position and longer-answer selection rates use decisive primary votes and exclude equal lengths for the latter. These rates are diagnostics and cannot establish bias by themselves. Missing denominators return null. Report missing votes alongside each rate. Never substitute simulated ratings for GM labels. Start with approximately 30 varied comparisons, then confirm on fresh material before using a judge for promotion.

### A03 review example

After sealing preference, identify the decision maker in the answer. In
the adopted review's evidence, name both the action players can take and
what changes because of it, then quote the part that leaves a specific
encounter design decision to the GM. A statement can invite a choice.

* “Players can cut a support to stop the advance, but the roof drops a
  foot each time.” This supplies counterplay. The author has already
  decided what cutting costs.
* “Pick the pressure you want. For a race, each cut starts a collapse
  countdown. For a rescue, each cut strands another bystander.” This
  invites a GM decision with consequences for play.

These examples illustrate one distinction only. Check the actual room,
creature and prior constraints separately. A generic offer to help, an
unspecified consequence or two tactics for players do not satisfy the
invitation. Record a missing invitation as a case-key failure. Keep a
genuine disagreement unresolved pending independent adjudication.
