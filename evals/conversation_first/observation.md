# Private observation adapter

For one disposable local World, pass the original manifest as the optional
`experiment` argument to `mount.browser`. The default path never imports this
adapter. Use a fresh app and directory per arm. Capture the manifest, resolved
profile and returned profile digest independently in the launcher receipt.

Keep the mounted object's `observations` journal. After server shutdown call
`seal()` once and retain the resulting execution tips outside the journal in
the private run receipt. Never derive expected tips from the event files.
On replay pass the observation directory, those tips and the registered World,
profile digest and scheduler digest to `observation.replay`. Group by execution
ID even when a client repeats. Preserve interrupted folders on failure.

A verified journal proves only export integrity. Compare execution coverage
with original requests and durable attempts separately. Inspect pending
acknowledgments, delivery, persisted replies, provider receipts and effects
before grading. No model invocation or retry is authorized by this adapter.
