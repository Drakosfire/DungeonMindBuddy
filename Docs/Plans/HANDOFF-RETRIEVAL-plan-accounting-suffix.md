# Validate provider accounting at append

ACTIVE under #5188, serial after #5195 at `d5abedaa53ce`. The private
Plan session already owns a fully validated prefix, guards its stored image
and checkpoint, and checks prefix identity before appending. Reuse that proof
to validate provider accounting only for newly appended authorizations.
Recovery, full reconstruction, and independent readers keep their full checks.
This does not replace the other execution validators or change stored events.

Write set: this brief, `native_execution.py`, `native_plan_session.py`, and the
existing Plan session owner test. Verify a non-provider append skips known
accounting, while full reloading verifies it. Use retained Q06 execution events
to compare accounting visits. No provider or primary writes.
