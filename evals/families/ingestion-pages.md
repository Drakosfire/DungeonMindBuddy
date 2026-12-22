# B08 · Import and document processing

## Question and scope

Can Buddy import both original Mirathorn files, reopen the correct
bytes and publish only supported claims in the intended scope?
[The deterministic control](ingestion-control-2026-12-21.md) uses
fixed evidence seeds and cannot answer this question. Preserve its
thresholds and scores separately.

Use the original two Markdown files in manifest order, each once.
World lore has no campaign. The general campaign notes are lore scoped
to longmont-c1. They are not a single numbered session. Keep this study
separate from recap processing, the PDF cases and historical projections.

## Preparation

Use ingestion_pages.inputs from the clean 674202b product root. Inside
the registered lab, pass fresh isolated App and Core identities and the
ordered rows to ingestion_pages.stage. The caller owns the fresh clones,
temporary directories, exact identity and removal checks. No background
workers. Require an empty catalog before creating the test World and
initializing its graph. Allocate untouched internal lore pages with
explicit processing enabled. Use the product source_import prepare and
commit, reopen the stored revision, check its byte hash, World, campaign,
class and title, then request processing against that exact revision.
Require two distinct page, request, revision, job and operation IDs.
Retain both the submitted source mode and the operation's recorded flags.

A queue entry alone proves no extraction or publication. The synthetic
preparation probe uses two unrelated paragraphs and no providers. Test
the saved-page boundaries with the family tests filtered to b08. This
adapter cannot launch the reader. Register runtime, input, authorization,
observation, budget and stop conditions separately before measurement.
