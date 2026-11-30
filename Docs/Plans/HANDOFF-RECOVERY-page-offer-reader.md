# Recovery: page-offer writer reader

**BLOCKED pending independent design critique and lease audit.** This proposed
serial reader follows deployed #5251, serving revision
`80030f3bb454f2918af2f6ff9ee74cbd5469b264` and image
`sha256:44f3402fd1f0fab39c44615760ad167e7a91396d6705b1b244846a7c11e0f519`.
Branch `codex/recovery-page-offer-reader` uses that exact base and the existing
checkout `/home/drakosfire/Projects/.codex/70b8/DungeonMindBuddy`. #5253 is held
and released its leases. This proposed slice has no production emitter.

Future Build writer packets need page-body and page-end availability without
host-owned extents, both in the nested editor target and in the top-level
proposal fields. The reader must bind the two projections to the exact captured
host capability, preserve historical request bytes and proof readback, reject
tampering or mismatched offers, and reject incompatible rollback readers.
Contextual paragraph captures and unrelated historical packets retain their
current meaning. The precise closed format and write set await critique: #5250
holds `native_writer.py`, so any proof design must respect that lease.

Validate at the actual writer authorization and stored-proof boundary, including
completed and persisted interrupted records, single and paired offers, changed
host and forged top-level/nested combinations, and historical controls. Use the
locked environment, an owned disposable App clone, exact-head independent
review, and reader-first deployment with the currently compatible rollback.
The proposed serial successors are requalified #5253, a separate offer producer,
blank-page capture, and automatic placement. The user-visible workflow and the
general recovery goal remain incomplete until signed-in production acceptance.
