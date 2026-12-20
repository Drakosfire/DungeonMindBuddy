# DungeonMindBuddy delivery study · 16 December 2026

**Decision.** Keep GitHub Actions and the current host. Make the normal release a single request for one reviewed revision. Reduce the number of container replacements, fix unreliable SSH access, and reuse unchanged build work. Retain a separate migration path. A new orchestrator would add operational work without addressing the observed failures.

## Evidence and limits

Reviewed [main at 28e69ddb90c](https://github.com/Drakosfire/DungeonMindBuddy/tree/28e69ddb90c/.github/workflows), Dockerfile.production, deploy/production, AGENTS.md, production runbook and CI handoff. See [521 run records](runs.csv) and [236 sampled steps](steps.csv). Public Actions REST workflow runs, latest 50 per workflow per UTC window, Dec 5–6 and Dec 15–16. Busy lanes fill the cap in hours. The two busiest release samples largely represent Dec 6 and Dec 16. This is a recent comparison, not a daily average or a causal time series. Times use updated_at minus created_at on successful runs, including delays between attempts. P90 is sorted index floor(0.9 × n), counting from zero. Failed and cancelled runs remain in the CSV. Step examples use the reported job attempt, with separate first-attempt job IDs for recent release retries.

|Workflow|Earlier successes, median / p90 seconds|Recent successes, median / p90 seconds|
|---|---:|---:|
|Publish image|49 · 110 / 156|49 · 126 / 215|
|Routine deploy|48 · 56 / 66|49 · 67 / 139|
|App fence|1 · 240 / —|6 · 327.5 / 558|
|Inventory|38 · 75.5 / 90|44 · 76 / 87|
|Verifier guards|8 · 30 / 35|5 · 34 / 41|
|Rules runtime|No comparable PR runs|35 · 141 / 211|
|Legacy import|No comparable PR runs|31 · 82 / 100|

The earlier rules and legacy samples consist of failed push records, including zero-duration entries. Do not compare those with executing PR jobs. The recent legacy sample also includes 13 failed push records. App fence has too few observations for a trend. The manual hosted validation, ownership and predecessor backup utility workflows are outside these samples. No evidence they run on every PR. The seven samples do not measure review wait, agent polling, merge-to-dispatch gaps, browser checks or total user downtime. Publication and deployment are separate dispatches. Their two medians sum to 193 seconds today versus 166 earlier, a planning estimate only. Do not pair runs by proximity or workflow head SHA. The release revision is an input.

## What actually slows delivery

1. **Transport dominates slow deploys.** 13/50 routine releases needed more than one attempt versus 1/50 earlier. All 13 first attempts timed out connecting to SSH, including [one that ended failed after four attempts](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49805844981). Both retried App fences had the same first failure. Successful routine deployments took 65 seconds median with one attempt and 136.5 with retries. Of 14 successful deployments over 90 seconds, 12 were retries. GitHub's run start timestamp can reflect a later attempt. Treating that difference as queue time would misdiagnose the problem. Both workflows already allow two connection attempts of 15 seconds each.
2. **Image publication is slower even without retries.** Single-attempt successes rose from 108 to 124 seconds median. [One recent job](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49904350746) spent 18 seconds checking out, 75 building and 21 publishing. The UI build took 51.5 seconds within that parallel build. A prior example took 47.5 seconds. The workflow fetches full history for ancestry checks and uses Buildx --load followed by Docker push without explicit cross-run layer cache. Two recent first attempts failed pushing with unknown blob and one failed resolving Dockerfile frontend credentials. [#7462](https://github.com/Drakosfire/DungeonMindBuddy/pull/7462) already isolates credentials. Check recurrence before changing that boundary.
3. **CI has a new meaningful cost.** Of 23 overlapping successful head SHAs, rules took longer than inventory on all 23, by a median 46 seconds. Compare parallel jobs by the last required finish. In [one rules run](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49909610366) 94 of 125 job seconds went to regression and lint. The trigger includes every server service and application-state path. In [inventory](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49884302308), frontend took 73 seconds including 49 typechecking while Python inventory took 11. Both jobs launch even for backend-only test changes. Inventory has barely changed in speed. Recent initialization failures predate the shared isolated PostgreSQL change in [#7467](https://github.com/Drakosfire/DungeonMindBuddy/pull/7467). Measure the new version separately.
4. **One serving process creates a potential interruption.** Nginx points to one loopback endpoint. activate-buddy-release replaces the Compose service in place, waits for health, then checks the live identity and public readiness. [One replacement](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49886013145) spent 2.2 seconds recreating and 17.5 from started to healthy. [Another](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49879537900) spent 42.1 and 23.5 seconds respectively. Neither interval measures actual outage. A running process may still answer while draining or before the health poll. The 120-second stop and 330-second readiness limits are ceilings. Cutting them risks interrupting turns or provoking recovery. The external check was under five seconds in the sampled successful routine jobs.

## Resolve the 502 ambiguity

No 502 was established as the cause of the reviewed first-attempt failures. SSH connection timeouts happen before the remote command. A status reader can fail while a deployment succeeds. Agent-side HTTP traces, host firewall logs and contemporaneous proxy access logs were unavailable. A [previous live test](../../Roadmaps/ROADMAP-conversation-recovery.md#L140) recorded a Buddy reload returning 502 during replacement. This establishes an occurrence only. The frequency and source of agent polling errors remain unknown.

|Observation|Next action|
|---|---|
|GitHub status API or agent connector returns 502|Record UTC, service, route template, run ID, attempt, HTTP status, request ID and elapsed time. Show last known state and age. Retry only the read with jitter at 2, 5, 10 and 20 seconds. Honor retry headers. Fall back to a direct run read or link. Leave state unknown if exhausted.|
|Buddy public readiness returns 502|Correlate proxy upstream status, container start and local readiness against the same UTC timeline. Keep the failed sample. Require a successful public check before marking live.|
|Registry error|Record operation and digest. Check whether upload completed before retrying the same immutable artifact.|
|SSH timeout before command|Compare runner access attempts with host firewall, SSH admission and network records. Permit one bounded fresh-runner attempt only with positive evidence no command was sent and the release is still eligible.|
|Disconnect after command may have started|Read live revision and durable receipt before any replay. Never infer failure from missing status.|

Use one status watcher per run. During a normal rollout sample public readiness from outside the host every two seconds from just before replacement to 30 seconds after readiness. Preserve status codes and timestamps only. Do not log headers containing credentials or response bodies. If there is no public outage, keep the single container. If repeated interruption matters, evaluate a second loopback slot with a switch after readiness only for compatible releases. Prove single ownership of workers and writes first. A short visible maintenance response is cheaper for a personal project if downtime is acceptable.

## Proposed personal-project release policy

|Change|Routine evidence|Skip or reuse|
|---|---|---|
|Docs, evidence or tests alone|Relevant checks and required protections|No product image or cutover unless the change affects packaged runtime inputs|
|Compatible app or UI|Focused tests, required review, selected SHA, immutable digest, capacity, serving parent, single activation lock, readiness, auth and affected live workflow|Reuse unchanged infrastructure evidence. Combine compatible reviewed slices into one activation.|
|Host, TLS, auth or proxy|Routine checks plus changed boundary and recovery check|Reuse unrelated host evidence only when inputs remain identical|
|Migration, deletion, writer transition or incompatible data|Explicit fence, current backup, restore proof, migration and ownership checks, forward recovery and live data verification|Never combine across a fence or supersede an in-flight operation|

Separate the first-install checklist from the everyday command. The long runbook describes host inventory, restore rehearsal, DNS and TLS. The routine workflow already avoids a full restore rehearsal. Rewriting the checklist saves operator work, not minutes of measured runner time. Generate receipts from existing workflow outputs. Reuse unchanged evidence by host and configuration identity. Expire it on relevant change or failure. Keep explicit release holds, approved serving parents, guest settings and first-release ownership. A successful PR does not automatically authorize every newer commit on main.

## Delivery order and acceptance

1. **Status and transport.** Add endpoint-specific diagnostics and one watcher. Correlate SSH timeouts with host records before changing routing. If runner reachability remains unreliable, compare a restricted outbound host pull with current SSH. Avoid a general-purpose CI runner on production. Target at most one transport retry in the next 50 routine releases and zero duplicate activations.
2. **One routine dispatch.** Pass the verified digest directly from publication to activation, retaining independently retryable deployment by digest. Serialize only host mutation where safe. Recheck expected parent under lock. Supersede only explicitly compatible, unstarted work and record included revisions. During bursts take the newest eligible revision when the current activation finishes. Do not add a fixed delay for a lone change. Test stale parent, concurrent dispatch, failed publication, interrupted receipt and migration exclusion.
3. **Build reuse.** Pilot trusted release-only BuildKit cache for locked dependencies and unchanged UI and worker stages. Keep credentials isolated. Preserve source, guest flags and toolchain as cache inputs. Compare cold and warm frontend-only and backend-only changes including cache transfer. Keep full ancestry validation. Explore blob-filtered history only if checkout still matters. Target warm backend-only publication under 90 seconds median. Reject cache changes if end-to-end time regresses.
4. **PR selection.** Run frontend typecheck and discovery on frontend and shared contract inputs. Keep a stable required result and test the selector against renamed, deleted, mixed and unknown files. Keep broad fallback. Map rules imports and fixtures before narrowing paths. Shadow decisions against earlier relevant PRs, including failures. Compare missed failures and time to last required check. Preserve branch protections and independent review.
5. **Evaluate downtime only after measuring it.** Target routine deploy p90 below 90 seconds, excluding no failed attempts from reporting. Track first-attempt success, p90 among successes, failed runs, actual public 5xx seconds and merge-to-verified latency separately. Compare the next 50 eligible releases by lane. Keep a change only if it improves the intended metric without losing verification.

No workflow, branch protection, production host or release policy was changed by this study.
