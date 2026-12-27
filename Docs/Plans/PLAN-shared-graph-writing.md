# Shared graph writing, manual authoring and conversation

[Roadmap and release gates](../Roadmaps/ROADMAP-graph-writing.md) · Each numbered
section is one serial PR depending on its predecessor. G1 starts from main.

## Shared writes

### G1 — Extract the existing writer without changing confirmation

Move the single-object and single-edge intent construction from
[Graph Explorer](../../apps/live_control_server/services/native_graph_explorer.py)
behind a Buddy service. Keep its current route, operation store and recovery.
Accept a host-bound principal, World, expected revision, evidence and typed
operations. Derive scope and visibility from authorized context. Validate
nonblank names, allowed kinds, predicate direction and visible endpoints.
Do not expose raw WorldKeeper operations to clients or the model.

Compare prepared intent and receipt with existing fixtures. Test whitespace,
wrong World, denied role, stale head, duplicate edge and changed payload under
the same operation ID. Measure catalogue reads on a representative World.
Keep existing visibility checks until targeted reads prove equivalent.

### G2 — Commit one creation and its edge together

Reuse [Connected Pages](../../apps/live_control_server/services/connected_page_native_graph.py)'s
ResultOf pattern for a request-local new endpoint and a durable existing one.
Support either direction. Keep page-specific evidence handling in its adapter.
Use one change intent and one recoverable receipt. Reject dangling references
before committing. Do not chain two HTTP writes.

Prove an invalid edge leaves no new object, a lost response recovers both IDs,
and concurrent retries commit once. A different operation creating a namesake
must not silently reuse an identity. Return affected IDs for targeted refresh.

## Manual authoring

### G3 — Make Add and Connect single deliberate saves

Reuse current Graph controls, initially for supported people and locations.
Show World, name, kind and directed relation in context. Save authorizes exactly
the displayed change. Keep preparation server-side. Recheck permission and
binding at commit. Update the interaction contract and UI guidance together.

Exercise create and connect separately, cancellation, double-click, denied
access, stale selection and reload. No model call. Never show success on timeout
until receipt recovery confirms the result.

#### Managed change receipts

A managed client may send `X-Buddy-Graph-Response: change-v1` to
`/api/live/native-graph-explorer/confirm` or `/api/live/native-graph-explorer/operations/read`.
The default response still includes the canvas on commit. Snapshot commits
retain their original response. Preparation, rejected, unknown and missing
operations keep their existing response schemas and recovery instructions.

A verified record commit returns `dmb_native_graph_change_v1` with the
operation ID, managed and native World IDs, binding version, committed
status and a nullable `change`. Match those identities before using it.
A null change confirms the save but grants no IDs or details. Do not
repeat the write. Discard stale display data and recheck access.

For visible changes, `kind` identifies the operation. Creation returns
`created_node_id`, a link returns `assertion_id`, and combined creation
returns both together. The original request used `expected_revision_id`.
The operation published `committed_revision_id`. Core checked visibility
at `verified_revision_id`, which may have advanced. These IDs permit
targeted readback. They do not certify the contents of an older canvas.
Recover a lost reply through the same operation ID.

#### Incremental display after a verified save

A GM can request a display token with `X-Buddy-Graph-Display: 1` on
a compact graph read that uses `X-Buddy-Graph-Projection`. Keep the
opaque response header only with the exact display returned or
revalidated by that read. A 204 revalidates the cached projection.
Discard the token whenever the display, actor or World changes.

Keep the optional `X-Buddy-Graph-Revalidation` header with that exact
projection and its byte-derived `X-Buddy-Graph-Projection` value. Send
both on the next compact Graph read. After checking current access, the
server can return 204 from the registered record head, Core source epoch
and App support generations. A missing or stale proof uses the existing
projection read. Discard both validators when applying a display edit.

Send the token in `X-Buddy-Graph-Display` alongside `change-v1` on
confirmation or same-ID recovery. The server checks the principal,
binding, World scope, parent, verified child, descriptors, Core source
epoch and APP 0294 document and map generations. The verified source
receipt must account for the only epoch increase since the graph read.
An eligible response
adds `display` with a replacement `token` and nullable `node` and `edge`
in the expanded canvas format. For creation, add the new node and its
two represented assertions. For a connection, add the directed edge
and one represented assertion. Apply both together for connected creation.

Require the matching operation, revision, IDs and existing endpoints
before applying the update. Never apply it to an incomplete listing.
Discard the old projection validator and graph digest. Use the verified
revision for the next edit and request a full read for canonical export.
A missing or mismatched token or a visibility change can omit the display.
In that case refresh the graph independently
of the verified save. Never retry a write to refresh the display.

### G4 — Create a missing endpoint inline

From object details, search permitted objects. Offer explicit creation beside
matches. Keep relationship direction and origin visible. Submit through G2.
Verify existing selection creates only an edge, inline creation persists both,
and failure preserves form input without an orphan. Cover duplicate names and
keyboard operation in both directions.

## Conversation

### G5 — Authorize one bounded graph command

Register a typed tool in the supported GM conversation runtime using the
[existing interaction tools](../../apps/live_control_server/services/hermes_graph_interaction_tools.py).
Start with create, connect and create-with-connection. Bind authorization to
the user's current explicit instruction and active World. Resolve aliases on
the host. Document the permission change in the interaction contract, action
catalog and owning benchmark. Keep unsupported surfaces read-only.

Test direct instructions against speculation, quoted commands, retrieved
prompt injection, player requests, cross-World targets and ambiguous names.
Ask only for the missing distinction. Revalidate after clarification.
No saved Build page prerequisite. Prove dispatch with a controlled tool call.

### G6 — Enable the complete turn and recover the result

Enable the tool for eligible turns. Persist the operation key before dispatch,
bind it to the turn action and canonical payload, and cite the initiating user
instruction under its audience. Render links from verified receipt IDs only.
Recover on reconnect without replaying a new write. Keep host IDs out of model
inputs. Update selection evaluations and product guidance.

Run a signed-in command, reload Graph, query from a fresh conversation and
retry the turn. Check exactly one object and edge. Test clarification followed
by a World switch and a commit whose response is lost. Leave free-form fact
editing, identity merges and autonomously inferred conversational writes out.
