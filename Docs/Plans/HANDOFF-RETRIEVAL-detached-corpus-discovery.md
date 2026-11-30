# RETRIEVAL: Capture authorized corpus discovery outside App locks

Status: ACTIVE under #5188. Serial successor to merged #5200, base `04e01aea5611`, branch `codex/retrieval-detach-corpus-discovery`. The existing shared retrieval checkout owns discovery capture and settlement in the shared corpus navigator, Core adapter, App capture/read models, existing focused tests, and this handoff. Portable hybrid #5199 is parallel-independent and has no overlapping files.

Request-owned and selected lexical discovery both commit an exact App grant before public Core body capture. Release the App transaction and claim renewer lock during capture. Recheck the original claim, authority and grant at settlement. Preserve existing ranking and stored event shapes, and fence unresolved searches without falling back to another discovery path. Replaying a detached observation must reproduce its exact stored result.

Verify that Core capture sees its durable grant and an independently lockable App row through the ordinary Plan entry and the selected-source navigator. Check stale claims and rejected captured authorities, exact passage and citation readiness, plus durable idempotent replay. Use one disposable App clone and no live provider calls.
