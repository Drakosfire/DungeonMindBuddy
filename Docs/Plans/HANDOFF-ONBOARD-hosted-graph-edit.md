# ONBOARD: edit an owned World Graph

Status: ACTIVE. Alan authorized fixing the new-World Graph for creating a
one-shot. Serial successor to merged #5605, based on Buddy `origin/main`
`b2344d4754`, branch `codex/hosted-world-graph-edit` in this checkout.

An authenticated World owner can create objects and connect them from Graph,
using the existing prepare/confirm and operation-recovery flow. Enable the
already-implemented owner-scoped endpoints and capabilities; retain current
World ownership and origin rechecks, exact operation identity and revision
binding, and guest restrictions. Do not expand rename or delete capabilities.

Write lease: hosted route registration, Graph response route and entry configuration,
focused hosted and UI tests and their inventories, this handoff and the action
catalog. No shared runtime or database is leased. Prove owner create/confirm,
reopen and exact replay, foreign-owner and untrusted-origin refusal, binding
drift and owner revocation at write; exercise the actual registered routes.
Review exact head and run focused checks before merge. Deployment is separate
and follows the current release and persistent-state recovery procedures.
