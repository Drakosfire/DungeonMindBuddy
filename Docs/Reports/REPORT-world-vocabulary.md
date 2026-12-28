# One vocabulary for World assertions

## Goal and ownership

Use the same terms in current reads and writes across recap, Markdown, manual
authoring, Graph, Build, Players and Combat. DungeonMind owns immutable
knowledge revisions, source support, visibility, publication and recovery.
Buddy owns its semantic profile and producer qualification. WorldKeeper
continues to coordinate governed authoring. This extends the existing
[Graph writing](../Roadmaps/ROADMAP-graph-writing.md) and
[Players inventory](../Plans/ROADMAP-players.md#inventory-from-the-world-graph)
work.

## Measured baseline, 2026-12-28

The GM World overview at the inspected head was complete for that audience.
It contained 16,042 admitted assertions on graph v2, profile 4, record storage.
These counts describe that read only. They cannot authorize rewriting a
hidden assertion, a stale head or a historical revision.

| Unit | Count | Disposition |
| --- | ---: | --- |
| Names and summaries | 7,092 | Preserve literal values |
| Classifications | 3,440 | 2,348 replacement candidates, 1,092 unchanged |
| Relationships | 5,510 | 3,067 forward replacements, 3 inverses, 10 canonical, 2,180 extension assertions across 12 terms, 250 requiring review |

The classification candidates comprise 1,628 event, 347 item, 250 mystery,
77 group, 20 creature, 13 faction, 10 organization and 3 thread assertions.
The 347 item assertions name 320 distinct subjects. A count of subjects is
not a count of possessions. The admitted relationships use 59 distinct
predicate terms. The first audit pooled classifications by entity across campaigns and
flagged 229 cases. Restricting each edge to its own campaign and unscoped
World facts raised this to 250. Of these, 208 have missing or non-unique
endpoint classifications and 42 fail endpoint rules. One of the 208 also
requires an ownership versus membership decision. Do not discard these or label them resolved by
a spelling change. Review the actual evidence and preserve supported narrower
meanings. An unresolved decision blocks automatic promotion.

Reproduce with the pinned Buddy environment. In an authorized read, pass
the complete assertions from `EntityReadService.list_entities_with_assertions`
to `graph_memory.vnext.vocabulary_audit.audit(assertions).report()`. Check
the completeness and pin before counting. The report groups terms by result,
with a distinct item subject count and separate outcomes for different endpoints of the same predicate.
Do not publish private custom terms, record IDs, passages or source pins.
Use `pytest -q tests/test_world_vocabulary.py` for catalog closure and controls.

## Decisions

[The crosswalk](../../src/graph_memory/vnext/world_vocabulary.py) uses
DungeonMind's pinned world-object-v7 catalog, which contains the 13 kinds
and 40 predicates including the names in threat-v1 and world-object-v1
through v6. Property vocabulary is separate. The recap catalog shares 35
of its 73 ordinary predicates by spelling. Profile 4 omits located_at,
appears_to, communicates_with and governs. Its manual vocabulary was an
opt-in addition in 9ebe97bc02f. Recap creation still used Buddy labels.
Changing only the old graph would reproduce the drift on the next import.

* Use the domain kind where the meaning matches. A generic character has
  no proven player or NPC role. Keep that distinction and check both possible
  endpoint permissions for role-independent relations. A clue, campaign or
  session beat has a separate meaning. Do not turn a clue into a mystery.
* Keep input spellings at the producer boundary. Check direction before the
  endpoint kinds. An asserted child relation can be expressed with the parent
  as subject. Keep the exact original source and the old revision. Do not
  synthesize a second assertion. A label such as belongs_to needs its sense
  resolved first. Containment, location, holding, possession and ownership
  remain separate.
* Distinct extensions retain their own policies, including evidence for
  precedence, campaign timeline placement and reported statements. The
  crosswalk does not grant publication. Arbitrary user-authored predicates
  need explicit review if they collide with catalog terms.
* Preserve exact historical profile descriptors and old revision reads.
  Current consumers must not union two sets of item or relationship terms.

## Cutover order and acceptance

1. Verify the complete current record set on a disposable copy. Retain
   the original IDs, source/evidence references, time, scope, audience,
   claim state and order. Core's additive profile transition cannot change
   facts. Its ordinary record append refuses closed rows. Use a reviewed
   replacement transition with parent checks, independently verified receipt,
   replay, stale refusal, complete before/after comparison and recovery.
   Never rewrite an old row body in place.
2. Update reviewed recap and automatic Markdown (including record identity
   matching), first-World compilation, connected pages, creature drafts,
   manual and Graph relationship writers. Cover dynamic namespace builders
   and fixed predicates. Check WorldKeeper conversion and prepared retries.
   Inspect event placement, known characters, creature selection, retrieval,
   Build links, graph labels, Players inventory and Combat. Keep the old
   release away from the new head until recovery has passed.
3. On a copy, prove reviewed links from the sheet PC to recap identities.
   Require exact IDs and campaign scope. The inspected sheet PC has no
   relationship to the recap character. Simply accepting both item labels
   would recover zero direct PC-item pairs. Verify three dated possessions
   via the reviewed identity. Review acquisition and bottle identification
   against the actual source spans. The latter support is shared by eight
   characters and five items. Shared evidence is a lead only. Preserve
   unknown quantities, offers, unrelated later instances and containment.
4. Rehearse restore, compare graph and product behavior, then cut over under
   the deployment and World publication fences. Validate the actual served
   image, both campaign views, historical reads and a new write on disposable
   data. Record the final audit, remaining decisions and recovery location.

## Current writing and reading boundary

Use `classification` for a reviewed source kind and `directed` for a
relationship with both endpoints. The Graph picker accepts canonical labels,
refuses ambiguous ownership and requires explicit endpoint order for inverse
labels. A missing profile permission never licenses a custom spelling.
The recap compiler and automatic Markdown share the same kind table. Repeated
source labels for the same term cannot determine identity by iteration order.

Profile 5 completes the four missing world-object-v7 predicates. Use Core's
additive profile transition on an exact parent. Existing immutable descriptors
retain their historical grants. The current Graph picker excludes the obsolete
alliance declaration. Historical receipts do not authorize creating a new
assertion under that spelling. Profile 4 retains its original manual capabilities.
Older, restricted Worlds require profile adoption before a newly canonical
predicate can be published. Do not downgrade it to a custom edge.

First-World review preserves a role-neutral character, clue or quest through
materialization. The compiler qualifies each reviewed type and checks directed
endpoints before binding. Source-only preparation requests the additive World
profile for additional domain relationships. Neither an ambiguous label nor
an incompatible endpoint is permission to create a custom relationship.

The legacy review protocol still needs its exact original label set and
ordered endpoint matrix to authenticate sealed receipts. Derive the terms
from the same catalog, preserving that ordering. New graph reviews, candidate
admission and both fresh dispatch paths must refuse ambiguous ownership,
including prequalified old requests without receipts. Automatic Markdown
checks the actual classification against both role permissions for a generic
character. Event chronology can inspect the earlier descriptors' retained
events. Profile 5 takes only the canonical Event term.
