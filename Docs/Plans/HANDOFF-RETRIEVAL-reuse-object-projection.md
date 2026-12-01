# Reuse the Graph object catalog within shared driver passes

ACTIVE serial successor to #5290 at `b7e3370f7909752adf025e19e5b0e504b75b1961`.
The shared retrieval goal authorizes the driver and its selected-object
materialization helper to delete duplicate inversion and hashing of one
exact query in a single pass. This handoff is the only documentation change.

Share one immutable projection within Build's validation, read and offer
pass and one per Plan/Play candidate or selected-read pass. Do not retain
it across query changes or use it as authority. App State still validates
exact durable read grants, evidence, and replay. Q09's retained frozen
query is nearly 1 MB. No provider payload, selection, or ranking changes.

Verify existing object-catalog ordering and non-object controls and ordinary
Build, Plan and Play Graph turn boundaries on one disposable evaluator clone.

Ordinary Play Graph verification exposed a missing citation identity
projection after #5281 deferred the query. Extend this serial slice to
the shared completion identity helper and existing Play graph fixture.
Use the exact settled query owner for citation normalization and validation.
The fixture now prepares the source and query on matching pins.
