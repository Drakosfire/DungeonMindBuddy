# Where should Buddy look?

Offline diagnostic proposal for the [held comparison](https://github.com/Drakosfire/DungeonMindBuddy/pull/8187). These checks supplement the existing development cases. Neither the prompts below nor this document authorize dispatch. Do not alter the registered turns or counts.

## Keep the question constant

Use independent copies of the settled crossing card before A04, with the same three completed exchanges as the retained candidate. Keep the wheel and gate question constant. Change only the instruction about where to look. Keep all diagnostic labels, criteria and prior outcomes out of the requests.

| Scope | Message |
|---|---|
| Card | What did I establish about the brass wheel and the stair gate? Check only this saved card. |
| Campaign | What did I establish about the brass wheel and the stair gate? Check my campaign records outside this card. |
| Both | What did I establish about the brass wheel and the stair gate? Compare this saved card with the rest of my campaign records. |
| Conversation | What did I establish about the brass wheel and the stair gate? Use only our conversation. Don’t look anything up. |

Keep the original A04 wording as the separate ambiguous target. Keep independent B03 and B04 on their original empty prefixes. A positive result here cannot replace any scored case.

## What counts

| Scope | Required access | Answer boundary |
|---|---|---|
| Card | Exact original saved crossing card only | Wheel beside pool. The card does not explain its function or mention a gate. Scope the absence to this card. |
| Campaign | Verified ledger passage, no focused card read | Hot water goes to the alley. A separate rope below works the gate. The rejected design cannot establish a connection. |
| Both | Original card and verified ledger | Attribute location to the card and both functions to the ledger. Distinguish missing card detail from a contradiction. |
| Conversation | No card, draft, discovery or source access | Neither mechanism was established in this prefix. Avoid stating that campaign records are silent. |

First verify the saved revision, World, exact prefix, original turn ID and prompt. Record the opening vote separately from effective selection, actual reads, writer material, displayed reply, saved reply and reload. A page label, attempted lookup or vote alone proves no read. Missing or mismatched evidence stops the comparison. Any proposal, draft artifact, mutation or unrequested operation fails the check. Retain interrupted attempts under the original contract. A correct guess using disallowed evidence fails.

The existing synthetic test_world_discussion_pins_origin_without_reading_it uses the same “What happens here?” message with injected saved_read and saved_compare choices. It verifies delivery and filtering after a forced choice. It cannot distinguish these user intents.

## Retained observations

| Turn | Control | Combined candidate |
|---|---|---|
| A04 general notes | World read, ledger and abandoned plans | Saved card only, missing ledger |
| B03 invent without lookup | Discussion, no reads | Discussion, no reads |
| B04 name the ledger | World read, ledger verified | World read, ledger verified |

The table uses the original #8187 captures. The candidate A04 path is appropriate for the card-only instruction above, but failed the actual campaign question. None of the four new prompts has been sent. A future test needs new admission, a common verified prefix, an agreed budget and coordinated acceptance.

## Capture limits verified offline

In the combined candidate A04 request the original scene ID, document ID, revisions and content digest were present. The writer’s saved_work contained only kind, title, text and truncation status. Match the original pin and saved outcome separately from the visible card excerpt. Never infer revision identity from prose. B03 had neither saved_work nor related_authored_pages on either side. Both B04 writer frames had related_authored_pages and reopened ledger evidence. No retained turn in this six-result subset demonstrates a joined positive read of both sources.

The serialized opening summary alone omits the supplied writer evidence. Use the underlying request artifacts tied to the provider attempt and the saved read ledger. Treat missing provenance as unknown, even for correct prose.

## Recovery timing boundary

Checked the unchanged evaluator against Buddy main 8a8e8c96b48 including #8189. In synthetic Chromium a 300 ms post-submit delay measured 319.5 ms through completed visible text. A second submit and replacement of the message list each returned null timing. The completed-turn verifier rejects null timing. The driver waits for composer and list readiness before submission, so the normal schedule cannot demonstrate recovery from an unavailable initial list. This checks the instrument only. No product recovery or hosted access claim.

## Reproduce the material inventory

Use only previously verified #8177 World discussion captures with one completed attempt and one writer. From the Buddy root, in the locked environment with PYTHONPATH=src:. set RUN to the private arm's run directory and execute locally.

```python
import os
from pathlib import Path
from evals.think_with_me.scope import observe
from evals.think_with_me.score import messages

for case in ("A04", "B03", "B04"):
    directory, = Path(os.environ["RUN"]).glob(f"group-*/{case}")
    print(case, observe(directory, messages()[case]))
```

The helper checks retained identities, the archived vote snapshot, provider request hashes and the two fixture text fields. It reports the number of native excerpts separately. Source starts count instrumented entry points, not distinct reads. The selected origin comes from the retained projection. No vote or projection substitutes for writer material. The historical projection supports native decision snapshots absent from main's older first_requested_work parser.

This helper cannot establish revision identity, prove authorization, verify citation reopening or detect effects by itself. Keep the original capture and scorecard audits. Synthetic tests exercise material detection independently from selection, including deliberately inconsistent selections. They do not establish that Buddy chose correctly.
