# B08 · Checking publication from a saved revision

Run the focused tests with the managed test runner and
`python -m pytest tests/test_benchmark_families.py -k b08_`.
This helper has no provider client or executable entry. Use it from the
isolated runner while both disposable databases are still available.

Pass each original row and its corresponding stage receipt to
`ingestion_publication.collect(root, row, record)` after the first
reader attempt, including on error. Keep the complete return value private.
The operation is resolved by its original request. A publishing job retains
the extracted candidate document and unsettled journal for diagnosis. Only
finished jobs can receive verified support. Compare preview rows and
reader rejections separately. Preserve deferred and rejected decisions.

For each published candidate require at least one durable assertion.
Every referenced assertion must reopen with at least one evidence link.
Every link must resolve to the current saved page and revision with exact
body and UTF-8 slice hashes. Count existing identities without assertions
separately. A matching byte span establishes provenance only. The claim
may still misrepresent its source. Keep this measure separate from the
original deterministic checks and any semantic grade.

On 674202b a synthetic reader returned the same accented location on a
World and a campaign page. The campaign assertion reopened exactly.
The World job remained in publishing with candidate_document_scope_mismatch.
The extraction preview carried an empty campaign string while the run
carried null. See graph_preview_runner.py at line 393 and
native_recap_preparation.py at line 611 on that pin. Synthetic extraction
and entailment give no live benchmark credit. Preserve the two scopes
unchanged in the registered run.
