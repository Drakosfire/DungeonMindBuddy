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
Demonstrate old-reader refusal at writer proof/admission. Prepared-object
recovery is a separate entry point: the old service can complete an intact
persisted proposal without revalidating its input, as observed below. Do not
claim it refuses new records. Before a future producer emits them, establish
a compatible-reader rollback floor or a separately reviewed fence; qualify
recovery effects and stale/tampered-owner controls at the owning boundary.
A generic stored-turn load does not revalidate writer proof and cannot qualify
rollback. This reader-only release emits no new records.
The proposed serial successors are requalified #5253, a separate offer producer,
blank-page capture, and automatic placement. The user-visible workflow and the
general recovery goal remain incomplete until signed-in production acceptance.

## Development evidence and open gates

On the uncommitted reader after `ef4ad6bf35de`, ten focused projection and
packet controls passed with locked Core `85d8835`, WorldKeeper `1eeb283`, and
GenerationEngine `bd4abcd`. Three authenticated synthetic HTTP cases then
passed with one disposable App clone and scripted providers (three existing
Pydantic serializer warnings): body, end with selection, and paired offers
with a persisted interruption. They verify exact writer proof, reject forged
top-level availability, and reject changed caret, offer extent and World in
the complete host commitment. A first three-case run failed before dispatch
because the temporary future producer wrapped the public helper rather than the
lower-level helper used by the route; the corrected retry used the same clone.
One unit attempt also used the wrong image content type; its corrected retry
passed. These are synthetic tests, not a production emitter or live acceptance.

An exported copy of the actual previously deployed source at `80030f3bb454`
rejected a synthetic interrupted offer proof with `Native writer changed or
omitted its exact surface work`; this reader accepted the same proof. A generic
stored-turn load is not this verification. In a separate synthetic interrupted
case, the actual old service completed an already persisted proposed action;
one completion was recorded, a second direct recovery was a no-op, and the
proposal and saved page were unchanged. Parent-process scripted call counters
did not change. A corrected rerun in the same clone made HTTPX sends and
non-loopback Python socket connections fail inside the old-service subprocess;
recovery still completed with those hooks configured, no page change, one completion,
and a no-op second direct recovery. Static inspection also shows this path does
not dispatch. This is a direct service experiment in the owned clone, not an
HTTP or live rollback qualification. The first attempt supplied a pending-only
authorization callback to a non-pending receipt and failed safely; the corrected
receipt-specific retry passed. Stale principal/pointer and altered-owner controls,
exact-head independent review and release qualification remain open. The export
and one owned clone are retained only until these checks finish, then removed.

Independent static tracing found old prepared-proposal recovery validates the
retained proposal, host action, acknowledged writer and output, but does not
reconstruct the stored writer request against the work commitment. The single
direct recovery result above is not proof of HTTP behavior or stale/tampered
owner handling. Those controls are needed before relying on rollback after the
future producer emits records. A reader-only release emits no new format.

On code head `428c2e1a54ca`, 17 selected projection and authenticated HTTP
cases passed with seven existing serializer warnings. Two broader focused unit invocations stalled without output after partial
progress and were terminated; their results are incomplete and not counted.
Use narrowly selected known-fast entry points for further verification.
