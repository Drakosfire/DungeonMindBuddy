# Conversation worker

A fresh World Send starts in Pi Agent Core before Jev selects work. Buddy supplies admitted dialogue and the authorized opening menu. In one `runAgentLoop`, the host-backed `streamFn` requests Jev, then `finishTurn` consumes the validated choice. Ordinary discussion continues directly to the writer in that loop. The host settles the selection, authorizes and streams the GenerationEngine request, and owns the durable reply. Pi terminates on acknowledgment. No Python phase loop or `apply_selection` tool participates in that path.

Other selections and active revision continuations transfer once. Pi ends before the existing owner uses the original selection. Specialist retrieval, Build and Adventure operations and recovered writer handoffs retain their existing protocols below. Buddy still compiles the writer request and owns all authentication, budgets, evidence and recovery.

Use Node 22.23.0. Run `npm ci --ignore-scripts` then `npm test` here. The tests build the production bundle and exercise it as a child process with an empty environment and read access to the bundle. Only the bundled module belongs in the runtime image. Pi's package graph includes provider dependencies for development. The bundle supplies an explicit host transport and has no default provider.

## Host contract

Lease one process exclusively until its terminal frame. Each line is one UTF-8 JSON object, at most 1 MiB before LF. Start a fresh World turn with `{"phase":"world","messages":[{"role":"user","content":"…"}],"menu":["discuss","read_source"]}` using the exact ordered Jev options. Specialist retrieval can start at `decide` without a menu. Prepend complete user/assistant pairs in chronological order. Start at `write` only if the host has already authorized that handoff. Never send credentials, receipts, record IDs or raw tool results.

Worker frames contain an event and a process-wide sequence starting at 1. Reply once per request with the same sequence, for example `{"sequence":1,"result":"selected"}`. For World, bind `world` to the SHA-256 hex digest of compact UTF-8 JSON `[messages,menu]`. Bind its next request to `[messages,menu,choice]` with keys ordered as sent. The choice has `work` (an offered label, or null only for an already resolved pending answer) and `revision` (true for continuation). Reject any mismatch before dispatch. Other starts bind model requests to ordered role and content pairs. Validate phase, sequence and digest before dispatch. Use Buddy's authoritative inputs and existing provider checks. The digest checks fidelity and grants no authority.

| Event | Host work | Allowed success result |
| --- | --- | --- |
| world | Run the authorized opening once and retain the full event. | choice |
| write after world | Settle ordinary discussion and run the writer once. | written |
| handoff | Verify the retained specialist choice. Release it only after Pi completes. | transferred |
| decide | Run one authorized Jev ballot. Retain the typed selection in the host. | selected |
| apply | Validate and apply only that selection. Prepare the next ballot or seal evidence. | decide or write |
| specialist write | Run the authorized writer and retain its outcome. | written or reassess |

Reply with `cancel` or `failed` to terminate at any request boundary. Terminal events are `complete`, `cancelled` and `failed`. Never acknowledge a terminal event. On a protocol violation, process loss, in-flight cancellation or timeout discard the lease. Reconcile through Buddy's ledger. A lost terminal event cannot invalidate a saved outcome or authorize another dispatch.

Only the specialist host can request reassessment, once per invocation, after confirming that the first wording response had no effect. Pi returns through `apply` to `write` with the original dialogue digest. The host continuation owns fresh validation and changed input. The worker never receives proof or invokes a provider. Ordinary completions, failure and cancellation cannot resume.

## Named Graph operations

A named start includes an `offer` with finite argument choices. A dependent request may also include one distinct `nextOffer`. The host provides the selected name and aliases or declines. Pi validates the call before emitting `invoke` with the digest of the name and arguments. A verified `committed` outcome with explicit `advance: true` unlocks that next offer once. Every other status terminates the request. Neither a second call first nor a repeated first call is valid.

The initial Jev choice covers the complete explicit pair. The host stores the additional target, predicate and operation key in the native creation journal before committing. Only the verified created ID can fill the second source. Recovery checks the native receipt under the first key, then reconciles the dependent key. A missing second operation enters Pi with only the remaining bound connection. The host uses the original child revision so intervening Graph changes cannot silently change the target. No further provider call is needed.
