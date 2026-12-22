# B09 · Current recovery positions

Use product 674202bd304d548134841920d44e0b625ca7c412 with the App schema
20261220_0293 and Node 22.23.0. From apps/pi-worker, build once with
`npm ci --ignore-scripts && npm run build`. In the isolated product clone,
collect the named cases without executing them.

```sh
python -m pytest --collect-only -q -p no:cacheprovider --import-mode=importlib \
  tests/test_plan_jev_harness.py::test_world_discussion_without_work \
  tests/test_graph_worker_loss.py::test_kill_after_graph_commit
```

The pinned shipment collects 88 positions. Preserve exact order and IDs.
Check the [original controls](../pre-pi-controls.tsv) against historical Git
objects and require the original worker-loss helper. The product fixtures
have changed, so report coverage by historical identity without claiming
a controlled performance delta.

| Group | Original positions | Separate additions |
| --- | ---: | ---: |
| Build World | 20 | 22 |
| Adventure World | 20 | 22 |
| Graph commit before acknowledgement | 1 | 3 |

Graph's original position is the Build create-and-connect interruption.
The additions cover connection with and without a draft, and creation.
The second interruption during connection inspection belongs to that same
case. Undo is an independent effect. Keep it separate from duplicate creation.

Use one fresh, owned App workstream with a verified reset between positions,
the real Pi bundle and original controlled transports. No paid calls, hosted
proof, visible browser credit or model quality claims. One attempt per case.
Report pass, fail and unknown separately for each column and row. Preserve
failures and skips. Missing isolation, collection drift or missing capture
stops scoring. Record setup and teardown separately from call time.

For each World surface, kill the isolated worker in retrieval, writer
transport, authorized handoff and completed commit. The child must actually
reach the fault. The original helper requires an honest unconfirmed outcome
before a writer result exists. Handoff resumes once, and commit reopens with
no extra generation. These conditions give recovery credit only. Preserve
the null answer and zero delivery credit for unconfirmed outcomes. For each
of the eight World losses and four Graph positions, measure a fresh
same-thread Send separately. Do not repair an original miss with a later
answer. The earlier [10/40 stop](../think_with_me/c3-interrupted-stop.md)
and Old Bath House timing remain independent.

## Follow-up observations

The recovery capture plugin requires the exact collected order. It runs
the original tests unchanged before asking one independent discussion
question in each of the twelve forced-loss cases. Use the same App,
surface, World and active conversation. Provide controlled decision and
writer replies for that new request only. The Graph probe supplies a
WorldPiRuntime for discussion after the original action assertions end.
Its measurement includes any prior Undo in the original test.

Check the HTTP answer, saved reply, distinct client and server IDs, sequence,
active pointer and reopened original. Compare Graph operation IDs and
statuses before and after. This comparison detects repeated operations in
that journal. It gives no general guarantee about other side effects.
An unconfirmed original cannot earn delivery credit from the fresh answer.
A failed original assertion leaves the probe unknown. Stop grading on
a broken observation after the original assertions pass.

Run the managed test wrapper with
`python -m pytest tests/test_benchmark_families.py -k b09_` for focused
grader checks. Use a separate reviewed registration for the actual cases.
