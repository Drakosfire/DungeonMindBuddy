# Inline crawler serving overlay

Prepared for the December 1 inline crawler goal. The deployment sequence is
serial. Merge and activate the approved reader-only #5433 revision first.
Then requalify the Play producer from draft #5432 against that live reader.
The crawler overlay currently uses the exact draft producer
`2ff1bcb0ea6bbba382ea36517b29f93e0214aced` for cumulative verification.
Retarget the overlay after the compatible producer is approved.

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
