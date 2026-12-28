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

## Rehearsal and verification, 2026-12-28

The complete owner-authorized snapshot has 16,211 assertions, 169 more
than the original GM presentation. It has 3,492 classifications, 7,192
literal assertions and 5,527 relationships. Always use an authenticated,
complete record export for migration. A presentation census alone would
miss rows and misclassify some endpoints.

On an isolated restore, adopt profile 5 with exact data equality, then
replace 2,371 classification references and 3,337 relationships. Eight
relationships need reversed endpoints. The review distinguishes an event's
location from an item's container and an association from legal ownership.
The inverse from the immediate child restored all original assertion bodies
and position overrides. Retrying the request after later revisions returned
the historical receipt. The second restore used the limited table owner and
verified the original, profile, vocabulary and final exports independently.
The App restore matched its fingerprint. An associated-file extraction
matched all 2,328 entries on the rehearsal snapshot.

A second failure was independent of vocabulary. Old converted source proofs
can outlive a position rewrite. Core now follows an unbroken sequence of
identical supported records. A gap or changed support still fails. Verify
this through the source-bound preparation and commit authority, including
receipt recovery. A matching name or a shared passage is insufficient.

Use separate, reviewed identity links scoped to each campaign. Retain the
original recap holder and date the custody claim at the supporting session.
A later offer alone leaves possession unchanged. Unknown quantities remain
unknown. Neither a creature grant nor a light band follows from an item name.
The generation tool remains a future producer.

### Recovery boundary

Follow DungeonMind's `Docs/Runbooks/RUNBOOK-record-vocabulary.md`. The live
operator requires matching parent, export, replacement and source-request
digests, the deployment lock, drained writers and fresh paired backups.
Preserve the profile request, command, intent, inverse and four prepared
packets privately. A deployment receipt alone cannot prove a World change.
After subsequent writes the original inverse is stale. Repair forward from
the verified current head or coordinate restoration of the matching graph,
App and files only after ruling out intervening writes. Never roll back to
an older reader against a converted World.

## Production cutover

[Serving PR #9731](https://github.com/Drakosfire/DungeonMindBuddy/pull/9731)
installed the reader and writers. The initial activation supplied the
rendered bundle digest instead of the authorized template digest. The stage
guard rejected it before any write. The [image-only deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52220047391)
used the unchanged image, guest policy and verified template. Preserve the
two distinct digests in release notes. Use the template from the successful
deployment receipt when staging. Never substitute the mounted filename.

Core 0055 and profile 5 passed the live checks. The runtime role still
lacks UPDATE. The private paired backup is under the operator's
`buddy-vocabulary-*` directory dated 2026-12-28 at 03:55 UTC. Its
`release-pins` names the matched App archive and review journal volumes.
The canonical export hash matched the limited-owner rehearsal. Original,
profile, replacement and final exports authenticated, with 3,177 entities,
1,832 evidence records and one alias preserved. All original assertion
IDs, metadata and order survived. Twelve reviewed identity links for six
players across two campaigns and two dated custody assertions brought the
total to 16,225. No item nodes needed creating.

All 3,492 classifications and 5,541 relationships use their selected terms.
The final relationship census counted 3,139 qualified domain pairs and
2,193 extension uses. Keep 209 historical endpoint issues visible for
review. In 143 cases a type is missing, 43 have multiple types and 23
pairs fail the declared role constraints. These are existing assertions,
with their original evidence and history. Never use the spelling change
as evidence that an endpoint has a more specific role.

### Product verification and remaining latency

On serving revision `e69bd4c2cad`, the signed-in Players sheet showed two
possessions in the first campaign at sessions 5 and 15. The second showed
three at sessions 3, 20 and 20. Expanded histories named the original
holder and offered source references. Direct historical projection showed
neither acquisition before its supporting session. The World-only view
requires explicit campaign selection to see campaign-scoped custody.

A busy period produced session verification 503s and failed readiness
deadlines. A server-side 200 after 135 seconds did not deliver a usable
browser result. A graceful drain and restart of the same image restored
readiness. Browser checks then passed with inventory response starts at
32.4, 30.6 and 19.0 seconds. These timings are slow. Multiple simultaneous
record reads were observed, but the checks did not isolate a single cause.
Measure cold and warm reads with concurrent Graph and recap traffic before
attributing the delay. Do not weaken source or admission checks to fix it.
