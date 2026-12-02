# Finding current work and historical evidence

Use the current assignment and [agent policy](../../AGENTS.md) to establish
scope. When an assignment references an earlier handoff, check its open
dependencies, holds and ownership against the relevant PRs and revisions.
An old `ACTIVE` label grants no authority.

## Follow an evidence trail

Start at the owning contract or report, note its date and exact source revision,
then follow its links to the implementation, tests, receipt and original inputs
where available. Separate a proposal from implemented behavior, a reported test
from one you ran, and a merged change from an observed deployment. If an input,
receipt or environment is missing, say which conclusion it limits rather than
filling the gap with a newer artifact.

For examples of a bounded accepted decision and its limitations, see the
[ingestion baseline and retrieval history](../Reports/REPORT-ingestion-baseline-and-retrieval-history-2026-11-07.md).
The [lab guide](../../evals/README.md) routes to preserved experiments and
warns about paid providers and private sources. The [documentation map](../README.md)
links current domain guides and explains the non-authoritative export copies.
