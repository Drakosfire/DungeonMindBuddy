# Classify the existing lab preflight test

SETTLED by #5361, merged as `8c068411a68c654039cffcce051c5377bb744ca2`; the one-entry lease is released. The original assignment was ACTIVE under the user's recovery-through-delivery objective: the current-main
inventory check fails because #5240 added `tests/test_lab_storage_preflight.py`
without an inventory entry. Branch `codex/ci-lab-preflight-inventory` starts at
`ea7cd997fa55cc9e7140b98dc73e318ad67308e5` and uses the existing checkout.
This serial source-only repair precedes requalification of affected recovery
PRs including #5322 and #5282; re-anchor them on the actual merge.

Exclusive scope: this brief and only the `tests/test_lab_storage_preflight.py`
entry in `ci/test-classification.json`. Put it in `qualification`, the existing
conservative lane for ordinary Python launcher tests, consistent with
`tests/test_local_pdf_ocr_launcher.py`. Do not change any other entry, discovery,
selection, workflow, test, runtime, or release policy. #2302's active handoff
reserves only its own distinct guard entry; other inspected exact-entry leases
are disjoint. No other recent remote branch inspected contained this entry.

Verify the pre-change unclassified failure, the four isolated launcher tests,
the inventory and relevant CI guard tests, exact cumulative diff, and independent
exact-head review. Classification is inventory metadata, not a claim that the
full qualification suite or any production workflow passed. Merge and settle
only under the existing authorized delivery and repository gates.
