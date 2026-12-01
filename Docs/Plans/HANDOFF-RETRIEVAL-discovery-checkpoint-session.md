# Reuse the guarded checkpoint session for Build discovery

ACTIVE serial successor to #5275 on serving-source 65576c7310bdc7abf5a2f5bcb734f5adf2c10407.
Write set is the shared driver, ordinary Build checkpoint fixture and this
handoff. Apply the shared checkpoint contract and the existing session owner.

Run Build's initial search grant and observation through the same guarded
session as subsequent corpus reads. This replaces standalone full-turn
reload and rebind for those two commits with the existing owned-prefix
append path. Keep the separate grant and observation transactions, current
access checks, claim fence, detached Core capture, and replay refusal for
an unresolved grant. Plan and Play retain their established owners.

The retained Build cohort reached its first evidence ballot at 7.424 s
median. The trace cannot assign the full pre-ballot interval to storage.
The ordinary checkpoint fixture checks exact search order and one of each
committed event, final writer citation reopening, and interrupted source
grant/observation handling. No new provider calls for local verification.
