# Index acquired passage extents by exact source

ACTIVE serial successor to #5287 at serving-source `1290ad8a187763ca6d4eaa3f722888454c6c5510`.
The shared retrieval goal authorizes this deletion in the shared corpus offer
builder. The slice owns that builder and this handoff. It has no storage,
ranking, selection, or wire changes.

Delete cross-source extent comparisons and the second settled query lookup.
The previous coverage predicate required the same artifact, revision and
body digest, then checked enclosing bytes and the full-document exception.
Use that exact triple as the in-memory index and keep the byte and
full-document tests. Rebuild only for the current immutable offer pass.
Q09's retained result had nine batches marked for review. This change keeps
those review decisions and the same offer set, while avoiding unrelated
comparisons as acquired extents grow.

Verify focus and expansion, the inspected-document section rule, and an
ordinary pending Build checkpoint with exact passage reopening.
