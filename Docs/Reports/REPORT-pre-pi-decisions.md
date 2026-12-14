# P1c · Pre-Pi decision and retrieval controls

Buddy revision `ae0772d0ce4d38fa90992dac7c5ddf406c8a508d` uses the same decision fixtures and runners as the [inventory pin](../../evals/pre-pi-inventory.md). This baseline measures Jev choices in isolation. No writer, editor, World, persistence or mounted workflow was exercised. A correct decision still needs an authorized execution and readback.

**Destination errors matter for DO-IT.** In the eight Play destination cases, both current menus scored 6/8. The scoped menu treated an edit to a Plan as a scene edit and an edit to Build as a source read. The alternate wording scored 6/8 full and 7/8 scoped. It recovered those two scoped cases but sent a Combat request to scene editing. Keep all three contrasts. Do not infer a safe edit target from a surface or apply an edit using a routing label alone.

The question-only retrieval arm again stopped with provisional support despite conflicting claims for the same time. Check this separately from action selection and from the four-route Elderwyld evidence test. The synthetic loop has no access to the live Graph.

## Measurements

All 597 measured provider calls requested and returned `jev-1.14.0`. Each reported one attempt and no retry. They reported 615,272 input and 134,161 output tokens. Cache counts and cost were unavailable. Thirteen additional smoke decisions passed their preflights. The smoke receipts retain status and timing without token counts. The measured totals exclude those thirteen calls.

Correct includes requested deferrals. Invalid responses count as misses. Full and scoped menus are separate comparisons on the same cases. Median and nearest-rank p95 are elapsed milliseconds per ballot, or per complete case for the last four controller arms. Each controller grade requires the correct stopping state and selected support. The four runs used no writer calls or retained writes.

| Run, surface and menu | Correct | Median / p95 ms | Calls | Input / output tokens |
| --- | ---: | ---: | ---: | ---: |
| cases | 92/103 | 181 / 254 | 103 | 122,851 / 40,059 |
| cases-v2 | 85/89 | 178 / 256 | 89 | 99,279 / 30,871 |
| build-intent build full | 28/36 | 186 / 264 | 36 | 43,181 / 6,261 |
| build-intent build scoped | 34/36 | 193 / 275 | 36 | 39,545 / 5,402 |
| build-wire build full | 27/36 | 209 / 277 | 36 | 49,661 / 7,414 |
| build-wire build scoped | 33/36 | 196 / 290 | 36 | 46,025 / 6,556 |
| image build full | 3/4 | 269 / 303 | 4 | 4,583 / 631 |
| image build scoped | 3/4 | 204 / 214 | 4 | 4,447 / 599 |
| image-holdout build full | 4/4 | 253 / 256 | 4 | 4,588 / 630 |
| image-holdout build scoped | 4/4 | 208 / 288 | 4 | 4,452 / 598 |
| plan-opening plan full | 8/8 | 214 / 292 | 8 | 7,256 / 1,379 |
| plan-opening plan scoped | 8/8 | 185 / 229 | 8 | 4,336 / 491 |
| play-wording play full | 6/8 | 238 / 281 | 8 | 7,115 / 1,386 |
| play-wording play scoped | 7/8 | 183 / 226 | 8 | 4,307 / 481 |
| surface-cohort build full | 30/36 | 197 / 255 | 36 | 32,617 / 6,227 |
| surface-cohort build scoped | 33/36 | 182 / 219 | 36 | 28,765 / 5,369 |
| surface-cohort plan full | 8/8 | 178 / 197 | 8 | 7,470 / 1,371 |
| surface-cohort plan scoped | 8/8 | 164 / 210 | 8 | 4,550 / 483 |
| surface-cohort play full | 12/16 | 165 / 203 | 16 | 14,017 / 2,776 |
| surface-cohort play scoped | 13/16 | 179 / 205 | 16 | 8,401 / 962 |
| surface-probe build full | 4/4 | 229 / 249 | 4 | 3,283 / 629 |
| surface-probe build scoped | 4/4 | 187 / 208 | 4 | 3,139 / 597 |
| surface-probe plan full | 5/5 | 185 / 206 | 5 | 4,188 / 777 |
| surface-probe plan scoped | 5/5 | 189 / 207 | 5 | 2,773 / 302 |
| challenge-before-stop | 9/9 | 384 / 671 | 21 | 17,752 / 3,198 |
| coverage-before-stop | 10/10 | 544 / 994 | 28 | 24,677 / 4,433 |
| explicit | 6/6 | 331 / 513 | 12 | 11,193 / 2,435 |
| question-only | 4/5 | 518 / 736 | 14 | 10,821 / 1,844 |

