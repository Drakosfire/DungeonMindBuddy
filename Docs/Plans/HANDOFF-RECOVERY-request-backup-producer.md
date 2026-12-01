# Preserve recoverable request envelopes

ACTIVE under the recovery-through-production objective. This slice is stacked
on main reader #5347 at `384c4901c327b72c606dd7a23b8c79b308aaa190`; its
parents #5282 → #5274 → #5307 → #5316 → #5311 → #5347 merge/rebase serially. #5311 remains held pending old-tab qualification.
Port separately after serving reader #5349, reconcile with actual merged parents,
and repeat checks and independent review. Do not activate the producer until a
compatible reader and the established rollback/forward-recovery path are deployed.

Preserve and verify the exact per-turn envelope before any pending-slot write or
Build/Play dispatch; fail closed on storage error or differing same-turn bytes.
Allow an orphan to be restored for explicit review and exact retry using the
existing pending-slot owner; never automatically dispatch it. Preserve uncertain
and conflicting copies. Retire a backup only after the ordinary HTTP owner has
returned a validated, correlated successful semantic outcome and the matching
pending cleanup succeeds, checking that backup bytes have not changed. This is
not a claim that the server attests every browser-envelope byte. Do not treat
failed or interrupted history as success. Avoid unbounded copies on ordinary
successful requests. Explicitly refresh the reader on same-document changes.

Expected writes: this handoff, the World conversation request owner and focused
mounted tests and focused Build/Play HTTP owner tests, plus a small backup-storage
helper if useful. No server implementation,
schema, source, provider or deployment changes. Verify fresh Build and Play,
retained/automatic retries, failed writes and readbacks, differing bytes,
uncertain outcomes, successful retirement, cross-tab legacy replacement, orphan
restore without implicit dispatch, and same-tab contention. Inspect exact diff,
obtain independent review, and run required owning-boundary checks. Backups do
not serialize distinct old/new requests or prove an uncertain effect safe.
