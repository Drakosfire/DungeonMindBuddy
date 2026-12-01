# Check Build source eligibility at App State

ACTIVE serial successor to #5281 at serving-source `788878973b509e737ccc0ea059bbce030dcf3557`.
The shared retrieval goal authorizes deleting the adapter's redundant work
scan and repeated execution fetch. Scope is the host Build preparation
adapter and this handoff. The App State owner checks evidence-seeking work
against the locked execution before invoking Core. It keeps both live access
checks and claim, retry-leaf, receipt and source bindings.

The existing App State grounded-work tests and ordinary preparation,
reopening and revocation cases establish the boundary. This deletion does
not establish a measured latency saving.
