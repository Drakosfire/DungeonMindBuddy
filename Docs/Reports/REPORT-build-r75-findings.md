# R7.5c · Recap passages in Build

The optional reading surface uses an owner-only GET at
`/api/live/graph-preview/document-findings`. Supply managed_world_id,
document_id, operation_id, revision and run_id from the current receipt.
A saved document alone grants no permission. The server checks active page,
subject, World binding, campaign membership, revision and exact automatic
attempt before and after the read. Responses are private and uncached.

Version 1 echoes operation_id, revision, run_id, source_artifact_id and
content_sha256. Match all five against the active page and receipt before
displaying results. Fetch again when provisional work settles. A read never
schedules work, changes a decision or promotes a candidate.

## Findings

Each findings entry identifies a retained node, edge or source observation
by an opaque key, label and kind. The disposition is provisional, published,
held, rejected or unknown. Published describes the verified journal decision,
including reuse of an existing identity. Use the receipt for current Graph
support. Totals can include reader rejections with no retained candidate.

The first verified anchor supplies quote and a half-open start_byte and
end_byte range into the exact committed UTF-8 Markdown. An ambiguous or
missing anchor leaves those three fields null. Never guess a match from a
label or apply offsets to modified text.

## Earlier sessions

Pass the exact finding_key to receive that key and history in place of
findings. The lookup uses the retained label. Each result includes a session,
an excerpt and a relative Build href. It is a literal mention, with no
identity or publication inference.

The search considers up to 12 recent matching current Build recaps in the
same verified campaign, with a strictly lower session number. Enrolled pages
require current processing intent and the matching subject and binding.
Legacy pages use the current active World and committed input. The service
checks each excerpt against the saved digest and verifies the returned
pages are still active at the same revision. Draft edits, withdrawn pages
and Graph-only sources are outside this search. A miss cannot establish
that a character or event was absent from the campaign.

## Verification and rollback

The mixed case in test_build_ingestion_r0 exercises the owner-scoped read
before publication and after a crash recovery. It checks exact Unicode
offsets, campaign boundaries and a page discarded during history lookup.
test_hosted_native_graph_access covers extra selectors, foreign access and
owner transfer while a response is being prepared. Revert the consumer
before removing this read route. No data migration or replay is necessary.
