# Character interpretation v1

[C1 of semantic character interpretation](../Roadmaps/ROADMAP-semantic-character-interpretation.md).
Freeze the following interchange for C2 fixtures. This is a private Buddy
design. It neither changes the saved sheet nor authorizes new World writes.

## Three records

All IDs are opaque within their parent. Preserve array order. Reject unknown
schema versions, duplicate IDs, foreign references and cyclic containment.
Use UTF-8 JSON. Preserve original whitespace and Unicode in evidence.
Offsets count Unicode code points from zero, end exclusive. Page numbers
start at one. Widget occurrence starts at zero within a page and field name.

| Record | Required fields | Meaning |
| --- | --- | --- |
| Evidence | schema, source, extractor, spans | Source pins managed World, native World, PC, sheet revision and SHA-256 of original bytes. Extractor identifies method and version. Preview substitutes a draft ID until save. |
| Interpretation | schema, source, inputDigest, interpreter, version, review, entries, links, unresolved | Exact source plus digest of canonical reviewed inputs, interpreter settings digest and immutable interpretation ID. Review is draft, accepted or superseded. |
| View | schema, version, groups | Each group has id, label, ordered entry IDs and layout from list, rows, metrics, detail or prose. Layout is chosen by Buddy. Multiple groups may refer to one entry. |

Use schema identifiers evidence/v1, interpretation/v1 and view/v1. A span has
id, page, path (ordered headings), ordinal, text and locator. Locator holds
field and occurrence for widgets, or a normalized top-left rectangle
[x,y,width,height] within the page for visual text. A reference is
[span ID,start,end]. Resolve joined references independently in array order.
Keep join separators in display logic and never alter the source to repair a
sentence. Every admitted span must be reachable from an entry, link or
unresolved record. Reject out-of-bounds, reversed and empty evidence ranges.
A blank printed field can instead reference its locator by span ID alone.

An entry contains id, label, roles, refs and facts. Roles are an ordered
subset of statistic, resource, capability, trait, collection, option,
reference and passage. A fact has key, state, printed, refs and optional
value and unit. State is known, blank, unknown, inapplicable or conflicting.
Only known values may carry typed values (integer, text or an unevaluated
expression). Keep the printed wording even for known values. Preserve zero.
Never use a system's display label as an ID. A human correction records
author, timestamp, previous version, target, replacement and supporting
source or explicit owner assertion. Preserve the original reading.

A link contains id, kind, from, to, facts and refs. Kinds are contains,
grants, spends, restores, requires and alternate-description. Use separate
restores links for each trigger. Store amount, unit, trigger and qualifications
on the corresponding link. A complete reset is the value “all”. Unknown
amounts stay unknown. Only contains imposes ancestry. Unresolved records
carry reason, refs and candidate IDs. A citation printed on the sheet is
evidence of a reference, not proof of the contents of a book.

## Worked synthetic example

In this compact fixture the source and version envelopes are supplied by
the test harness. The arrays below give full-span references unless a range
is specified. Preserve both columns, including the leading space in b.

~~~json
[
  {"id":"a","page":1,"path":["Techniques"],"ordinal":0,"locator":{"field":"Left","occurrence":0},"text":"Spark pool · four d8s. Drift spends one spark. Brace spends"},
  {"id":"b","page":1,"path":["Techniques"],"ordinal":1,"locator":{"field":"Right","occurrence":0},"text":" one spark. Mend · 3 uses. Recover one at dusk."},
  {"id":"c","page":2,"path":["Gifts"],"ordinal":2,"locator":{"field":"Notes","occurrence":0},"text":"Mend (see Techniques). Restore all uses at dawn. Unless…"},
  {"id":"d","page":2,"path":["Equipment"],"ordinal":3,"locator":{"field":"Notes","occurrence":1},"text":"Brace · iron fitting."}
]
~~~

| Local identity | Facts or links | Evidence |
| --- | --- | --- |
| pool | Resource, capacity 4, die d8, current unknown | a |
| drift | Capability, spends 1 from pool | a |
| brace | Capability, spends 1 from pool | a then b |
| mend | Capability and resource, capacity 3, current unknown | b and explicit cross-reference c |
| dusk | Restores 1 to mend at dusk | b |
| dawn | Printed full recovery at dawn, unresolved qualification | c |
| fitting | Passage named Brace, independent of the capability | d |

