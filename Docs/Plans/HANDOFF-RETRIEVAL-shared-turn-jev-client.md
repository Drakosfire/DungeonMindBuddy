# RETRIEVAL: Share the turn-scoped Jev client

ACTIVE under the [shared retrieval decision](../Design/DECISION-action-and-retrieval.md).
Serial successor to #5211 at Buddy base `6593d56015c8`. Branch
`codex/retrieval-share-turn-jev-client` in the shared retrieval checkout.
Write set is both callers of the shared retrieval loop, that loop, the
existing Stafl and Plan client tests, and this brief.

Use one transport client for all retrieval ballots in a turn. Keep each
ballot's authorization and outcome bound to its current prepared request.
Finish and release the client even after errors. A recovered terminal batch
requires no client. Leave intent opening, writer and action owners intact.

Verify the ordinary Stafl writer bytes and exact citation, client identity
across its ballots, the Plan success and failure closing cases, and recovered
Build closure. Use fixture transports and one disposable App fixture.
