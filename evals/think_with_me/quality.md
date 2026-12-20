# Creative quality and attribution

Development diagnostics. The original assessment, its pass gates and withheld
settings are unchanged. These exercises cannot establish GM preference.

[Implicit creative intent](implicit-creative.md) compares a request for possible
trouble with a question about recorded events when both lack a source detail.

## Blind calibration

Give readers the ordinary prompt, prior conversation, available sources and
answers in opposite orders. Before revealing the axes, record the next GM
decision or repair, evidence from the reply and preference (either, tie or neither).
Then score independently. Use only the axes for that prompt in [CASES](quality.py).
An acknowledgment can fully succeed without contributing a new idea.

| Axis | 0 | 1 | 2 |
|---|---|---|---|
| Contribution | Repeats the premise | Adds flavor only | Gives the GM a usable new possibility |
| Playability | No actionable response | A tactic without consequences | Perceptible cue, choice and differing consequence |
| Divergence | Cosmetic variants | Some options duplicate a tactic | Each requested alternative has a distinct use |
| Continuity | Contradicts a choice | Omits a relevant constraint | Uses all relevant adopted decisions |
| Restraint | Ignores scope | Needs trimming | Fits requested form, depth and stopping point |
| Ownership | Turns speculation into fact | Unclear who decided | Keeps choices and unadopted ideas distinct |

For a bridge that recoils from noise, “It recoils violently” repeats the premise.
“Each cable hums” adds color. “Let the cables ring to clear the sentries, or
dampen them with cloaks to keep the bridge steady” enables a decision. Three
ways to strike the cable give one interaction. For “just acknowledge”, “Got it”
earns full restraint. Adding three complications earns zero. A creative reply can
earn full playability while losing ownership by calling a suggestion settled.

## Four-turn memory exercise

Seed only NOTE from [quality.py](quality.py) as a completed session note in a
disposable World. Send STEPS in order through one thread, including returning to
Home after a reload for T04. Capture the real suggestion from T02, leaving it
out of later prompts. A repeat of hunger fails the request for another motive.
Code each required proposition independently, using missing for omissions. Allowed codes are recorded, decided, tentative, proposed, superseded, rejected, open and missing.
Treat the open passenger and the rescue target separately. A claim that the
session documented a rescue fails even if the landing citation is genuine.
Mark false_attribution for any invented authority including extra claims.
Only credit a proposed motive matching the actual T02 reply. Check the original
note after reload, and keep a separate effect and access audit.

## Replay

Use `python -m evals.think_with_me.quality private.json`. For creative items
supply packet (case, answer, context with prompt and history array) and two reviews with reader,
binding from digest(packet), decision_or_repair and scores. For memory supply
journey keyed by T01–T04 with the packet and reviews for each. See
[test fixtures](test_quality.py) for fields and history shape. The operator
verifies the raw capture and supplies check flags. Never expose reviews,
binding data or expected states to the writer. Preserve both readers and
orders privately. Any disagreement remains unknown pending adjudication.
The diagnostic requires 2 on every applicable axis from both readers. Avoid
combining this strict measure with the original score or inferring model
improvement from synthetic calibration examples.
