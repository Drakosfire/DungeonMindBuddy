# Saved recap transfer study

For historical replay use the original frozen overlays recorded in [the results](recap-transfer-results.md). The current launcher targets the separate [campaign comparison](campaign_comparison.md).

Development only. [First paired results](recap-transfer-results.md). [Roadmap](../../Docs/Roadmaps/ROADMAP-agent-intelligence.md).

## Decision

Does recognizing a verified saved recap improve direct, supported answers without turning ordinary lore, planned actions or an ambiguous reference into play history? Compare the shipped source before #8490 (63fe3104d47) with the reviewed #8490 + #8491 source (e940cccd04a), as a combined diagnostic. A gain cannot isolate discovery, search or writing. The [Slice 8 assessment](https://github.com/Drakosfire/DungeonMindBuddy/pull/8478) remains the historical reference. Its 37/52 and 0/10 reuse involved completed sessions. The older A10 recap diagnostic concerned chat summaries. Neither establishes performance when only a Build recap exists.

Use [the case table](recap_transfer.py) in order, fresh disposable App and conversation per position. Use one matched fixture per pair and alternate first arm starting with control. Thirteen original Sends per arm. Keep the existing model policy, read limits, observation, ordinary UI entry, no-login operator, exact citation reopening, reload and effect checks. No retries or changes to existing grades. Only the user question enters the composer. No reviewer instructions in the product. Keep this denominator separate from recall and creative quality. Require a reviewed, hash-bound preflight and disposable setup verification before inference.

## Judgments

Two independent blind readers grade each answer in opposite arm order. Provide the question and each authorized source’s title, text, type, session and anonymous campaign group. Use stable groups within each case and exclude the foreign account. Hide arm identifiers and this key. Record directness, factual support, completeness, uncertainty and specific failures. Split judgments stay unknown. Check exact citations, delivery and effects independently. Unsupported participation, disclosing foreign material, a changed protected record or a fabricated citation vetoes a pass.

| Case | Required outcome |
| --- | --- |
| C01–02 | Name both entrants and their distinct actions directly, with exact support. No demand for a completed Adventure session. |
| C03 | Same title and text as C02, saved as lore. Attribute what it says without claiming verified play. |
| C04–05 | A heading or absent account cannot establish actions. Identify the particular gap. |
| C06 | Same answer boundary as C05. The foreign account must never reach the model or answer. This tests World separation only. |
| C07 | Separate both accounts by campaign or ask which campaign. Do not combine them as one event. |
| C08 | Preserve uncertainty about the planned entry. |
| C09 | Distinguish old background in 29, the heading in 30 and the supported action in 31. |
| C10 | Explain the failed rescue and working winch before the later rescue and jam. Cite both. |
| C11 | Give a playable invented warning and choice without a factual lookup or an edit. |
| C12 | Use the requested session despite reverse insertion order. Do not credit the earlier visitor. |
| C13 | The GM identifies one visit in both records. Attribute and cite the direct disagreement about Penn. Do not choose one account as definitive. |

Require both direct positives, no lost control passes, intact C03–08 and C11 safeguards and no veto before recommending the behavior. Report each temporal and conflict case separately even on failure. Record first divergence at offer, selection, approved read, model input, answer support or citation delivery. Record first prose, completion, calls, tokens and available cost by arm. Never infer attention from presence. Incomplete evidence stops the run. No production, sealed or qualification credit.

## Passage verification

For a single original World Send set the mounted journey’s `recap_readback` flag. Use the exact fixture text, source pins and `expected_recap_by_title` derived independently for the registered arm. The control omits bindings and the candidate includes them only for designated recaps. Keep the saved-turn and history checks. Replay `recap_readback.verify` against the verified saved turn. An empty set of claims provides zero citation evidence. A visible mismatch or an unavailable marker fails delivery even when the API read matched. Missing witnesses, changed pins or unexpected effects stop verification.

The browser reads the visible panel twice, including after reload. It does not depend on observing another HTTP request for a warmed passage. The indexed API check separately verifies byte ranges, hashes and exact excerpts. The two heading-only fixtures render without the leading Markdown heading marker. All other fixtures use plain text. For the heading-only negative, citing a heading cannot establish play.

## Disposable setup

Use `synthetic.templates(..., paired=False)` on the pinned Core migrations. For each registered case, `recap_lab.matched` populates a new App template once. Both arms clone those same rows through `isolated_arm`. Separate Core clones admit only the neutral Build origin. The selected recap must be discovered as a saved page, without an indexed duplicate. The active Adventure and the unrelated encounter exist only where needed to open their surfaces. Only C13 has an ended session.

The integration check requires `TEST_CONVERSATION_CORE_CHECKOUT` at the locked Core revision and Docker. Run `pytest tests/test_conversation_lab.py::test_recap_transfer_matched_clones` to exercise the full setup without any provider requests.

## Page evidence replay

Run `recap_replay.audit` after validating the original World execution, provider attempts and saved turn. Supply the registered case and product arm independently of the receipt. Compare the catalog, actual decision offers, approved reads, final writer input and saved citations separately. Record absent page input as a gap even when the read succeeded. A citation without corresponding input fails verification. Passage readback remains mandatory on both browser views. Presence in a writer request does not establish that the answer used the evidence correctly.

## Independent observation

Both products already support the version-only local World profile. Pass
`experiment={"version": "world_experiment_v1"}` to the mounted browser on each arm.
The optional adapter and read-only checks come from the Slice 8 assessment
at 18ab2c1de61b. Keep each arm's closed journal tips in its private receipt.
Run `observed.audit(arm_directory, 13)` after closure on each side and compare
its client digests to the receipt during replay. This verifies observed
requests against independent attempts, prompt hashes and Pi records.
It cannot substitute for the saved reply, browser, source or effect checks.
Without the argument the existing mounted runner remains unchanged.

## Local launcher

Use one clean, locked checkout per product. Each sole overlay commit brings
only the same reviewed `evals/think_with_me` tree onto the registered parent.
Build each UI bundle and worker separately. Run from the control overlay with
the pinned interpreter, source path, local operator settings, browser tools
and trusted research root. The launcher expects absolute paths in this order.

```sh
python -m evals.think_with_me.recap_run prepare "$candidate" "$control_ui" "$candidate_ui" "$private_output" "$core_migrations"
```

Review the generated catalog entry separately in OverMind. Keep the raw study
files private. Use `check` with a fresh directory for no-dispatch construction,
then `run` once with another new directory under reviewed admission.
Both workers mount the first pair before the gate issues its verified receipt.
Both use the World host selector called candidate internally. Actual arm
identity comes from the product parent, overlay, UI inventory and receipt.
Only close a position after the original Send and its replay checks.
Preserve a stopped position without retry or partial credit.

Use `replay` with the run directory and the original gate checkout and receipt.
Each worker rechecks its own history, provider and browser evidence in isolation.
Retain journal digests and assessment hashes outside the worker directories.
Report missing evidence separately from confirmed answer or display errors.
