# Conversation experience roadmap

**First milestone:** prove that an ordinary hosted Build discussion can deliver readable prose early and keep that sentence in place through settlement. Build already has the narrowest end-to-end path for demonstrating this. Once that path is reliable, extend it to ordinary signed-in Plan and Play questions.

This is a proposed sequence for future PRs. The [goals](../Design/GOALS-conversation-experience.md) define the user outcomes and evidence standard. The [experience and architecture guide](../Design/DESIGN-conversation-experience.md) identifies implementation owners. Coordinate prose-streaming work through the [existing hosted reply issue](https://github.com/Drakosfire/DungeonMindBuddy/issues/3838). The graph crawl is separately assigned and supplies no prerequisite for this sequence.

## Starting point

| Surface | Baseline and gap |
|---|---|
| Build | Eligible signed-in discussion turns can carry ordered prose fragments. The provisional message and saved history row are separate render paths. The existing first-render mark alone cannot demonstrate that the GM read an early sentence. Object construction has its own preview semantics. |
| Plan | The ordinary Ask can receive progress. Its client path lacks a prose observer, and the route enables reply events only for Build. Plan edits and mixed structured answers need their own eligibility decision. |
| Play | The run-scoped question likewise waits for the completed prose. The value of an early answer is especially high during a live session. Run context and citations must survive settlement. |
| Index and hosted guest | Index has a separate controller and guest routes can use JSON. Keep these as complete-only controls. Broadening their streaming support is a later product decision. |

## Delivery sequence

Each row is an independently reviewable outcome. Land the shared transcript behavior before its surface adopters. Sequence Plan and Play to avoid competing edits to the common route and controller.

| Slice | Scope and dependency | Exit evidence |
|---|---|---|
| **1. Establish the baseline** | Begin with the existing browser timing and a hosted Build Send. Capture the same milestones on Plan and Play. Recheck the Build disconnect case where the failure-render mark was missing in the study. | Record first readable prose, terminal receipt, and saved answer for each run. Distinguish unsupported previews, offscreen text, and missing measurements. Record which wait dominates each observed turn. |
| **2. Keep one readable turn on Build** | After slice 1, reconcile provisional and saved content into one assistant message. Preserve reading position and focus through formatting and history refresh. Include keyboard and screen-reader behavior in this slice. | A long eligible reply grows in place. Verify following latest and reading older turns in side, bottom, and floating docks. Reverse terminal/history arrival in a controlled check. Confirm one final reply with working evidence. |
| **3. Stream ordinary Plan discussion** | After slice 2, connect the existing transport, writer eligibility, and shared renderer for ordered Plan prose. Preserve complete-only delivery where final assembly can reorder segments. | A hosted source-backed Plan Ask shows successive readable updates before completion. Its citation opens the expected support. A proposed change still requires review. |
| **4. Stream ordinary Play discussion** | After the shared route changes land, adopt the same contract for eligible run-scoped Play replies. | Send from an admitted run, read the opening sentence before completion, and open the final citation. Change surface mid-turn and verify the originating turn retains its answer. |
| **5. Verify continuity and recovery across routes** | Exercise scope and recovery in each adopting PR. After slices 2–4, close remaining cross-surface gaps in independently reproducible fixes. Include complete-only guest and Index controls. | Disconnect after partial text, reload before terminal, reopen saved history, then send a follow-up. Verify no duplicate POST, stale preview, lost question, or actionable unverified proposal. Record the user-visible outcome and any unresolved case. |

## Performance work that can run in parallel

After slice 1, compare time before writer readiness, time from readiness to first visible prose, and time from terminal receipt to the saved answer. Browser and server timings need a correlated turn and compatible clock basis. If most time is spent before writer readiness, send the trace to the owning backend workstream. If fragments arrive promptly but are hard to see, investigate transcript placement and rendering. If settlement dominates, inspect history refresh and reconciliation. Choose an optimization only after identifying the interval, then rerun the matched question and reopen its citation.

## Tracking progress

Attach the release revision, focused checks, and observed browser result to the implementing PR or owning issue. Link that evidence here when a milestone ships. Keep separate entries for Build, Plan, and Play so success on one surface cannot close another. Baseline measurements, implementation, and live acceptance are pending for this roadmap.
