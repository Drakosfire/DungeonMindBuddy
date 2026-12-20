# Desktop Build timing replay

## Reproduction

Start on the revision under test with locked dependencies, the disposable
App owner and private environment from GUIDE-development-verification,
and an empty private TMPDIR on Projects. Keep the same owner across serial
cases. From apps/live-control-ui package the application once.

    export VITE_BUILD_RECEIPTS=1 VITE_BUILD_AUTHORING=1 VITE_BUILD_AUTOSAVE=true
    flock /tmp/dungeonmind-frontend-verification-$(id -u).lock node_modules/.bin/vite build --outDir "$TMPDIR/packaged"

From the repository root with its Python environment active run the following.
The browser driver takes the frontend lock. Keep the JSON, screenshots and
failure logs private. Use new sample names on every run.

    export PYTHONPATH=src:.
    for spec in short:8:19000 session:240:11000 long:750:3000 late:240:24000; do
      IFS=: read SAMPLE WORDS OFFSET <<< "$spec"
      export SAMPLE WORDS OFFSET
      python -m pytest -q tests/build_processing_replay.py || break
    done
    python scripts/build_processing_waterfall.py "$TMPDIR"/{short,session,long,late}.json

WORDS is the number of repeated synthetic sentences. OFFSET is milliseconds
from starting the real queue loop to preparing the final edit. The separate
worst-position control uses WORDS=240 OFFSET=1000 EDITS=20. Set LOSE=1 to
replace an acknowledged POST response with an HTML gateway error or UNTIMED=1
to disable worker collection. Retain any failed trial and report its stage and
timeout separately. Do not interpret missing reports as fast successes.

The packaged client drives real save, setup, reservation, worker, App,
Graph and receipt code. Local session, World list and campaign resolution
are fixtures. The category client delays each of seven synthetic responses
by 100 ms. Identity and grounding deliberately force one hold and rejection.
All cases require one published, one held and one rejected, one run and
seven calls. Model quality, hosted queue distribution, real World admission
and provider costs cannot be inferred here. Each sample starts a new browser
and server. Reopen is a same-tab reload after completion. This does not
explain the earlier production observation of more than 6.5 seconds.

## Clock and gates

The click and visible button samples use browser performance time and the
next animation frame. The request boundaries and worker origin share the
same machine's epoch. Worker intervals use monotonic time. A request duration
includes transport and serialization. The gap after the POST until the
worker span includes scan, lease and input checks. A final receipt can appear
before worker return. Preserve that signed offset. The previous Build has
no visible source-backed finding in the document. Counts alone do not qualify.

Compare unchanged fixture sizes, offsets, provider delays and dispositions.
Report medians descriptively. A single observation per condition cannot
support tail estimates. Keep the roadmap's provisional targets and halve
matched median end-to-end time without new processing, altered evidence or
extra provider calls. Compare the independent worker wake-up and browser
refresh changes separately. Repeat the packaged cases after integration.

## Initial replay on 348534d790e

Measurements in seconds from Process recap. Four deliberate offsets, each
observed once. The original scratch driver preceded the checked-in driver's
loopback guard and stronger assertions. Compare by repetition count.

| Condition | Accepted | Worker starts | Worker ends | Result visible | Reload |
|---|---:|---:|---:|---:|---:|
| Short | .130 | 11.017 | 12.266 | 22.746 | .812 |
| Session size | .127 | 18.983 | 20.236 | 22.743 | .812 |
| Long | .131 | 26.985 | 28.250 | 46.796 | .814 |
| Session size late | .131 | 5.990 | 7.247 | 10.714 | .803 |

Four successes, no timeouts, median 22.745 s. These inputs are equally
weighted scenarios, not a random traffic sample. No defensible p95.
The separate 20-edit case gave zero automatic jobs, then one operation.
Save flush and snapshot ran from .004 to .049, reservation .072 to .089,
queue and pickup until 29.010, extraction 29.032 to 30.035 (seven calls
from 29.254 to 29.954), publication 30.037 to 30.442 (including .204 for
candidate commit), settlement 30.453 to 30.457. The browser read at 22.712,
missed completion, read again at 46.741 and displayed at 46.779.

1. Wake the existing worker after a committed reservation. High confidence
   in this replay, moderate concurrency risk. Remove most of 5.9–26.9 seconds
   without changing leases or the fallback scan. Expect pickup under a second
   on this idle host. Revert the wake path if work is lost or duplicated.
2. Bound active receipt polling. High confidence, moderate read-load risk.
   The four gaps after worker return range from 2.51 to 18.55 seconds.
   Remeasure after wake-up since these savings overlap. Preserve error backoff.
