# Project only the protected Build selection response

ACTIVE serial successor to #5285 at serving-source `50d5a43efe87e7822ddad3b0b2939d044591eb77`.
Scope is pending Build selection proof in App State, its existing protocol
fixture, trace projection and its PostgreSQL test, and this handoff. The shared retrieval goal authorizes this deletion.
The parked #5241 draft is outside the slice.

Delete the full trace transfer from pending Build native selection. PostgreSQL
projects the exact after-snapshot material for the claimed provider attempt
and trace binding, preserving duplicates for the same validator to reject.
Storage, trace ownership, event admission, and exact bytes stay the same.
Retained Q09 had ten such response captures. Its largest response was 27,470
UTF-8 bytes, and the completed trace was 545,589 compact JSON bytes. This
measures object sizes and does not imply PostgreSQL wire sizes or timing.

Use the existing pending selection proof, stale claim, and ordinary
checkpoint/recovery tests. Keep the paid cohort frozen for this change.
