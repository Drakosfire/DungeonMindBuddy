# Conversation worker

World discussion, native Build, Adventure Prep and Run share one loop. With an open Plan, Buddy applies its authorized opening once and supplies remaining decisions to Pi. An anchored Prep answer or recovered writer handoff starts at `write`. Build uses the same writer handoff for answers, page proposals and image directions. Build resolves the requested work first. Its authorized writer-only turns skip retrieval, including when recovering a saved handoff.

Use Node 22.23.0. Run `npm ci --ignore-scripts` then `npm test` here. The tests build the production bundle and exercise it as a child process with an empty environment and read access to the bundle. Only the bundled module belongs in the runtime image. Pi's package graph includes provider dependencies for development. The bundle supplies an explicit host transport and has no default provider.

## Host contract

Lease one process exclusively until its terminal frame. Each line is one UTF-8 JSON object, at most 1 MiB before LF. Start with `{"phase":"decide","messages":[{"role":"user","content":"…"}]}`. Prepend complete user/assistant pairs in chronological order. Start at `write` only if the host has already authorized that handoff. Never send credentials, receipts, record IDs or raw tool results.

Worker frames contain an event and a process-wide sequence starting at 1. Reply once per request with the same sequence, for example `{"sequence":1,"result":"selected"}`. A model request also carries the SHA-256 hex digest of the exact ordered dialogue encoded as compact UTF-8 JSON arrays of role and content pairs. Validate phase, sequence and digest before dispatch. Use Buddy's authoritative inputs and existing provider checks. The digest checks fidelity and grants no authority.

| Event | Host work | Allowed success result |
| --- | --- | --- |
| decide | Run one authorized Jev ballot. Retain the typed selection in the host. | selected |
| apply | Validate and apply only that selection. Prepare the next ballot or seal evidence. | decide or write |
| write | Run the authorized writer and retain its outcome. | written or reassess |

Reply with `cancel` or `failed` to terminate at any request boundary. Terminal events are `complete`, `cancelled` and `failed`. Never acknowledge a terminal event. On a protocol violation, process loss, in-flight cancellation or timeout discard the lease. Reconcile through Buddy's ledger. A lost terminal event cannot invalidate a saved outcome or authorize another dispatch.

Only the host can request reassessment, once per invocation, after confirming that the first wording response had no effect. Pi returns through `apply` to `write` with the original dialogue digest. The host continuation owns fresh validation and changed input. The worker never receives proof or invokes a provider. Ordinary completions, failure and cancellation cannot resume.

## Named Graph operations

A named start includes an `offer` with finite argument choices. A dependent request may also include one distinct `nextOffer`. The host provides the selected name and aliases or declines. Pi validates the call before emitting `invoke` with the digest of the name and arguments. A verified `committed` outcome with explicit `advance: true` unlocks that next offer once. Every other status terminates the request. Neither a second call first nor a repeated first call is valid.

The initial Jev choice covers the complete explicit pair. The host stores the additional target, predicate and operation key in the native creation journal before committing. Only the verified created ID can fill the second source. Recovery checks the native receipt under the first key, then reconciles the dependent key. A missing second operation enters Pi with only the remaining bound connection. The host uses the original child revision so intervening Graph changes cannot silently change the target. No further provider call is needed.
