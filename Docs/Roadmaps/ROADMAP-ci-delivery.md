# Faster Buddy delivery

Active · Buddy CI workstream · 16 December 2026

Make routine delivery one request for an approved revision. Reduce first-attempt failures, time to usable production and operator intervention. Keep database changes separately recoverable. [Study and run data](../Reports/ci-delivery-2026-12-16/study.md) · [Deployment runbook](../Runbooks/RUNBOOK-buddy-production-deployment.md)

## Work in order

Deliver serially from current main. Record PRs, evidence and outstanding decisions here. Advance independent work when host evidence is unavailable.

1. **Transport and 502 attribution — active.** All 13 retried routine deployments and two retried App fences failed initial SSH connection. Compare failed and successful attempt timestamps with host admission, firewall and network records. Both workflows already try twice. Distinguish pre-connect timeout from interrupted execution. Correlate [known public 502 during replacement](ROADMAP-conversation-recovery.md#L140) with public readiness samples during the next authorized release. Capture service, UTC, route template, run, attempt, status and request ID for polling and registry errors. Never publish credentials, raw host logs or customer data.
2. **Reliable monitoring and transport.** One observer per run. Replay read failures, rate limits and terminal states against fixtures. Back off with bounded jitter, show last known state and age, keep unknown outcomes explicit. Verify no write on status failure. Fix connectivity at the identified boundary. Only retry dispatch with proof of no remote execution and a still-eligible release. Otherwise reconcile the live revision and receipt first.
3. **One routine dispatch.** Pass verified digest to activation. Preserve independent retry by digest, serving-parent check under lock, immutable identity, holds and release ownership. Separate everyday runbook from first install. Generate receipts and reuse unchanged host evidence. Test stale parent, interruption, migration exclusion and concurrency.
4. **Build reuse.** Compare cold and warm UI and backend releases including transfer time. Cache trusted locked inputs with credential isolation. Verify invalidation on guest flags, dependency and toolchain changes and retain ancestry checks.
5. **Targeted checks.** Separate frontend discovery from backend-only inventory changes. Map rules dependencies before narrowing. Replay mixed, unknown, deleted and renamed paths and historical failures. Keep required checks and conservative fallback. Coordinate with #2298, #2302 and #2288 before changing selectors.
6. **Compatible batching.** Take newest eligible waiting revision during bursts with a record of included changes. No delay for lone changes. Never supersede active work, cross migration fences or release another thread's held work.
7. **Availability and closeout.** Evaluate measured interruptions against the cost of a second slot. Protect in-flight turns and single writer ownership. Verify the selected approach through public probes and the affected signed-in workflow. Document remaining risks and rejected complexity.

## Acceptance

Compare next 50 eligible routine releases against the study. Report failures separately, first-attempt success, successful p90 including retries, public 5xx duration and merge-to-verified time by revision. Targets are at most one transport retry per 50, routine p90 below 90 s (139 s baseline), warm backend publication below 90 s (126 s mixed baseline), one dispatch and zero duplicate activations. Report missing samples explicitly. Keep migration backups, restore proof, branch protections and recovery checks.

## Transport evidence · 16 December

Paired first and final job logs for the 15 initial SSH timeouts. Fourteen
eventually succeeded. All pairs used runner 2.338.2 and image version
20261111.635. None contained HTTP 502 or Bad Gateway. These logs cannot
observe agent polling. Both deploy lanes now distinguish SSH phases and
label public check failures. Host correlation and live verification remain open.

## Observer

[Run observer](../Runbooks/RUNBOOK-buddy-actions-cutover.md#observe-an-actions-run)
verified on Actions run 49984294436. Simulated gateway recovery retained the
attempt and age. No live agent-side 502 has been attributed yet. Host-side
readiness can also fail before the runner's public checks execute.

## One routine dispatch

[Opt-in compatible activation](../Runbooks/RUNBOOK-buddy-actions-cutover.md#publish-and-activate-in-one-run)
passes the verified registry and image digests to the protected deploy workflow.
Check the first approved release for elapsed handoff time, unchanged guest
configuration and receipts. The independent digest retry remains available.

## Inventory scope

Keep both check names and Python inventory. Skip frontend setup, npm install,
typecheck and discovery only for an exact merge-base comparison restricted to
backend Python, Markdown under Docs and the release workflows listed in
test-inventory.yml. Manual, unknown and mixed inputs run full discovery.
The 100 first-parent commits through 8cf61bbbd085 included 81 touching
tests/test_*.py (including nested directories) or UI .test. paths. Eleven
met the path restrictions. This estimates avoided jobs, not release latency.
Replay included both sides of cross-boundary renames, deletion, contract edits
and stale base. Existing #2298, #2302 and #2288 use different workflow files.
The denied revisions `800a` and `550975` stay on their original branches.
Do not retry or transfer those revisions to another branch.

## UI cache pilot · db58e2a0b984

Local Linux amd64 Buildx 0.36.1 and two isolated BuildKit 0.26.2 builders.
A disposable scratch target copied only dist from production ui-build.
A fresh builder importing the 206 MiB local mode=max cache exported the same
7.63 MB result in 3.99 s versus 19.74 s without cache. Cold cache population
took 27.18 s including 5 s export. No hosted transfer is included.

Changing only VITE_HOSTED_GUEST_GRAPH from 0 to 1 previously reran the
2.2 s npm install. Declaring flags at compile time preserved the install hit.
Guest build elapsed 19.45 s before and 17.31 s after in single trials.
Both variants matched their original dist trees byte for byte and differed
from each other. This proves invalidation and local reuse only. Compare hosted
transfer and total publish time before enabling a shared cache by default.

## Delivery record

| Change | Evidence | Open verification |
| --- | --- | --- |
| #7496 SSH and public status | Both lane scripts exercised with simulated faults | Match live UTC to host admission, proxy logs and runner results |
| #7497 run observer | Followed 49984956677 from in progress to success | Identify the next real polling 502 |
| #7499 compatible dispatch | Protected reusable workflow and immutable receipt tests | First authorized compatible activation |
| #7500 inventory | Hosted 49986127173 took full path for workflow change | Confirm hosted skip on eligible diff and assess rules coverage |
| #7501 UI layer | Byte-identical builds with guest Graph off and on | Include transfer costs in hosted cache decision |

[Batch before dispatch](../Runbooks/RUNBOOK-buddy-actions-cutover.md#combine-compatible-work-before-dispatch)
using existing release ownership and PR receipts. Never cancel a submitted
request to create a batch. On the next compatible burst record the included
PRs, publications avoided, activation count and per-change verification.
The first live cohort and final measurements are outstanding.

## 17 December evidence

- [Inventory run 50143860816](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50143860816)
  passed both checks on #7519. The verified release diff skipped frontend
  setup, npm install, typecheck and discovery.
- #7519 passed the named environment secret into the activation job.
  [Run 50144036640](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50144036640)
  reached SSH on attempts 1 and 2, both connection timeouts before activation.
  150 external readiness samples at two-second intervals returned 200 on the
  predecessor. No cutover occurred in this sample.
- For the 50 recent routine deployments in the [original cohort](../Reports/ci-delivery-2026-12-16/runs.csv),
  matching first-attempt job logs to runner cloud showed 10 timeouts among
  16 AWS runners and 3 among 34 Azure runners. Both groups also succeeded.
  Host ingress correlation is needed before attributing cause.
- Rules-only regression runs tests/test_rules_only_parent.py. Its direct
  fixture closure includes the session and play helpers, database fixture,
  global hooks and agent route test helpers. Six unrelated application-state
  suites are excluded from this trigger only. Keep other tests, production
  paths, fixtures and manual checks. A first-parent replay of 300 commits
  through 901cd0f8bb5 reduced matches from 128 to 123. The seven removals
  were 66bf7f5d0c8, d9af4dcba97, ee188c5620f, c4ea1810786, 1d524a9bf54,
  3a4cb23f154 and 60d9f088119. Triggering on the command definition and runner
  added 4ac03c918a4 and 40bcbb48c8d. This estimates paths, not elapsed savings.

### Pinned source preparation

[Rules run 50145854681](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50145854681)
took about 160 s between tool setup and the patched Hermes receipt. A shallow
blobless fetch was followed immediately by a full checkout. Two concurrent
fresh local preparations on 885fd9c76f3 compared the original (two HTTPS Git
helpers, 7.68 s) with a shallow fetch including blobs (one helper, 4.12 s).
The manifests matched byte for byte, including patched Git tree
273cf1275e98dee76410b8802e3eb297f4893d96. The installed import test passed.
This removes a network round trip. One pair cannot explain hosted variance.

### Retire the patched agent build

Saved discussions with World facts disabled still started the worker. Route those
requests through Buddy's Responses client, retaining parent authorization and
capture for Rules, scoped history and saved selection bounds. Verify the HTTP
route and Plan and Play replay before retiring the worker checkout, patch,
package registration and installation steps. Keep historical receipts readable.

[Runtime cutover #7522](https://github.com/Drakosfire/DungeonMindBuddy/pull/7522)
passed 69 hosted Rules checks including direct lookup and Play replay. A clean
production install exposed one hidden requirement. Graph preview imports YAML,
so Buddy now declares PyYAML directly. The production app registered 452 routes
without run_agent. The locked install no longer checks out or patches an agent.
Remove the layer-specific retirement step without widening Docker pruning.
The activation fixture covers image retention and rollback independently.

[Install removal #7523](https://github.com/Drakosfire/DungeonMindBuddy/pull/7523)
passed the four automatic checks. Manual World ownership also selected the old
SDK suite. Its portable checks and direct discussion regressions passed without
the package. Keep provider diagnostics and bounded graph summaries in Buddy.
Exclude the SDK host, client, dispatch, query, IPC and plugin implementation
from Docker. Historical receipts, session pointer fields and tool schemas
remain readable. They do not require the SDK. Historical SDK experiments and
worker integration tests outside the serving build cannot run on this lock.
Use the original revision for historical reproduction.

### Verified compatible activation · 17 December 2026 UTC

[Run 50157606990](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50157606990)
advanced bd7b9c011472 to 5141e9cba540 with one publish and one activation.
The range included #7519, #7520, #7521 (superseded by #7523), #7522, #7523 and
#7524. AWS published in 99 s. Azure authenticated on attempt one and the
activation job took 92 s after a 5 s handoff. Stage and live receipts agreed on
image 61a94d00f624. The final probes returned 200 for readiness and 401 for
anonymous current-user. The SSH credential handoff is verified. This does
not explain the earlier connection timeouts. The active host helper was
not replaced by the image release.

| Measurement | Previous run 50144036640 | This release |
| --- | ---: | ---: |
| Build and image checks | 59 s | 52 s |
| Publish and registry verification | 22 s | 26 s |
| Entire publish job | 98 s | 99 s |

Locked Python setup took 7 s in 50155062815 and 3 s in 50156489842.
These individual observations do not establish a sustained speedup.

A separate public readiness client recorded 147 attempts at two-second
intervals with a four-second timeout. Of these 127 returned 200 and 17
returned 502. Three later requests timed out without an HTTP status.
Compose began recreating the single container at 21:08:40. The last good
sample started at 21:08:39.584, the 502s ran from 21:08:41.584 through
21:09:13.585 and the next successful request started at 21:09:15.585.
The container started at 21:08:44 and reported healthy at 21:09:17.
The GitHub observer reported no 502. The timing implicates single-container
replacement in this public outage. Proxy logs are still needed to diagnose
the later client timeouts and any separate API polling failures.

Signed-in Build and Adventure opened. Two saved Prep turns with World facts
disabled completed and reappeared in history. The follow-up matched the scene.
The first reply misidentified whether the title contained a location and the
Prompt panel lacked an execution trace. Reproduce title delivery and trace
capture with a synthetic saved Plan. Retain the labeled disposable chat until
that comparison is complete, then remove just that record.

Next measure cold API imports and lifespan separately before adding a second
serving slot. Reduce the time between process start and readiness first.
Compare a read-only warm standby with the measured interruption only if a
single writer and in-flight requests remain protected. Keep hosted cache
transfer and the 50-release cohort open.

### Worker startup

The 5141e9cba540 serving logs put process announcement at 21:09:12.909 UTC,
28.37 s after Docker start. ASGI startup completed 2.76 s later. In an
isolated container on the same host with no traffic, credentials, network
or mounts, importing the application took 14.57 s followed by 0.38 s
collection. Deferring cyclic GC during imports took 10.91 s plus 0.60 s
collection. Peak RSS rose from 505212 to 536992 KiB. This single pair is
sensitive to filesystem warmth. Keep the pre-readiness collection and
freeze. Compile the server package at image build because the existing
environment only precompiled installed dependencies. Compare the next
production start against the serving timestamps and track transfer costs.

### Production handoff and publication cost

[Release 50168544263](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50168544263)
served 6c8022957624 on the first attempt. Docker start to listening fell
from 31.7 to 15.4 seconds. Activation took 65 instead of 92 seconds.
All 112 public readiness requests and 55 HTML home requests returned 200
across replacement. The 28 generic home probes retained their expected 404.
The previous deployment produced 17 sampled 502s. Signed-in navigation
opened a saved Adventure and retained its World in Build.

Queueing still cost up to 18.6 seconds for readiness and 14.2 for HTML.
Short deadlines and writes already in flight remain exposed. Keep sampling
on future releases. Do not replay writes to mask failed responses.

Publication rose from 99 to 122 seconds, leaving total time at 191 versus
196 seconds. Checkout took 16 seconds. Try 32 commits of main first and
restore full history for serving PRs or incomplete first-parent evidence.
Keep the existing release checks in both paths. Compare checkout, build
(77 seconds) and registry upload (26 seconds) on the next publication.

### Hosted compiled UI cache

Use the protected main publisher to save only the static UI copied from
the verified image before registry login. A fresh local Buildx comparison
produced byte-identical 7.65 MB output with the ui-build named context.
Key on the selected Git UI tree, Dockerfile, Docker ignore rules, platform
and every guest switch. Extend the key if compilation reads another tree.
Serving PRs bypass reuse. On misses or failed manifest comparisons compile
normally. Increment the key version to retire a broken immutable entry.

Compare full publish jobs including cache save and restore against the
122 s baseline. Check for the named context and absence of UI compilation
on the warm runner. Keep image labels, registry digest checks and activation
independent of the cache. Stop reuse if transfer outweighs the savings.

### First activation sample · 17 December UTC

Count a workflow with a requested routine activation once, including
failed attempts. Exclude App fences and publication-only runs. Report
workflow elapsed time separately because combined runs include publication.

| Run | Path | Attempts | Workflow seconds | Outcome |
| --- | --- | ---: | ---: | --- |
| 49944424039 | Separate | 1 | 67 | Success |
| 49985973264 | Separate | 2 | 283 | SSH timeout then success |
| 50090694198 | Combined | 1 | 113 | Missing credential |
| 50091353934 | Separate | 1 | 92 | Success |
| 50105547911 | Separate | 2 | 169 | SSH timeout then success |
| 50144036640 | Combined | 2 | 225 | SSH timeout twice |
| 50157606990 | Combined | 1 | 204 | Success |
| 50168544263 | Combined | 1 | 197 | Success |
| 50175016243 | Combined | 2 | 249 | SSH timeout then success |

Four of nine workflows succeeded on the first attempt and seven eventually
succeeded. The three latest activation requests after credential verification
all succeeded, one after a retry. Four workflows in the broader sample hit
a transport timeout. Track the remaining releases before reporting the
50-release p90. The 197 and 204 second combined times include queueing.

### Hosted publication results · 17 December UTC

| Job | Checkout | Build and checks | Registry | Publish job |
| --- | ---: | ---: | ---: | ---: |
| [Prior](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50168544263) | 16 s | 77 s | 26 s | 122 s |
| [Cold AWS](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50174698764) | 10 s | 51 s | 19 s | 89 s |
| [Warm Azure](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50175016243) | 10 s | 50 s | 20 s | 88 s |

Both runs skipped the full checkout. AWS saved the UI in 2 s. Azure restored
the exact key in 2 s, loaded the named context and skipped UI install and
compilation (7.1 and 35.2 s cold). These steps run concurrently with Python
and system packages. The runtime apt step grew from 13.9 to 28.7 s and
the dependency apt step from 7.2 to 14.4 s. A one-second job difference
across clouds cannot establish typical savings. Measure reuse of the pinned
Debian layers separately before extending caching to the backend.

The AWS activation timed out connecting at 22:40:51–22:41:22 UTC.
After confirming the unchanged healthy predecessor and release queue,
a failed-job retry on Azure activated the existing digest in 63 s. The
operator cannot read SSH admission records. Compare that interval against
22:42:17 UTC on the host before attributing the timeout. Production served
4826b31ed7a7 with matching staged and live receipts. The process listened
after 16.3 s. Signed-in Build opened the test World and Adventure rendered
its saved document. Readiness returned 200 and anonymous identity returned 401.

Two overlapping public sample windows each recorded 210 HTTP 200 responses,
alternating HTML home and readiness with a 60 s client timeout. No sampled
502s. Peak latency reached 19.35 s across replacement. Two concurrent HTML
responses interleaved in the log, so their individual timestamp mapping is
uncertain. Keep the queue and single writer while investigating shorter
pauses. This trial used two publications for the cache comparison and one
activation, so it establishes no publication savings from batching.