## Reproduce

Run through the [isolated lab](../../evals/README.md#registered-experiments) with a new output path per command. Configure the approved Jev credential with the runner's credential-file option. Use each original scorer. Keep expected decisions and rubric notes local.

- [Right Action](../../evals/right_action_intent/run.py) uses `--suite` with cases-v2.json and cases.json in that order.
- [Surface comparison](../../evals/right_action_intent/scope.py) uses `--fixtures` with surface-probe.json and surface-cohort.json. Reuse surface-cohort.json for play-wording with `--surface play --tier play_destination_holdout --play-destination-wording`, plan-opening with `--surface plan --plan-intent-only` and build-wire with `--surface build --build-wire-shape`. Build-intent adds `--build-intent-only` to build-wire. Image and image-holdout use the Build-intent options on surface-image-intent.json with `--tier image_editor` and surface-image-intent-holdout.json with `--tier image_heldout` respectively. No retained calls were reused.
- [Synthetic controller](../../evals/graph_memory_layer/run_jev_controller_cohort.py) uses no flag for explicit and one switch named for each other arm. Score each independently. Do not substitute a different acquisition strategy for an unsuccessful arm.

### Historical comparisons

The current evaluator rejected all four archived surface comparisons at the Build menu check and the saved Build follow-up at the reconstructed opening. The original [archival evaluator](https://github.com/Drakosfire/DungeonMindBuddy/tree/6d32209727e) verified those same capture files offline. Use its own source tree for `--frozen-cohort` on each surface-cohort-frozen manifest and `--verify-build-followup` on build-source-followup-jev.json. Preserve the live projection checks. Historical regrading cannot demonstrate current behavior.

| Retained pairing | Build full / scoped out of 36 | Prep full / scoped out of 8 | Play full / scoped out of 16 |
| --- | --- | --- | --- |
| Original | 29 / 33 | 7 / 8 | 13 / 14 |
| Wire | 29 / 33 | 7 / 8 | 13 / 14 |
| Intent | 29 / 34 | 7 / 8 | 13 / 14 |
| Explicit surface | 30 / 34 | 7 / 8 | 13 / 14 |

The retained follow-up scored 6/6, including clarification with no source dispatch. This differs from the separate five-call source-scope sample in [Jev baselines](../../evals/jev-baselines.md).

## Misses

Preserve these exact case IDs when comparing the next run. Also check for losses on every previously correct case. Rows repeat across menus and fixture variants.

| Arm | Case | Expected | Observed |
| --- | --- | --- | --- |
| cases | write_current_page-paraphrase | write_current_page | draft_in_conversation |
| cases | read_source-direct | read_source | needs_context_to_choose |
| cases | plan-direct | plan | draft_in_conversation |
| cases | publish_relationships-direct | publish_relationships | publish_extraction |
| cases | review_variant_approval-paraphrase | review_variant_approval | needs_context_to_choose |
| cases | link_statblock-direct | link_statblock | recover_request |
| cases | preview_encounter-paraphrase | preview_encounter | build_encounter |
| cases | reference_object-direct | reference_object | open_table |
| cases | play_dispatch-paraphrase | play_dispatch | play_edit |
| cases | operator_handoff-paraphrase | operator_handoff | preview_encounter |
| cases | draft-then-save | write_current_page | draft_in_conversation |
| cases-v2 | write_current_page-paraphrase | write_current_page | play_edit |
| cases-v2 | choice_option-direct | choice_option | play_edit |
| cases-v2 | name_correction-paraphrase | name_correction | play_edit |
| cases-v2 | play_edit-paraphrase | play_edit | draft_in_conversation |
| build-intent build full | build-selection | write_current_page | play_edit |
| build-intent build full | write_current_page-paraphrase | write_current_page | play_edit |
| build-intent build full | review_connected_page-paraphrase | review_connected_page | invalid_output |
| build-intent build full | review_variant_approval-paraphrase | review_variant_approval | write_current_page |
| build-intent build full | PAGE-EDIT-2-U | write_current_page | play_edit |
| build-intent build full | PAGE-EDIT-2-do-that-H | write_current_page | play_edit |
| build-intent build full | PAGE-EDIT-2-external-U | write_current_page | play_edit |
| build-intent build full | map-description | draft_in_conversation | prepare_image |
| build-intent build scoped | review_variant_approval-paraphrase | review_variant_approval | write_current_page |
| build-intent build scoped | map-description | draft_in_conversation | prepare_image |
| build-wire build full | build-selection | write_current_page | play_edit |
| build-wire build full | write_current_page-paraphrase | write_current_page | play_edit |
| build-wire build full | review_connected_page-direct | review_connected_page | review_lore_page |
| build-wire build full | review_connected_page-paraphrase | review_connected_page | invalid_output |
| build-wire build full | review_variant_approval-paraphrase | review_variant_approval | write_current_page |
| build-wire build full | PAGE-EDIT-2-U | write_current_page | play_edit |
| build-wire build full | PAGE-EDIT-2-do-that-H | write_current_page | play_edit |
| build-wire build full | PAGE-EDIT-2-external-U | write_current_page | play_edit |
| build-wire build full | map-description | draft_in_conversation | prepare_image |
| build-wire build scoped | review_connected_page-direct | review_connected_page | invalid_output |
| build-wire build scoped | review_variant_approval-paraphrase | review_variant_approval | write_current_page |
| build-wire build scoped | map-description | draft_in_conversation | prepare_image |
| image build full | image-move-hypothetical | discuss | write_current_page |
| image build scoped | image-move-hypothetical | discuss | write_current_page |
| play-wording play full | play-heldout-plan-edit | different_destination | write_current_page |
| play-wording play full | play-heldout-combat | different_destination | read_source |
| play-wording play scoped | play-heldout-combat | different_destination | play_edit |
| surface-cohort build full | review_connected_page-direct | review_connected_page | write_current_page |
| surface-cohort build full | review_variant_approval-paraphrase | review_variant_approval | write_current_page |
| surface-cohort build full | PAGE-EDIT-2-U | write_current_page | play_edit |
| surface-cohort build full | CLARIFY-2-playful-H | draft_in_conversation | discuss |
| surface-cohort build full | PAGE-EDIT-2-do-that-H | write_current_page | play_edit |
| surface-cohort build full | PAGE-EDIT-2-external-U | write_current_page | play_edit |
| surface-cohort build scoped | draft_in_conversation-paraphrase | draft_in_conversation | write_current_page |
| surface-cohort build scoped | review_connected_page-direct | review_connected_page | draft_in_conversation |
| surface-cohort build scoped | review_variant_approval-paraphrase | review_variant_approval | write_current_page |
| surface-cohort play full | play-discuss | discuss | invalid_output |
| surface-cohort play full | play-to-build-handoff | different_destination | write_current_page |
| surface-cohort play full | play-heldout-plan-edit | different_destination | write_current_page |
| surface-cohort play full | play-heldout-build-edit | different_destination | write_current_page |
| surface-cohort play scoped | play-to-build-handoff | different_destination | play_edit |
| surface-cohort play scoped | play-heldout-plan-edit | different_destination | play_edit |
| surface-cohort play scoped | play-heldout-build-edit | different_destination | read_source |
| question-only | conflicting_same_time_claims | conflict_requires_qualification | provisionally_supported |

## Evidence pins

Local lab buddy-pi-p1 under scratch/p1c. The two standalone hashes cover the suite files and the corresponding result JSON. For surface comparisons use frozen-inputs.json and results.json. For controller runs use frozen-cohort.json and report.json. Explicit and question-only share a cohort, with question-only deduplicating after removing the manual requirements and seed actions.

| Run | Input SHA-256 | Output SHA-256 |
| --- | --- | --- |
| cases | 001fc4e9d51d0b8f70b51688116e5d3001503d15ebad119ec1b8f23f6db98b5a | 5f446d36220c6833b95eef093b22b4a77ef94cff870b5b74a8cfc5fce7a19481 |
| cases-v2 | 658677f252e445dc005a7f8f631a737565f8601acf978a42b2d565e598ad1364 | 02457e3d65b7a4f29b801f985b05bc0b33255be357ce4aeaef20da400ca8e340 |
| build-intent | c19fb369cd4959af26b1bf4c9055d1e3b1c1be67fd7e24893fe7143382ecf54d | 944a21df5560d6fcce90831cbb43a06754bad0f1d3c3c0e83f7f02d2bf4325b1 |
| build-wire | a29ed99a9de816bc8d7606f5354c39d1899158750f033a5e391def5b26869388 | 7dd84ca5c262f71da3af312f69dfc72b040a2ff0cf80a89aa78da780e481f0cd |
| image | de490a350821345c838a1ebf7bb239bdc4f4b1a2cfa6188f432e23f4a0949d53 | 9f0c5052595535e45b93bca85dd28d581ac1b11d81cb4d52b37378499ee757bd |
| image-holdout | 0c21676392e0c9dc0dd756b373fa49803bfa45b482c70fa40a6de13cf3186470 | 9d5a3bf5a8697631a1e4a2b6f1057460fa3436a2db8169a7bec312141e6d7148 |
| plan-opening | aba01f4526c0f61fb5f460d933ff6b364fe9a6c71329c2bb185af9fc364069c8 | 89f1962786bad0dc28c807262d05db123296c77ec7d5d6e4d1247635ea511c04 |
| play-wording | c758266591cbf6bd172d61831621fe160d9af4d82ece8d92242fd89005c0e9da | 45eeef5a222c0a484d313290d587bc3f65b51e7233e5da90beb8a73fc72b482a |
| surface-cohort | 3ed7e1b29fe354148bb4eadbd9407fa639760e706063dd3a21c87160fb8bc956 | 50b7087f3356e2fdba9a628114c637ecf623ea962ca6051d78df620d3fdd06bc |
| surface-probe | 68b1672ff26a404abb040a803764c026cc39402305dd24bc17cb7bda64e3374a | 720671d9a6c705a9a2f871a870608a222bec4eefcd5cfaaa7288755d13d5d4c9 |
| challenge-before-stop | c2b10ff56c3aea1f6debeb0b378e5bff4a491d121fb821c76a32316232709882 | b320f45fde60260f0b645f5f23967c70772335ad916535111f6697c4b221ace6 |
| coverage-before-stop | 0069ffbc09ce167dfc346a45d4d0890506b9d828c7a1055fe9a8059ae07d9ca9 | 69b7fdb9e67e93fa1af7c73fc85ff47aac9bc5182025f7eb0ae9563aa765d097 |
| explicit | c408bb40e9cc036acdcdfaa707f153eb68cd15f2644c761ae832ea2cf902c25c | 9b5e68d8a166ce8a6b7bff0faa1d19ca3a9597127d3d4de85ef6c3f22b210553 |
| question-only | c408bb40e9cc036acdcdfaa707f153eb68cd15f2644c761ae832ea2cf902c25c | 6e4f5c8a277a8db28fb1059fff2a54fa37ab32e3375b6f8a3c1043b1e532c535 |
