# Resolve a covering passage from its exact catalog

ACTIVE serial successor to #5294 at `0050901f4d24251cd216acbffd7ba9ffc69924ea`.
The shared retrieval goal authorizes removing repeated construction of each
unrelated section handle. Scope is the shared corpus coverage lookup, its
existing writer projection fixture, and this handoff.

An acknowledged handle carries an exact catalog digest and section ID. Narrow
to that catalog before matching the section. Keep search versus inspected
catalog order, exact selected handle, metadata refusal, source/revision/body
identity, byte containment, prior full-document exception, and read order.
The test's mock catalog now declares its existing Markdown selector policy.
The ordinary selected-read and recovery fixtures remain the wider checks.
