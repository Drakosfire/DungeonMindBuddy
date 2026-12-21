# Buddy benchmark families

Choose a product question first. Run `python -m evals.families.inventory`
from the repository root to list the nine families. Append a code such as
`B03` for a JSON inventory with provenance and original denominators.
This command reads index metadata only. It never loads model inputs, gold,
sealed fixtures or a provider.

| Family | Where to start | Historical groups | Additional control arms |
|---|---|---:|---:|
| B01 Creative Partnership | [Creative Partner v1](../creative_partner/v1/README.md) · [Think With Me](../think_with_me/README.md) | 2 | 0 |
| B02 Campaign Understanding | [Campaign recall](../think_with_me/campaign-recall.md) | 18 | 0 |
| B03 Evidence and Grounding | [Ordinary retrieval](../README.md#ordinary-retrieval-benchmarks) | 24 | 0 |
| B04 Intent and Agency | [Right Action](../right-action-coverage.md) | 16 | 65 |
| B05 Authoring and Revision | [Act, show and undo](../plan-authoring-benchmark.md#act-show-and-undo) | 6 | 0 |
| B06 World Knowledge | [Graph memory](../graph_memory_layer/README.md) | 5 | 0 |
| B07 GM Workflows | [The Old Mill](../old-mill.md) · [Adventure to follow-up](../adventure-to-follow-up-benchmark.md) | 7 | 0 |
| B08 Campaign Ingestion | [Session events](../session_events_extraction_vertical_slice/README.md) | 7 | 0 |
| B09 Reliability and Authority | [Recovery](../../Docs/Roadmaps/ROADMAP-conversation-recovery.md) | 0 | 3 |

The table counts [85 historical groups](../pre-pi-cases.tsv) and
[68 additional control arms](../pre-pi-controls.tsv). It does not count
current workflows, unique questions or passes. Keep the original historical
[run and grade instructions](../pre-pi-inventory.md) and use the cited Git
source_revision for fixture paths and protocol_revision for the guide. Each entry has one primary family. Cross-links
show other concerns without adding a second score. Owners designate evaluation
responsibilities, without assigning a person or changing release authority.

## Consolidation decisions

- **Adapt** means carry the scenario forward. Validate the current entry,
  permissions, original success and failure criteria before giving credit.
- **Diagnostic** covers evidence about a component, choice or route. Keep
  each original menu and scoring key with its own version.
- **Regression** preserves a narrower guarantee. DO-IT tests continuation.
  Direct execution and undo remain separate. Lost acknowledgements and
  interrupted work belong to B09 even when invoked from another workflow.
- **Archive** retains reproducibility, outside routine qualification. The six
  MPNet settings share a 31-question index. Keep each historical measurement
  under its original setting. The earlier 90-case Right Action result does
  not substitute for the 96-case matrix.
- **Restricted** retains metadata only. The 15 temporal versions remain
  separate under one series. Identical local IDs across versions establish
  no semantic equivalence. Follow existing exposure and certification rules.

Preserve three subsets under their parents. The GM-only Mirathorn subset
has nine of ten cases. C2S23 read-only has five of 22 and C2S24 retrieval
has 20 of 27. The remaining cases still need their original permissions,
workflows and controls. No historical files or registrations are deleted.
An unmeasured current release can still have historical evidence.

## Registration evidence

[50 Buddy registration versions](registrations.psv) have a primary family,
OverMind key, canonical JSON SHA-256 and space-separated snapshot positions.
Positions in [REFS](registrations.py) start at zero and correspond to main
at 821266b1, then PRs 150, 178, 179 and 184. Each position names an exact
commit, independent of merge status. The same key and digest share a row.
A changed definition needs another row. Multi-family schedules retain a
single registration owner. For example, the supplemental schedule belongs
to B02 and also measures creative collaboration in B01.

With those Git objects available locally, run
`python -m evals.families.registrations /path/to/DungeonOverMind`.
The check compares every buddy-prefixed entry at those revisions. Use the
original catalog entry and frozen runner for the budget, sources and grading
contract. A registration gives no execution credit or permission to repeat
a spent schedule. Keep the [stopped attempts](../think_with_me/c3-stopped-2026-12-20.md),
[retained delivery discrepancy](../think_with_me/c3-retained-stop.md) and
[interruption](../think_with_me/c3-interrupted-stop.md) separate.
