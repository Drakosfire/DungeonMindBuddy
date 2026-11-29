# Stafl retrieval continuation fixture

The historical Build conversation used a working draft titled **Stafl's Chronology**. The opening request had no prior dialogue. The continuation had one prior exchange. Pin the editor revision and permitted target separately before executing an ordinary replay.

## Retained editor projection

Both requests offered a contextual paragraph target with a working draft available and no selection or caret. These are the exact heading paths and candidate passages from the retained opening requests. They establish the ambiguity of the opening request. A fresh isolated editor fixture can reproduce this projection without copying unrelated page history.

| Heading path | Candidate passage |
|---|---|
| Start with a spark | A place, a person, a strange rumor. What makes this corner of your world worth exploring? |
| Start with a spark → The place | What do we see, hear, and feel when we arrive? |
| Start with a spark → The people | Who belongs here? What do they want, and who stands in their way? |
| Start with a spark → The unexpected | A secret, a tension, or a choice that could change everything. |

## Opening user request

> This page is going to be a timeline of the player character Stafl, retrieve the first several session and summarize Stafl's impact

Buddy asked which existing paragraph should anchor the timeline and whether to insert before or after it. The retained attempt took 846.4 seconds. It composed the writer request after 825.8 seconds and supplied 101,336 writer input tokens to produce the question.

## Follow-up

The continuation carried the original request and the placement question as part of the structured clarification reply. The recorded answer was:

> Fill the page

The effective user question was:

```text
Continue my original Build request using my answers below.

Original request:
This page is going to be a timeline of the player character Stafl, retrieve the first several session and summarize Stafl's impact

My answers to your clarifying questions:

Question: Where should the Stafl timeline go on this page—which existing paragraph should I use as an anchor, and should I insert it before or after that paragraph?
My answer: Fill the page
```

The retained continuation took 603.1 seconds and proposed a page-body preview of Longmont Sessions 1–5. It did not save or publish. Page-body scope is consistent with the actual follow-up. A test for insertion at a confirmed anchor needs a separately labeled variant with an explicit insertion answer.

## Acceptance

- If the pinned opening editor context requires placement clarification, ask the targeted question with zero new page, Graph, or corpus reads and no page mutation.
- Bind the exact follow-up to the pending timeline request. Preview the page-body draft within the admitted page revision. Retrieve only necessary evidence and reopen delivered citations to exact source spans. Require confirmation before apply.
- Use the insertion variant to prove that the anchor and surrounding page are preserved when insertion is explicitly requested.
- Compare source reads, Jev calls, latency, and citation reopening using retained evidence and isolated qualification. Keep primary data unchanged.

## Provenance

Conversation `acf78db9-4078-42ab-a0c7-002b3e4b024b`, World `elderwyld`. Transcribed the utterances from the retained opening request's `state.user_question`. The hashes identify the exact opening wires and are host-side evidence.

| Attempt | Turn | Prompt reference | SHA-256 |
|---|---|---|---|
| Opening | `12a0aabc-f691-4e3b-b54e-f414ccba80d8` | `ae9e011f-19e1-449e-959a-6e9c0b8d4887` | `042b00b9e8efe4863e71399cfcd45d5a74785c1bc77d189292c972d023cff787` |
| Follow-up | `18e7bacb-4650-4b31-9688-acaa8968a73f` | `9e91942f-87ec-425e-b446-7a4ea8a6325a` | `7acda1863e5447ca8ca54a7f12768ddae022b1ab131bc617caa347ea513b2e12` |
