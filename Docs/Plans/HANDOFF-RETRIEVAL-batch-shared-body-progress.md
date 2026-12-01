# Batch section progress for one shared body read

ACTIVE serial successor to #5292, at `0b9b4dc2364c5ba07af1ebf4ac2397d245ffba80`.
The active shared retrieval goal authorizes deleting redundant trace round
trips when multiple consecutive selected sections share the same body read.
Scope is corpus navigation, the existing progress presenter and focused
progress/ordinary verification, and this handoff.

Coalesce the ordered starts before reading the exact body. A new body
retains its own before-IO boundary. Direct documents and search keep their
individual path. If physical materialization fails, only the successful
prefix closes under the existing observation batch owner. No grant,
claim, access, completion or citation semantics change. The retained
Q13 grant order permits counting how many writes are avoided.

Verify progress ordering and storage readback, ordinary selected Build
passages and Stafl interruption. Keep provider calls frozen.
