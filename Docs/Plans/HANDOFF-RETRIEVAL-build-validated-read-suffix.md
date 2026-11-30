# RETRIEVAL: Validate the Build read suffix on the committed path

Status: ACTIVE under #5188. Serial successor to merged #5197. Base `be31932813db` and branch `codex/retrieval-build-validated-suffix` in the existing shared retrieval checkout. The write lease covers pending acquisition in `service.py`, its execution and source-binding validators, the existing ordinary Build checkpoint and action-guard tests, and this handoff.

The App lock already loads Build through its authoritative store codec. At the append boundary, strictly decode the new closed-source records and run the existing execution and source predicates. Reuse the accounting already validated on the locked prefix after comparing against its detached copy across access callbacks. Keep the ordinary reader, current-access callback, claim, retry, storage and full writer frontier checks. Historical records remain readable with the existing codec.

Verify source grant and observation batches through the existing ordinary Build route, including exact writer bytes and citations, stale/replayed grants and interrupted workers. Verify strict suffix admission and compare its result with the old complete codec on the same immutable input. Run locally on one disposable App clone.
