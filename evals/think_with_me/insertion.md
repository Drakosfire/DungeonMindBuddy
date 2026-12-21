# Can the editor preserve an addition without asking the writer to copy the card?

**Offline feasibility only.** On the [held B10 response](world-page-result-2026-12-20.md)
the writer was asked for the complete card. The terminal proposal and saved reply contained one arrival
sentence. For this counterfactual assume an approved insertion at the end
of this one plain paragraph. Use the exact same sentence. The host constructs
the complete review body. Never treat a short reply as permission to append.

In two isolated mounted editor tests the raw reply used as replacement retained
zero of three original sentences. The assembled body retained all three and
added the new sentence once. Both preserved the scene marker. Both previewed
without changing the live editor JSON. No Save, model, action, permission or
deployment was exercised. The original review endpoint was not captured.
The failed B10 grade stands.

## Reproduction

Use the unchanged crossing fixture in fixture.py. In the verified #8177
candidate B10 directory, take original from answer-http.body.saved_turn.plan_suggestion_basis,
capture from request.origin_work and addition from the saved assistant_text.
Pass a copy of original as current to simulate an unchanged revision. Run
propose in insertion.py. Run tests/test_think_insertion.py for changed identity,
duplicate text, malformed prose and stale revision controls.

For each of the original addition and returned body separately, use mountedState
in planAgentEditProposal.test.ts with fixture MARKDOWN. Select scene:crossing
as currentSceneTarget and call captureWorldPlanAuthoringTarget, then
preparePlanAuthoringApplication with the test binding. Require replace_playable_body.
Compare afterMarkdown with the original document replacing BODY by that test
input, trimming outer whitespace. Verify unchanged editor JSON. Do not apply.

## Limits

This helper checks a supplied basis against another supplied basis. It cannot
prove freshness, provenance or access. Its deliberately narrow grammar accepts
only simple single-terminal English text. It can reject valid names, abbreviations
and formatted prose. It does not detect semantic repetition, run-ons or unwanted
changes in meaning. The final sentence still needs GM review.

The current placement contract prevents broadening a captured replacement
into an insertion. A future experiment needs an explicit, authorized addition
operation and stable placement. Keep the original revision and target through
review. Explicit rewrites must still replace text. Do not silently repair a
failed whole-body rewrite, infer authority from punctuation or change chat-only
requests. Test independent wording, placement and edit scope before integration.