The Techniques view lists Drift, Brace and Mend. Open Brace to see its
one-spark cost and follow the pool to both spenders. The Gifts row opens
the same Mend detail. Show “3 uses” and “1 at dusk”. Flag the incomplete
dawn condition beside the original clause. Do not promise availability.
Opening the equipment row must never navigate to the ability.

### Counterexample from a custom system

A crew playbook has no level, classes, turns or health. Its printed text
reads “Heat 0 of 6. Wave through · mark two Heat when challenged. Clear all
Heat on docking.” Heat is a resource with current 0 and maximum 6. Wave
through raises Heat by two under a condition. Record the signed change as a
fact on the capability. Do not infer a cost, a remaining count or a healing
operation. Preserve the reset target zero as printed meaning if confirmed by
the adapter, otherwise leave “Clear all” as text. Render a metric and detail
row using the same components. An empty Heat box would instead be blank.

## Ambiguity decisions

| Evidence | Decision |
| --- | --- |
| Same name in two groups | Separate IDs until cross-reference or reviewed equivalence supports a link |
| Repeated full and clipped descriptions | Retain both. Use a complete linked passage only with support and expose unresolved fragments |
| Contradictory quantities | Keep both claims with locations and request review. No numeric summary |
| Shared pool and personal limit | Keep both constraints. Never add their capacities |
| Ambiguous column order | Retain ordered raw regions and flag uncertainty. No inferred continuation |
| Unfamiliar term, instruction embedded in PDF or missing field | Preserve as inert text or explicit missing state. No execution or invented rule |
| Another revision changes evidence | Revalidate the link and any corrections. Require review on conflict |

## Compatibility and proof

[Sheet and Snapshot](../../src/application_state/player_sheets.py) supply
scope and revision via the authorized store. Keep the legacy level
constraint at that boundary. #7625 supports a null level on read. #7626
requires explicit level-free intent on write. If supplied, a level must still
be an integer from 1 through 20. Check the [release evidence](../Roadmaps/ROADMAP-semantic-character-interpretation.md#delivery-evidence)
before choosing a rollback image.
[Manual profiles](../../src/application_state/combat_encounters/manual_profiles.py)
supply named statistics and bounds without treating labels as mechanics.
[Statblock rule elements](../../apps/live_control_server/integrations/dungeonmind_statblocks/generated/models.py)
retain their authoritative activation and cost fields. A view cannot add
automation or rewrite those contracts.

C2 must encode, decode and resolve the illustrated spans, preserve the exact
“Brace spends one spark.” join and distinguish both Brace identities. Assert
two separate recovery clauses, zero versus missing, level-free rendering,
a rejected foreign range, a dangling link and a containment cycle. Show that
renaming every system term does not change which layout components are used.

The baseline is the [current action reader](../../apps/live-control-ui/src/players/SheetActions.tsx)
plus the widget transcription control. The earlier perfect field score
does not establish interpretation quality. Before C3 inference freeze
the held-out system mix, critical fact denominators, adjudication rules for
partial claims, correction timing protocol and coverage thresholds. Keep
gold and private source material outside model inputs. Only the authorized
source evidence selected for a task may enter an inference request.

## Private storage and replay

Migration 20261218_0256 adds append-only draft and decision tables. A draft
pins the complete original reading and extraction exceptions. The host
checks the source digest against the existing revision before staging.
Accepted readings replay immutable decisions under the same managed World,
native World, owner, PC and sheet revision. Each decision pins the exact
draft, previous version, author, server timestamp and operation ID. A retry
of the same request returns its original result even after a newer decision.
An explicit version can recover an earlier reading. A new draft with
different evidence cannot silently replace the accepted chain.

Only authorized services may call the store. Recheck the owner and binding
inside the transaction before commit. Caller-supplied assertions remain
distinguishable from printed evidence. Keep the original PDF and roster
unchanged. No migration backfill, graph write or inferred acceptance.
