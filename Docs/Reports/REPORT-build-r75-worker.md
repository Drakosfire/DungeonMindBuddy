# Measuring deliberate worker attempts

For isolated measurements install collect_processing(emit) in the calling
worker context around read_markdown_import. Use a bounded collector and
discard identifiers after joining to the authorized operation receipt.
No sink is enabled by default. Never send timings to the model or client.
The v1 event correlates one operation and acknowledged page revision with
a new attempt UUID per lease invocation. epoch_ns anchors this worker's
monotonic start and end offsets to the local wall clock. Clock skew across
hosts remains unknown. Measure queueing and lease acquisition separately.

Worker includes extraction and publication plus final settlement. Reader
calls nest inside extraction. Grounding, identity lookup and matching,
journal updates and candidate commits fall inside publication. Measure
interval unions before calculating residual time. Never sum nested times.
Returned means normal return, including false. Only the durable receipt
establishes completion. Missing telemetry is unknown, including unavailable
first-token latency and provider billing. Provider elapsed time describes
the client measurement and can include retries. No response text is retained.

Exercise the mixed interruption case in tests/test_build_ingestion_r0.py
and tests/test_processing_timing.py. A second lease must recover without
another provider pass. Disable collection to roll back measurement.

Use the bounded execution ledger's attempt_counts for transport retries,
conformance corrections and provider attempts, joined by the authorized
receipt's exact run. A reader event is one logical invocation. Preserve
missing totals as unknown. Cached tokens are a subset of input tokens.
