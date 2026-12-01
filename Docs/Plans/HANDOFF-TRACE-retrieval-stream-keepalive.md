# Keep the pending retrieval stream connected during provider waits

ACTIVE follow-up to serving release #5442. Own the existing turn SSE stream
and its focused tests. In the signed-in production Mossglade smoke, recorded
hops and pruning were visible, but the browser entered recovery before the
server completed. The saved turn finished and its citation reopened.
Production nginx has a 120-second read timeout and the stream sends no
bytes during a quiet wait.

Emit occasional SSE comments on idle connections. The client already ignores
comments. Keep one turn owner and the existing outcome and disconnect
handling. Verify quiet delivery, terminal reply, and disconnect behavior.
Review main and the subsequent exact serving port before deploying.
