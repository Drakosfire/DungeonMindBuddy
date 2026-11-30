# Recovery: page-offer writer reader

**ACTIVE for implementation, not merge or release.** This authorized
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
current meaning. The exclusive write set is this handoff,
`native_build_work_view.py`, `build_proposal_input.py`, and focused cases in
`tests/test_native_build_work_view.py`. #5250 owns `native_writer.py`; its
fresh head `e6b8b2c77e26` does not touch this write set. No shared test registry
or production emitter is in this slice.

Independent critique conditionally approved a closed, distinguishable
`offered_page_targets` kind with a nested captured insertion/selection and a
sorted list of offered `page_body` and `page_end` choices. The proposal decoder
cross-checks exact top-level boolean presence against this nested set for the
new shape, while existing proof readers bind the nested shape to complete host
work. Apply this to string and image-message carriers. Preserve legacy envelopes,
including historical numeric fields, byte for byte. Existing contextual
paragraph captures with `boundary_editor_json` remain a separate control and
do not acquire this format. The helper checks packet consistency; it is not
independent host authority. A legacy-shape downgrade remains possible until
the later producer and release gates prevent it.

Validate at the actual writer authorization and stored-proof boundary, including
completed and persisted interrupted records, single and paired offers, changed
host and forged top-level/nested combinations, and historical controls. Include
body, end and paired offers with and without selection; malformed or duplicated
choices and JSON; changed extents, owner and revision; both carriers; actual
old and new readers; complete authorization, in-flight and stored records;
and the standalone Build message and Rules paths or their verified exclusions. Use the
locked environment, an owned disposable App clone, exact-head independent
review, and reader-first deployment with the currently compatible rollback.
Demonstrate old-reader refusal at proof/admission and interrupted-recovery entry
points before provider redispatch or page mutation; a generic stored-turn load
alone does not revalidate writer proof and cannot qualify rollback.
The proposed serial successors are requalified #5253, a separate offer producer,
blank-page capture, and automatic placement. The user-visible workflow and the
general recovery goal remain incomplete until signed-in production acceptance.
