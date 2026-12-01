# Inline crawler serving overlay

The rollout is serial. The reader-only #5433 is the first image and the
rollback floor. Once it is live, #5442 carries the Play producer from
#5432 and the crawler together on the exact reader base
`282ac19cbbe2e5f33d6abe7dda47bab25613f496`. The runtime and test tree matches
verified overlay `9cc2e69e4be585010fcc698a8d6c7b01b05be7cb`.

Carry the seven reviewed main crawler changes and their presentation tests.
Preserve serving's current source preparation, Plan resolver guard and
conversation recovery fixes. Reopen settled Play discovery through the
existing bound reader and derive saved Plan and Play intent from their
attempt-local settlement chains. The image and request contracts must pass
cumulative verification before release review and publication.

Focused evidence on the cumulative source: 63 Python cases for wire, native
dispatch and attempt projections, 271 UI checks, five mounted send cases,
and application TypeScript. The first focused run found old replay
expectations and a serving-only mandatory Plan resolver flag in its fixture.
The cumulative check now exercises the shared renderer contract and that
flag. Signed-in hosted browser proof and underpowered-server measurements
remain part of delivery.
