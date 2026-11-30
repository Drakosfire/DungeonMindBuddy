# RETRIEVAL: Reuse the validated ballot scope

ACTIVE under the [shared retrieval decision](../Design/DECISION-action-and-retrieval.md).
Serial successor to #5209 at Buddy base `13ba742337e3`. Branch
`codex/retrieval-verify-controller-once` in the shared retrieval checkout.
Write set is the shared native retrieval verifier, its exact pending proof
test, and this brief.

Verify the request and SDK response against the same validated owner and
source pins within each locked proof check. Preserve the standalone owner
verification, independent boundary checks, original scope hash, exact trace
and SDK proof, and codec. Use the existing valid, malformed, replay and
lost-access cases. Verify owner-check counts and the ordinary Stafl packet
and reopened citation. Use one disposable App fixture and fixture transports.
