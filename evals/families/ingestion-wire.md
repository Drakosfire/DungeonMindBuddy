# B08 · First-attempt accounting

Run the managed test runner with
`python -m pytest tests/test_benchmark_families.py -k b08_transport_sdk`.
The test uses the installed OpenAI SDK with simulated responses.
No call is registered by this change.

For each of two separately staged pages, place one original automatic
reader invocation inside `ingestion_wire.capture(private_directory)`.
Only the synchronous OpenAI Responses endpoint is permitted. The pinned
profile requests gpt-5.4-mini for actor, location, collective and edge
passes in order, then up to 16 grounding batches with at most 12 claims
each. The evaluation ceiling is 20 requests per page, 40 overall. No
retries or concurrent attempts. A shorter prefix is possible on failure.
The outer launcher must require all four extraction passes for a
reviewable document and stop on any missing or unbound receipt.

`readback(private_directory)` verifies original request and response
files against the ordered records, identity, timing and token totals.
Keep all these files private. Report cached and uncached input separately.
Use the pinned price table as an estimate only. Stop on transport errors,
budget exhaustion or unexpected traffic, preserving partial evidence.
Never reissue requests to reconstruct a missing receipt.
