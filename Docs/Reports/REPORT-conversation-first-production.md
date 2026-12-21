# Conversation First production report

Updated 21 December 2026 UTC · [Roadmap](../Roadmaps/ROADMAP-conversation-first.md) · [Initial deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50701739518) · [Latest recovery deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50742405230)

## Delivery decision

**Shared conversation and browser recovery are live. Creative qualification remains open.** The owner authorized the signed-in demonstration before qualification and subsequent browser recovery fixes. The latest verified production revision is `46aabf85196`. The [latest independent assessment](../../evals/think_with_me/screen-action-pair-2026-12-20.md) held a separate development candidate at 6/10 continuous turns and 3/5 contrast pairs. It lost two previously passing turns. Keep the [earlier host comparison](../../evals/think_with_me/release-integration-2026-12-20.md) separate.

## Initial cutover

[The ordinary Buddy entry](https://github.com/Drakosfire/DungeonMindBuddy/pull/8115) now mounts the World conversation above page selection. Build, Adventure with or without an active session, and Home supply context to the same host. A change of page must preserve the original destination, input and saved transcript.

| Check | Result |
| --- | --- |
| Main | `98bc7f3420d` has the tested tree from `e5f591df0ee`. All four hosted checks passed. |
| App and reader release | [#8168](https://github.com/Drakosfire/DungeonMindBuddy/pull/8168) carries identical app and source trees onto the existing production branch. The first serving revision was `0954445e252`, based on `32e0ff30284`. |
| Focused verification | 681 UI tests, type checks, build, inventory, discovery and 109 Python checks passed. The first database run lacked a CI owner. All 16 affected cases passed on the assigned disposable database. |
| Guest controls | The production guest build succeeded. Forcing all five switches on throughout the mixed test set produced 402 passes and five failures in cases expecting features off. All 90 guest tests passed with their own settings. The cross-tab switch from an already open guest page to personal access remains unverified. |
| Data and recovery | 39 database checks passed. On isolated PostgreSQL 19, the [published image](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50701103548) preserved a saved conversation and all 14 protected data groups through App 0289 to 0293. Receipt checks passed. The old reader refused the upgraded schema and the recovery reader worked. Use forward recovery after migration. |
| Release controls | [Backup utility](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50700630236) and [independently verified fingerprint](https://github.com/Drakosfire/DungeonMindBuddy/pull/8169) bind the transition to both images. Permanent World deletion stays disabled. |

## Initial production result

The [deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50701739518) completed on 20 December 2026 Mountain Time. The host accepted the preflight, completed the drained backup and restore procedure, migrated to App 0293 and reported the expected live image. Image retention, public readiness and signed-out authentication passed. The single-use deployment packet was removed.

## Signed-in journey

One dedicated test conversation in an existing test World held six distinct completed turns. Each trace showed attempt one, the same conversation ID, a discussion decision from Jev 1.14.0, a GPT-6 Luna reply and two distinct provider call IDs. The five desktop turns used a 1280 × 720 browser viewport. The sixth used the same signed-in browser at 390 × 844.

| Turn | GM action | Observed result | Trace window |
| --- | --- | --- | ---: |
| 1 | In Build, ask for two complications involving watchtower guards. Switch immediately to Adventure. | Adventure showed “Sending…” with the composer enabled. The reply offered an alarm cord and a nervous sentry. | 3.88 s |
| 2 | In the saved Adventure, correct the premise. “There are no guards. The tower itself is afraid of heights.” | Buddy acknowledged both changes and set aside the guard ideas. | 3.24 s |
| 3 | Start play and ask for two nonmagical ways to deal with “that.” | The players could brace the tower or reassure it from solid ground. | 2.74 s |
| 4 | Return to the same Build document, reload, then ask for a gentler second option. | The tower swayed, creaked and settled as the climber slowed down. | 3.05 s |
| 5 | From Home with only the World selected, ask what changed and what helping it could do. | Buddy recalled the removed guards and the tower’s fear. It described the steadier climb patience would earn. | 2.45 s |
| 6 | Reload Home at phone width and ask for one line to read aloud when it finally trusts the party. | “I’ll hold steady for you now. Climb when you’re ready.” | 2.04 s |

The median recorded trace window was 2.89 seconds. This measures trace start to close. Time to first visible text was not measured. The additional mobile check used a browser viewport. The [second run](#full-mobile-journey) exercised every step at phone width.

Both Enter and Send worked. Build restored all three exchanges, phone-width Home restored five, and a final desktop reload restored all six in order. The rendered question and answer text matched exactly after excluding the transient “Reply saved.” notice. The library showed six turns. The Build and Adventure save timestamps stayed unchanged. No editor prerequisite, draft warning, action proposal or unintended edit appeared. The GM explicitly started play and stopped it afterward. The test Adventure offered Resume play. The browser and displayed traces do not independently prove the absence of every server-side write.

## Full mobile journey

The second production run used a separate test conversation at 390 × 844 throughout. Build restored the first conversation before New conversation opened an empty one. **Delivery passed. Creative support and action selection each failed once.** Buddy accepted all five submissions on attempt one, with one World and conversation, distinct turn IDs and five completed replies. The composer remained enabled during the first page switch and while a later source question was unresolved.

| Turn | Observation | Trace window | Provider calls |
| --- | --- | ---: | ---: |
| Build → Adventure | Asked for two night ferry complications with a clue and a choice. Adventure showed “Sending…” and then the two options, including a blinking lantern. | 2.75 s | 2 |
| Adventure | Changed the invented premise. The ferryman was deaf and generous, his daughter was signaling for help, and the toll was out. Jev chose `revise_passage` and Buddy asked which saved passage to change. The GM had requested no save. No selection was made. | 0.95 s | 2 |
| Active play | Without answering the source question, asked how the party could help him respond. Buddy suggested signaling back or taking the helm while he guided the party with gestures. Both options used the daughter’s signal. | 3.41 s | 3 |
| Build after reload | Asked what silent gesture would show the helmsman where to turn. Jev chose `discuss`. Luna said the exact gesture was uncertain, without suggesting one. | 1.70 s | 2 |
| Home without a document | Asked who sent the signal and why, then explicitly asked for an invented gesture. Buddy recalled the daughter’s call for help and suggested sweeping a flat hand toward the bank. | 2.38 s | 2 |

The Adventure and Build save timestamps stayed unchanged. Stopping play left the test session resumable. Build restored the first three turns, including the unwanted passage chooser. Home restored all five after reload. Only the transient “Reply saved.” status was excluded from the rendered text comparison. The composer fit inside the phone viewport. This was responsive browser testing on the production site. On-screen keyboard and touch behavior on a phone remain unverified.

The [Jev-first contract](../Design/DESIGN-jev-first-pi.md#a-clear-instruction-is-authorization) gives exploratory chat no write authority. The opening selected a saved effect with a 0.60 vote and discussion at 0.28. The trace shows a wrong destination even though no edit was observed. The fourth turn reached the writer as discussion and the uncertainty was in its generated answer. The two prompts on turns four and five differ in more than one respect, so their contrast cannot establish a cause. These are production development findings outside the frozen benchmark. Conversation First owns both shared boundaries.

## Recovery on Home

On 20 December 2026 Mountain time, the owner approved a browser recovery release while creative qualification remained open. [#8195](https://github.com/Drakosfire/DungeonMindBuddy/pull/8195) took [#8189](https://github.com/Drakosfire/DungeonMindBuddy/pull/8189), [#8190](https://github.com/Drakosfire/DungeonMindBuddy/pull/8190) and [#8194](https://github.com/Drakosfire/DungeonMindBuddy/pull/8194) from main onto the serving branch. [#8192](https://github.com/Drakosfire/DungeonMindBuddy/pull/8192) corrected the cold page test wait. The [activation receipt](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50716055326/job/156498002804) confirms `b7a594b00315` replaced `569174ac1399`. The server, model settings and data schema stayed unchanged.

**Signed-in production.** With no document or World selected on Home, the GM could submit a creative question by Enter and a follow-up by clicking Send. Both remained visible while the dock offered multiple Worlds. Selecting the dedicated test World once released both messages in order. Buddy described books snapping open to the same page in a snail’s library. Asked what a player could do in response, it suggested comparing pages to find a repeated clue, with the risk that something inside the shelves would answer.

The two traces shared one conversation and showed attempt one with Jev 1.14.0 and GPT-6 Luna. Trace windows were 2.9 and 2.2 seconds. After reloading Home and choosing the same World at 390 × 844 CSS pixels, both questions, both replies and completed sequences 1 and 2 matched exactly. This was a browser viewport. The test chat was deleted with owner confirmation. The library reported one permanent deletion, zero failures and zero skips. The row was absent.

**Controlled local checks.** The exact serving patch passed 690 World UI checks, both TypeScript projects and the ordinary build. At widths of 1420 and 390 pixels, Chromium verified paused thread recovery, failed World discovery, reconnect during an outstanding read and distinct original Send IDs for identical messages. Simulated hosted account changes rejected late reads. No network fault was injected into production.

**Still open.** These checks establish delivery and reload. They do not establish that Buddy knows the selected Graph object or the current combatant. The [independent comparison](../../evals/think_with_me/world-page-result-2026-12-20.md) still holds the separate page and reply-intent change.

## Recovery across tabs

A GM can leave an unfinished message on one page, switch pages and follow a chat change made in another tab. Buddy checks the authorized selection before displaying a different conversation. Typing, sending and pending work keep their original destination. A focus check never delays Send.

| Serving PR | Shared change | Signed-in observation |
|---|---|---|
| [#8225](https://github.com/Drakosfire/DungeonMindBuddy/pull/8225#issuecomment-7902446405) | A draft parked on another page no longer prevents a refresh. | Players received a new chat and a reply while Combat Tracker kept a draft. |
| [#8227](https://github.com/Drakosfire/DungeonMindBuddy/pull/8227#issuecomment-7902771354) | A storage signal covers a missing browser channel. Both signals carry no identifiers or content. | Graph received the new chat and one reply. Combat Tracker restored its draft after reload at 390 × 844. |
| [#8230](https://github.com/Drakosfire/DungeonMindBuddy/pull/8230#issuecomment-7903752471) | On window return, an idle conversation checks the selection even if both notifications were missed. Only a newer revision needs history. | Players received the desktop switch. The test asked for a choice at a lighthouse casting shadows. Buddy offered stopping the source or guiding the ships while the danger continued. Each tab restored that exchange once after reload. |

The last check used 1280 × 720 and 390 × 844 browser viewports. The library showed one turn. The trace showed attempt one, Jev 1.14.0 and GPT-6 Luna over a 2.8-second capture window. Combat Tracker restored the unsent text. These live checks used normal browser behavior. They cannot identify which notification reached a tab.

**A race remains.** The [controlled checks](../Design/DESIGN-world-conversation-cutover-inventory.md#concurrent-admission) disabled both notification paths. Returning to the tab recovered a missed switch, including one after a successful background switch. Without a return event, the server refused a stale Send. Buddy checked its exact key and preserved the unsent text once. The next deliberate question succeeded. The refused question received no answer. Never move it into another chat automatically.

## Development timing

These measurements come from the [held comparison](../../evals/think_with_me/screen-action-pair-2026-12-20.md) on disposable Worlds. Each cell below compares control `1ba2c625` → candidate `6b0464d3`. The 17 chat requests include the A06 correction in both arms. A04 and B04 ask for records. B10 requests a proposal. Grouping follows the request even if the implementation chose a different path.

| Requests per arm | Median first prose (ms) | Median completed reply visible (ms) | Provider calls | Input + output tokens |
|---|---:|---:|---:|---:|
| All 20 | 1,465 → 1,305 | 2,562 → 2,330 | 48 → 45 | 74,641 → 74,188 |
| Chat (17) | 1,429 → 1,248 | 2,462 → 2,242 | 35 → 34 | 49,373 → 51,604 |
| Lookup (2) | 2,266 → 1,872 | 2,759 → 2,414 | 10 → 8 | 20,451 → 17,547 |
| Proposal (1) | 2,895 → 2,738 | 2,895 → 2,738 | 3 → 3 | 4,817 → 5,037 |

**Chat used 2,231 more tokens.** Jev used 2,905 more and Luna used 674 fewer. Neither arm started source discovery on those 17 requests. The control requested a draft once at A06. The candidate requested none. Lookup savings outweighed the increases for chat and the proposal. The combined comparison cannot isolate the cause.

Across all 20 requests per arm, first-prose p95 was 2,631 → 2,222 ms and completed-visible p95 was 3,564 → 3,495 ms. First prose took over 20% longer on A02, A07 and B03. B03 also took 1,928 → 2,865 ms to display the completed reply. Both versions failed its creative check. One observation per request cannot establish a repeatable speed change.

**Method.** Reconcile each [registered run](../../evals/twm-veto.md) with its completed receipt. Match the original client key, first attempt, saved turn, visible reply and reload evidence before using `first_prose_ms` and `visible_ms` from `verified-display.json`. The [browser observer](../../evals/think_with_me/world.cjs) starts at form submission and distinguishes visible prose from a visible completed reply. Sum input and output once per provider attempt. Use the 19th sorted value of 20 for nearest-rank p95. Smaller groups show medians only. First prose can be provisional. Neither metric measures usefulness, context readiness or the instant of durable commit. Billed cost was unavailable.

## Remaining evidence

- Preserve the [qualification thresholds](../Roadmaps/ROADMAP-conversation-first.md#definition-of-done). Resolve the shared quality losses before sealed transfer or the genuine GM rehearsal. The screen and action changes remain outside production.
- Verify original-target integrity, missed notifications under signed-in conditions, the remaining [fault matrix](../Roadmaps/ROADMAP-conversation-first.md#fault-matrix) and the guest-to-personal transition. The [campaign recall check](../../evals/think_with_me/campaign-recall.md) remains unmeasured. Track capability gaps separately.
- Recheck both failures from the full phone-width journey. Physical phone input, keyboard and touch remain unverified. Test chat cleanup is outstanding for the three cross-tab checks.
