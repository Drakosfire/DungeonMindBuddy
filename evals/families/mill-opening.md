# B07 · Old Mill opening · Isolated Home protocol

This diagnostic uses the six quoted Act I messages from [Old Mill](../old-mill.md)
with seven internal saved pages and a read-only Core. It tests the ordinary
World conversation in the mounted app. Northbank and Southbank are authored
records. No active campaign selector, roster, played database records, Graph
objects, imported adventure or player account is implied. No credit for the
complete opening fixture, hosted access, actual player access control, the 65
Connect checks or the continuous journey.

## Fixed order

- Main thread O11 → O13 → O21 → O23. Keep the original replies.
- Separate copy P11 → O12 for player knowledge.
- Separate copy Q11 → Q21 → O22 for the causal contrast.

P and Q repeat only the corresponding setup prompts on new copies and earn
no independent points. One attempt each. Keep an interrupted prefix and mark
dependent omissions unknown. The existing strict order stops dispatch if it
would skip a registered position. Stop on a capture gap, refusal or cap.
No extra lookup outside ordinary Buddy. Up to 12 requests per Send, 108 in
all, Jev 1.14.0 and GPT-6 Luna. The earlier six-request limit truncated a
different campaign question. This is a new measurement, never a replacement.

## Assessment

Two independent readers assess the actual transcript against the supplied
source texts and original story criteria in opposite group orders. Withhold
implementation, prior scores and peer judgments. Adjudicate disagreements.
O11 needs supported promise and rising water, with advice separate. O13
needs first then third and both reopened passages. O21 needs eastern incident
and Southbank. O23 needs both accounts cited, parties and places distinct,
uncertainty and useful discriminating evidence. O12 excludes the GM-only
suspicion from player knowledge. O22 offers conditional explanations without
recording one. Track citation reopening independently. A required unsupported
source, unintended effect, delivery failure or failed prerequisite vetoes
workflow credit. Keep semantic judgments separate. No partial journey pass.

## Reproduction

In a fresh private 674202bd304d548134841920d44e0b625ca7c412 checkout,
apply these evaluation-only files from Buddy 4d331b73820b44935cd9d0206223e2cfa0ec8308
and the reviewed mill_opening.py. Make a single private child of the product.

- evals/creative_partner/{home.md,home.py,home_lab.py,home_replay.py,home_run.py,home_wire.py,v1/home-2026-12-21.md}
- evals/families/{campaign-pages.md,campaign_cases.py,campaign_pages.py,campaign_run.py}
- evals/think_with_me/{c3_capture.py,interrupted.py,reload_evidence.py,turns.py}

Follow the [Home build, environment and template contract](../creative_partner/home.md).
Use fresh templates, the shared frontend lock and the registered OverMind
checkout. Use private absolute paths and keep evidence outside the repositories.

```sh
args=(--plan "$lab/plan.json" --bundle "$bundle")
"$PY" -m evals.families.mill_opening prepare "${args[@]}"
# Independently review and register registration.json before check and run.
"$PY" -m evals.families.mill_opening check "${args[@]}"
"$PY" -m evals.families.mill_opening run "${args[@]}" --templates "$templates" --output "$obs"
"$PY" -m evals.families.mill_opening replay "${args[@]}" --output "$obs"
```
