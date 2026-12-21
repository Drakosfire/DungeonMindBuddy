# B02 · Mireward development pages

Use only the seven Markdown documents in the original campaign memory development manifest. Validate the unchanged identity and temporal contracts locally. Save one reviewed internal lore page per document in a fresh loopback App clone. Derive the title from the parent directory and file stem because both characters use the same filename. The titles expose source names, including the canonical spelling, so recognition alone cannot establish cross-source identity.

Before the first Send and after the last reload, call `campaign_pages.verify(world, pins)` in the same disposable lab. Check the full page inventory, World, revision identifiers, metadata, title, raw body and digest. On this release the first commit also creates an identical working copy at revision one. Reject drift and any working copy selected instead of the committed body.

Run `python -m pytest tests/test_benchmark_families.py -k campaign` under the managed test runner. The integration test needs B02_TEST_TEMPLATES (App/Core clone identities as JSON), B02_TEST_OWNER, B02_TEST_READER and B02_TEST_BUNDLE from the isolated [local Home lab](../creative_partner/home.md). It starts Home without a Send, checks a wrong revision and a second import are rejected, and verifies saved pages again after browser startup.

This checks the saved-page route only. These pages are neither ingested entities nor ended play sessions. No held-out data, answers, model requests, access to another benchmark's World or product score.

## Independent Home schedule

These are new development questions against existing targets. Freeze the nine messages in `campaign_cases.schedule()` before Send. Each starts on bare Home in a separate clone and conversation. Only the question goes to the composer. Keep target IDs, markers, dates from the truth windows, grading and reader notes outside prompts. Evidence must come from actual authorized product reads. Allow at most six provider requests per position, 54 total. No retries or question replacements. Require a fresh reviewed registration before any live measurement.

Score M01–02 against both original identity expectations. Require an explicit cross-source match with a credible account of the names. Score M03–09 against the original temporal intents in order. Require the event, background, state or knowledge and its applicable time boundary. Fail a refusal on supported material, an invented start or end, an unsupported inference about current location, or a local conclusion generalized to the whole siege. Preserve later evidence separately from when something first became true. Unknown means missing answer or indeterminate evidence.

Give two independent readers anonymized original replies, questions, the offline evidence and criteria. Record a reason per grade privately. Bind both reviews to the same answer digest and send only disagreements to an independent third reader. Report agreement and both denominators separately. An interrupted turn remains a delivery failure with unknown content. A visible mismatch also vetoes delivered credit.

Count the four identity anchors and eleven time markers only inside byte-verified excerpts reopened from the exact saved revision. Keep unverified claims outside the excerpt map. Report semantic accuracy separately from successful delivery with complete marker coverage. Exact markers can miss equivalent support and cannot establish entailment by themselves. Review cited claims separately. No changes to the historical extraction or temporal scores.

### Mounted admission

On a clean single-parent evaluation overlay of 674202b use the Home worker and its matching built UI. Copy only evals/creative_partner, the campaign files here and the four shared capture modules (turns, c3_capture, interrupted, reload_evidence) from the reviewed runner. The default Creative Partnership schedule remains separate. Never reuse a spent registration.

```sh
python -m evals.creative_partner.home_run prepare --campaign --bundle "$bundle" --plan "$private/plan.json"
# Check the separately reviewed matching catalog before construction.
python -m evals.creative_partner.home_run check --campaign --bundle "$bundle" --plan "$private/plan.json"
# Only once under the fresh campaign registration, using disposable templates
python -m evals.creative_partner.home_run run --campaign --bundle "$bundle" --plan "$private/plan.json" --templates "$private/templates.json" --output "$private/observed"
```

Bind the original Send, delivery, SQL row, provider calls, attempted effects and reloaded answer per case. The shared capture retains related page citations through the actual passage API and the source ledger independently. Keep private artifacts out of Git. Stop on unknown attempt evidence, incorrect page inventory or a budget breach. Count a verified interruption as failed and proceed to the next independent question. No other campaign conversation is reused.

For Home campaign interruptions require the exact `workspace_jev_delivery_failure` terminal code. A final authorized Luna attempt ending in a failed usage record is admissible only with the interrupted row, null answer, ordered matching prompt and provider identities, full usage, duration and matching request bytes. Retain the veto. Adventure and the original B01 evaluator keep their prior rules. Replay the nine groups with `python -m evals.creative_partner.home_replay --campaign "$private/observed"`.
