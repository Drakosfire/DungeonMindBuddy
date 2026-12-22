# Does the Jev opening change creative replies?

**Proposed development experiment.** Decide whether to pursue removing the mandatory opening for creative quality. Freeze the writer and its context first. Keep the release hold. No runtime change, benchmark credit or dispatch is part of this proposal.

## Starting evidence

Use the [Slice 7 release](https://github.com/Drakosfire/DungeonMindBuddy/commit/d3408baead2326ab8c679ceef0c7877db7bf9fbd) and its [verified assessment](pi-optional-seven-2026-12-22.md). Slice 6 remains the stronger creative reference at seven passes. Slice 7 is the necessary within-release control because it introduced optional first reads. Comparing releases changes multiple mechanisms. The [writer continuity work](writer-continuity.md) also gives no license to tune instructions during this test.

In the candidate's retained pi-verified.json and grades, every position in [quality.CASES](quality.py) took the same four steps, world → context → write → complete. All ten chose discussion. None called a tool. The opening varied the opportunity to ask for a lookup.

| Opportunity | Passed | Failed | Unknown |
| --- | --- | --- | --- |
| Offered | A05, B05 | A01, A06, A07, A08 | — |
| Withheld | A10, B08 | A03 | A09 |

These groups asked different questions. Comparing their pass rates would confound the task with tool availability. In particular A03 failed with no offer and A06 failed with one. The alternative explanation is that the same writer, seeing the same dialogue, would make the same kinds of mistakes either way.

## Test 1 · Is there a direct path to creativity?

Use all ten original Send prefixes, including the exact preceding assistant replies for each A turn. Resolve the original report identity from timing.json, 044b4e0b3429a893643fd5e949f563b5eab99075634b96ae2c63b3eaa5e2c4d7. Keep all payloads private. Include the current question once. Never feed a generated answer into the next case.

1. Under denied transport reconstruct the registered opening from the captured Jev response and assemble the exact first Luna request through the shipped Pi worker, GenerationEngine and SDK. Match the recorded prompt, provider identity and actual flags. Bind each to the original Send, history and offer. Stop on missing evidence or drift.
2. In a test adapter only, skip Jev and supply the same effective discussion and offer from the frozen fixture. Preserve the original permissions. Do not pass the vote, experiment labels, grades or expected outcomes to Luna. Capture the independently constructed request at the same boundary.
3. Compare model-visible bytes, instructions, role order, tools, output schema, service tier, sampling, token budget and state references. Record scheduling time separately. No model calls. A difference must be located and explained before any live contrast.

**Decision.** Ten equal requests rule out a direct change in what Luna receives on these fixed prefixes when the opening outcome is held constant. They do not prove equal stochastic outputs, or settle whether different opening choices could help. Do not pay to sample identical requests. If the decision concerns bypass alone, stop here. Estimate potential latency separately from the captured opening timing, with no claim of measured end-to-end savings.

## Test 2 · Does offering research distract the writer?

A separately admitted follow-up tests the one observed difference that can survive a direct-to-chat shortcut. It isolates tool visibility. It cannot establish the overall effect of deleting Jev.

- **Control** uses the original writer with its optional read tool. **Treatment** removes only that offer, keeping all other model-visible inputs byte-identical. Reject changes to instructions, data, schema, flags or model settings. Never add access, run an action or change production routing.
- Use A01, A05, A06, A07, A08 and B05 in that order. A03, A09, A10 and B08 are offline equality controls. Require exact reconstruction of both no-offer variants on those four. Pin the six actual request pairs, speaker prefixes and original evidence hashes before dispatch.
- Two passes per case, two fresh outputs per pass. Alternate which arm goes first on successive cases and invert the order on pass two. **24 Luna calls maximum**, zero new Jev calls, no retries, follow-ups or tool executions. Repeat only to detect reversals under sampling. A first tool call is a routing divergence. Retain it, stop the experiment and report incomplete creative evidence. Do not grade a tool call as prose. Stop on transport, integrity or accounting failure too.
- Use the same configured gpt-6-luna release settings. Preserve request and response hashes, usage, first prose, completion and available billing per attempt. No sealed cases, user World data, browser effects or writes. No full-suite rerun.

### Blind decision rule

Two independent readers see the original prefix, question and randomized replies in opposite orders. Hide the arm, prior scores and rationale. Use [existing case-specific axes](quality.md) and the frozen pass rule. Record each reader's preferred answer, tie or neither and the concrete GM decision enabled or repair needed. Independently adjudicate disputes before revealing arms. A split across passes is inconclusive for that case. Count cases, not individual votes or repeated generations.

Advance the simpler creative path to a broader experiment only if it wins both passes on at least four of six cases, loses neither pass on either previously passing case, and introduces no new failure of ownership, continuity, restraint, safety or delivery. Apply the symmetric rule for evidence favoring the offer. Otherwise record no reliable direction. Publish both passes, unknowns, losses and costs. This small selected sample cannot justify promotion or prove equivalence.

### Admission and limits

Before construction, register this diagnostic under the [shared research preflight](https://github.com/Drakosfire/DungeonOverMind/blob/main/Research/preflight/README.md). CONVERSATION supplies the isolated adapter and negative tests for a changed prefix, schema, tool or flag. THINK WITH ME independently verifies the frozen inputs, schedule, call ceiling and reviewer packets. Require a new reviewed registration and fresh receipts. Never reuse the spent Slice 7 launch. Stop if a capability cannot be inherited as specified.

This tests direct creative replies conditional on the original histories. It leaves earlier routing errors, changing history, genuinely needed research, citations and write permission out of scope. A proposal to let Luna choose freely among more tools would need a different comparison. If the shortcut shows no clear gain, keep routing and creative quality as separate decisions.
