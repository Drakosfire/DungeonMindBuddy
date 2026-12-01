# Build adoption of the shared bounded opening

ACTIVE serial successor to #5268 at serving-source 0708c404d58d3cc35e9f8f7e4b3ed618fde62dfd.
Follow historic Plan 0ff4a6941 and the shared checkpoint design. The write set
is the shared Plan/Build driver, native corpus discovery and execution readers,
APP search operation, ordinary Build checkpoint test, and this handoff.

Use the same navigator, discovery grant, and detached observation as Plan.
For fresh Build turns, bind the grant to the exact settled source event and
check live Build access through the owning APP transaction. Source-free turns
bypass the driver. Remove the fresh Build lexical search offer by settling
discovery before the first ballot. Leave historical modes readable, with
per-read checkpoint order, exact citation reopening, and explicit expansion.

Use the ordinary Build checkpoint fixture with the final batch, interrupted
grant, and interrupted observation. Prove the settled search precedes the
first ballot and the result can be reopened from the exact saved citation.
Use the existing disposable evaluator and retain its teardown. A compatible
rollback reader is required before activating this producer.
