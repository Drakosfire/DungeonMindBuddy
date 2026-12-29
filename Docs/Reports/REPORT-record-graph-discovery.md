# Retained Graph discovery on current storage

Measured on a private, read-only Elderwyld snapshot from 29 December. The model-free test measures opening the Graph reader, searching for 20 hits and building Buddy's entity catalog, including linked endpoints, evidence reference IDs, assertion digests and discovery hops. It excludes chat routing, passage retrieval, citation reopening, writing and network transit to hosted services. No model calls. No new indexes or data migration.

## Matched workload

The active revision contained 3,177 entities, 16,225 assertions, 2,803 evidence references and one alias. Local PostgreSQL used the same active records and native source proofs for both readers. The December adapter recomputed its own revision ID and selective projection. It used the current domain descriptor because the old checkout cannot interpret profile 5. This is a reconstruction with the December search and discovery code. The comparison fixes GM scope and uses a local document grant for the snapshot. Live App permissions and the database's historical row population are outside this timing test.

Three consecutive passes over Remember Quick F01, R07, X01 and X04 and three single-name searches. Each process started with empty application caches. Setup verified search for one name before timing. The sample includes first and repeat passes. Nearest-rank p95 is descriptive at this size.

| Reader | Median ms | p95 ms | Four full questions median ms |
|---|---:|---:|---:|
| December 24 Buddy 0947ab9db + Core bb9276ed | 275 | 425 | 291 |
| Production at capture 191974d5e + Core 5286701 | 1021 | 1223 | 1104 |
| Current storage with claims batched | 596 | 812 | 726 |
| Also reuse parsed assertions | 420 | 635 | 557 |
| Also reuse exact assertion wire digests | 365 | 545 | 493 |

Every arm reproduced the same ordered discovery IDs, catalog matches, gaps, hops, found and completeness states and wire digests for all 21 reads. This measures parity against the serving reader. It does not score relevance or final answers.

## What changed

The record-backed reader expanded 42 ordered groups into 942 individual object reads. The replacement reads each group under one snapshot using Core's claim-only projection. Complete single-object tools stay separate. Only identical assertion bodies under the same space, revision and schema family can reuse the bounded parsed fact cache. Core reloads dependencies, checks evidence and redoes admission. Buddy reuses a wire digest only for the same immutable object. Release checks still apply.

The remaining gap varies by query. Median search alone was 211 ms versus 66 ms in December. The retained reader still selects and decodes current assertion bodies, matches terms, checks dependencies and projects visibility. Aggregate timings do not isolate which of these explains the residual. Component medians are not additive. No speedup for complete conversations is inferred.

A separate verification with the pinned Core and WorldKeeper packages matched all 21 production proofs again, with median 343 ms and p95 514 ms. The first optimized pass and this rerun suggest a 64–66% median reduction relative to the production measurement. There is no claim of parity with December. A separate profiling run showed ongoing JSON decoding, candidate processing and evidence admission costs.

The per-entity loop and uncached digest selection were introduced on the record path in 7e5f8b553 (December 25 Mountain time), integrated in 2094f1129 (#9350). These measurements isolate their costs on today's storage. The December comparison also includes other changes between the two builds.

These figures supersede an exploratory pass that used truncated display labels for X01 and X04. All four question strings here come from trace.exchange.user_text. The isolated fact-cache measurement overlapped a short unrelated test run. Compare the two integrated runs for the overall effect.

## Regression guard

Run this release check on the same controlled host for changes to Graph
storage, discovery, caching, admission or projection. Use the approved private
December 29 Elderwyld fixture (active event 4019, epoch 2689), its matching
source proofs, and the original seven-string UTF-8 JSON file. Keep dumps,
questions and credentials outside Git and CI. The private lab retains
`elder.gz`, `sources.gz` and `full/questions.json`. Restore only into a
disposable local PostgreSQL instance with the matching Core schema. The
database must be named `current`. Supply its loopback DSN including port
through ELDERWYLD_LAB_DSN. Never use a tunnel to production. The component
replay uses a fixed GM fixture grant and makes no App or model calls.

    uv run --locked python -m scripts.elderwyld_graph_guard "$PRIVATE/full/questions.json"

The script checks the workload bytes and pinned authority, probes one
name, then runs three ordered passes. It compares all 21 proofs against
the serving reader's stored fingerprints, including claims, order, hops,
gaps and evidence references. Retain stdout and exit status privately.
Any error or nonzero exit blocks release. Require median ≤400 ms, nearest
rank p95 ≤650 ms and neither more than 15% above the accepted optimized
baseline (365 and 545 ms). Do not reset the baseline on a failure. A new
fixture or host needs a reviewed matched comparison before changing the
manifest. Never substitute live authorization timings for this component
threshold. Verify those separately on the serving image.

The World conversation workflow runs the synthetic work-count checks in
`tests/test_graph_performance_guard.py` and the ordered-key test from
`tests/test_record_graph_discovery.py`. These run without model access.
