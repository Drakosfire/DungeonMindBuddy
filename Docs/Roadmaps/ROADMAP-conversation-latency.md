# Conversation latency

Active · 2026-12-18 · Adventure first, then shared Build paths

Measure from desktop Send to the later of actual context readiness and the
end of the visible preparation state. Halve the matched median, target under
four seconds and pursue two where practical. Improve p95 and time to usable
and saved replies. Keep answer quality, scene and revision accuracy, owner
checks, recovery and editing capabilities intact.

## Baseline in milliseconds

| Production sample | Send to dispatch | Dispatch to context | Context from Send | Terminal from Send | First usable and saved DOM |
| --- | ---: | ---: | ---: | ---: | ---: |
| Reported Adventure turn, n=1 | 543 | 7969 | 8512 | 11484 | 11743 |
| Disposable saved scene, n=1 | 397 | 3131 | 3528 | 8241 | 10084 |

These are different requests. Neither is a distribution or evidence of an
improvement. DOM marks precede paint. In the disposable run the status was
still visible at 6.87 s and absent by 9.16 s. Its fallback depends on busy
state and the availability of a durable activity turn. The context event
only marks transport timing. The Plan read took 390 ms versus 528 reported.
A 1835 ms active-message read followed the terminal event versus 248 reported.
The earlier refresh overlaps generation. Do not add overlapping intervals.

## Delivery order

1. Keep timings accessible if the deferred viewer fails. The reported message
   identifies the viewer boundary after a successful read. Import failure and
   render failure are both possible. Verify saved inspection after reload.
   Two older fixtures returned empty captures. Investigate retention separately.
2. Align visible status, stream events and server spans. The disposable trace
   records controller authorization at 0.3 s, response at 0.8 s, writer
   authorization at 2.3 s and validated reply at 4.5 s relative to capture.
   Correlate admission, persistence, retrieval, model calls and delivery before
   attributing the original gap. Check buffering and work outside capture.
3. Remove measured blocking work. Check committed revision reuse against
   changed and unsaved scenes. Check whether a terminal reply can render
   before the transcript refresh while retaining exact receipt verification.
4. Repeat matched signed-in desktop sends on fresh and warm conversations.
   Record sample counts, median, p95, visible transitions, answer checks,
   failures and release revisions. Verify shared changes in Build. Continue
   until remaining costs have measured explanations.

## Terminal reply delivery

The Plan writer emits context readiness immediately before generation.
That signal cannot establish when the busy indicator disappeared. In the
disposable run, a usable answer waited behind the 1835 ms transcript read.
For fresh, validated Plan replies without streamed prose, use the existing
preview while waiting for history. Require the original active conversation,
scope and presentation fence. Replays and mismatches stay on the saved path.
Only the correlated history row supplies citations and the saved-render mark.
This changes delivery after preparation. Measure it separately from readiness.
