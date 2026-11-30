# RETRIEVAL: Reuse validated Plan writer proof events

ACTIVE under the [shared retrieval decision](../Design/DECISION-action-and-retrieval.md).
Serial successor to #5212 at Buddy base `26ef8034475b`. Branch
`codex/retrieval-reuse-writer-proof-prefix` in the shared retrieval checkout.
The write set is the native writer proof and this brief. Related Plan hot-path
drafts #4554 and #4547 change controller admission and source offers separately.

For current Plan writer proof, reuse the decoded execution when slicing the
producing prefix. The full receipt and execution still cross their strict
codec, and the prefix still goes through the exact work, evidence, Rules and
structured request verifiers. Preserve old receipt normalization, provider
authority, rollback, checkpoint settlement, and exact wire bytes.

Verify the existing focused ordinary readonly Plan writer checkpoint tests,
including exact atomic admission, recovery from interrupted settlement and
rejection of modified native inputs. Use one disposable App clone and the
existing local fixture transports.
