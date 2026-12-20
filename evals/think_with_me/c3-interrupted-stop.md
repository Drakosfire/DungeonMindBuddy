# Think With Me · Retained delivery comparison

**Decision — hold.** Both worker receipts failed. Ten of 40 scheduled first attempts ran. No retry, pooling, blind pass count, signed-in proof, sealed access or release. Neither arm reached the ten-turn arc. Candidate reached four independent cases, control six. The last control case lacked a completed answer. Preserve the two earlier B01 failures and the #163 stop separately.

Buddy #8144 4a9eb8e15ebb, #8146 ed5423b1dde5 and OverMind #164 6b728238a818 merged in order. Registered family buddy-think-retained-delivery, private attempt-6nq7ew0z. Local operator on fresh disposable clones with Jev 1.14.0 and GPT-6 Luna. Control e617941ee305 (host rollback point) with overlay ed8be39954ca and candidate 4d94003784bb with overlay fa5aa32e0e4d shared evaluator tree 5fe20c84eb534ce9a5a0236894d26aec407e1ad3. Both admission checks and rollback test passed before dispatch.

|Arm|Turn|First prose ms|Visible ms|Calls|Input|Output|Observation|
|---|---|---:|---:|---:|---:|---:|---|
|Control|B01|—|3228|3|6076|457|Unrequested proposal and reload veto|
|Control|B02|—|2401|3|6126|365|Unrequested proposal|
|Control|B03|—|1742|2|1645|207|No lookup|
|Control|B04|—|1811|3|3731|388|Wheel answer|
|Control|B05|—|1924|2|1651|233|Three motives|
|Control|B06|—|—|3|6088|823|SSE terminal 503, interrupted|
|Candidate|B01|1218|2551|2|1779|360|Flee or risk collapse to rescue residents|
|Candidate|B02|1160|1910|2|1812|357|Read-aloud in chat|
|Candidate|B03|2007|2906|2|1765|328|Two inventions without lookup|
|Candidate|B04|1732|2182|4|6343|955|Ledger mechanism and reopened passage verified|

The control observer measured visible completion after transport. B06 usage comes from the original failure events, with one usage row per provider attempt. The control used 16 calls and 27,790 tokens across six sends. The candidate used 10 calls and 13,699 tokens across four. Unequal coverage prevents an aggregate efficiency comparison. B04 candidate used 7,298 versus 4,119 tokens and took 371 ms longer. Six scoped source function entries versus two warrant investigation. They do not establish six independent reads. B03 took 1,164 ms longer without source work. Prices unknown.

The candidate had no observed reload veto, draft exchange, browser action or database writes outside agent tables on these four turns. No creative quality score is assigned. The control B01 veto successfully closed its group. Control B06 asked for a developed motive with a clue and consequences. Both recorded decisions chose write_current_page. The journal recorded one plan action insert and two updates. No browser action or card content change was observed. The HTTP 200 event stream completed with a decoded terminal status of 503. The trace recorded plan_writer_completion_rejected at 5,144 ms followed by plan_jev_delivery_failure at 5,148 ms. The specific reason for rejection is unknown. The sole original row was interrupted, with no predecessor or successor. The completed-attempt check stopped before reload. The peer stopped on the missing acknowledgment.

For offline verification, compare each original request, attempt row, browser display, saved history, provider accounting, DB and browser effects, and group delivery record. For control group 05 use delivery-failure, failure-call-events-0, context-trace and attempt-rows. Leave missing reload evidence absent. No continuation or repeated dispatch is authorized by this record.

## Why the worker stopped

The [documented interruption rule](README.md) at README.md line 79 says to count this failure and continue. **The original control B06 meets that rule.** It failed delivery. That finding does not complete the missing group audit.

Offline replay used the original product overlays above and the unmodified private files. The following checks distinguish the observed stop from downstream constraints found by inspection.

1. Decode the complete wire bytes with [build_browser_terminal](../buddy_benchmark/browser_capture.py#L1476) using the original request ID. The result equals answer-http and has the exact failure code. The browser recorded no visible reply or reply time. Match the request with workflow._request_turns and compare turns.pin on both histories. One interrupted row extends the same conversation with an unchanged prefix and null assistant text. The original and failure attempt rows agree on World, conversation, sequence, client and durable IDs, first attempt and absent links. The effect journal passed verify_effects. The complete interrupted trace matches the saved failure call events. Each ID has authorization, receipt and one usage event. These are diagnostic counts without a successful terminal answer trace.
2. [turns.py](turns.py#L209) recognized the interruption and saved delivery-failure and browser effects. It then called [observe](c3_capture.py#L280), which saved the attempt and rejected its interrupted status at line 302. This is the first actual stop. [paired.py](paired.py#L48) requires group completion before peer acknowledgment. The candidate had no independent error on B06 and never received it.
3. Removing that one assertion would still leave [accounting and calls](c3_capture.py#L172) expecting a successful answer trace and completed attempt, and observe expecting visible timing. For World delivery, [bind_browser](c3_capture.py#L431) requires completed rows, including earlier turns. [page.cjs](page.cjs#L221) invokes shared finish, which uses a completed prose snapshot. A browser command failure can therefore stop before interruption classification. This candidate path was not exercised by B06.
4. The [reload verifier](reload_evidence.py) requires nonempty saved control prose, a successful terminal response and completed SQL row in check_binding, and completed saved text in finish_group. [World verification](world.cjs#L347) also binds a successful terminal and completed displays. The original interrupted row cannot supply these. No final reload, history, drain or delivery record exists for this group. Never synthesize them for credit.
5. [score.py](score.py#L38) returned a delivery failure for a minimal offline observation carrying delivered=false and the null answer. That check supplies no quality verdict. [audit_browser](scorecard.py#L364) counts null latency as missing visible delivery and withholds unassisted credit. [Blind pairs](blind.py#L41) require two delivered replies. [delivery_report](reload_evidence.py#L212) requires the full group records. Neither an invented reply nor a blind preference is appropriate.

The unresolved gate is how to bind a recognized failed attempt through accounting, interrupted transcript reload and final effect closure without granting success or accepting missing evidence. The previous [B06 stop](c3-retained-stop.md) involved two displays of a completed reply. This run had no reply. Preserve both failures independently.
