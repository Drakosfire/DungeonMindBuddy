# Index reader before activation

App 0295 admits an Index origin only in the same draft-free World branch
as workspace. The stored origin remains `index` with the original instance.
The editor draft origin type stays unchanged. A World receipt must identify
the same World and origin. This migration replaces the two origin checks in
the installed turn validator without rewriting rows or replacing triggers.

This reader does not route fresh requests. The existing complete-only
Index path still owns legacy operations. Activate fresh routing separately
after verifying the installed validator, reader compatibility, historical
receipt replay and original-operation retry. Keep a compatible reader
after new Index World writes and recover forward. Never resubmit a saved
command as a new user request.

### Index activation after App 0295

Fresh draft-free Index requests for the current World follow Domain → Action.
The Graph owner can offer Add and Create-and-Connect through the same catalog
as Connect. The selected tool resolves typed arguments. Graphless legacy
requests remain separate. The regular Home composer uses workspace.

For an existing v1 Index receipt only, match the original submitted fields.
A journaled direct write used graph mode none. Preserve that normalization
only for its old fingerprint and reject newly attached references. Reopen
the original result or recover its owner receipt without a second write.