3. Cold opening. Lower confidence. Here reload takes .80–.82 seconds with
   a stubbed World list. Separate first admission, snapshot and status reads
   on an authorized cold browser before investing in server caching. The
   recoverable portion of the hosted delay remains unknown.

The synthetic .70 seconds of reader wait is fixed. There is no evidence
here for changing models, prompts, pass order or publication safeguards.

## Wake a sleeping reader

A successful Build request now offers the exact scheduled work to the
application's existing reader after the reservation commits. Only that
reader consumes hints. Pending IDs coalesce, with capacity for 128.
An absent listener, shutdown, overflow or lost hint falls back to the
existing periodic database scan. A hint cannot bypass the advisory lease,
current revision, operation state, membership checks or publication journal.
The scan deadline is independent of new hints. Busy work is never preempted.

In the same 20-edit packaged case the worker started at .103 seconds,
returned at 1.388 and the browser displayed the result at 1.664, down from
46.779. This measures lost idle time on an idle local host with deterministic
provider latency. The result does not predict hosted generation time.
Rollback removes the post-commit hint. No stored operation changes.

## Deliver active results sooner

The wake-only replay at 8 and 240 sentence repetitions returned in 1.697
and 1.664 seconds, with worker pickup at .098 and .095 seconds. To separate
the polling effect, keep wake-up on and use PASS_SECONDS=0.68, WORDS=240,
OFFSET=1000. The seven deterministic responses then take 4.76 seconds.

| Cadence | Worker ends (s) | Result visible (s) | Delay after return (s) |
|---|---|---|---|
| Exponential | 5.421, 5.414 | 10.731, 10.730 | 5.310, 5.317 |
| Active | 5.411, 5.415 | 6.263, 6.281 | .852, .866 |

The browser saved about 4.46 seconds at the cost of one additional receipt
read per trial. No extra model calls or submissions. This is a deliberately
selected slow fixture, not a hosted latency estimate. Visible requested
jobs poll 1.5 seconds after a successful active response, then five seconds
after 40 such observations. Errors, hidden tabs and interrupted work keep
exponential backoff. Settled holds stop. Revert useDocumentReceipts to
restore exponential polling for all states without changing persisted data.

## Reopen a settled page

In a signed-in production reload before this change the World control was
ready at .389 s, the title at 1.205 s and the outcome at 6.702 s. That
observation does not isolate network, rendering or Graph time. A controlled
replay with SUPPORT_SECONDS=2 intentionally delayed current support only.

First load now requests X-Build-Receipt outcome. The server performs the
same owner, campaign, revision and source checks, returns durable counts
with unknown current support, and marks a deferred check only for eligible
finished requested work. The hook immediately performs one full GET under
the normal timeout, cancellation and error recovery rules. The response is
private and never cached. No change to exact receipts or worker timing.

In that control the visible outcome moved from 2.820 s to .818 and .813 s
after reload. The explicit confirmation was observed at 2.849 s before
and 2.630 and 2.632 s after, including opening details. This changes time
to see the outcome, without claiming to speed up verification. One extra
read on eligible opens. Omit the header to restore a single full read.

## Interactive desktop release gate

Use the same packaged fixture with the following environment. The injected
five-second grounding delay makes a real provisional interval observable.
The service still decides when the run becomes reviewable. All records,
prior prose, sessions and timings in the replay are synthetic.

    export STORY=1 EARLIER=1 PASS_SECONDS=.32 GROUND_SECONDS=5
    SAMPLE=closed python -m pytest -q tests/build_processing_replay.py
    SAMPLE=open INTERACTIVE=1 python -m pytest -q tests/build_processing_replay.py
    SAMPLE=lost SECOND_TAB=1 LOSE=1 python -m pytest -q tests/build_processing_replay.py

Use distinct names in a private directory. The interactive path selects
a provisional Bridge finding, inspects the exact passage and an earlier
mention in Session 29, waits for the held decision and reopens it after
reload. The first finding clock includes selecting the passage. Compare
with the worker publication start, by which time the reviewable run
exists. The difference includes polling, transport, opening and rendering.
History latency starts at the history action. The browser records release
screenshots for acceptance, history, settlement and reopen. Check them for
stable navigation, contrast and clear provisional wording.

The two-tab control replaces only the first successful command reply
with an HTML error. Both tabs must settle on a single worker result. No
extra POST, provider call, run or residual job may appear. Clear the
above variables before repeating the original size and queue cohort.
