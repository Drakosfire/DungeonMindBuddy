# ONBOARD: Offer the Apprentice Plan when a guest opens Play

Status: Active on the desktop onboarding goal. Branch
`codex/onboard-guest-prepared-play` from main `67a238e954a`. Source seed
#5754 and its serving deployment precede this slice. No open PR owns this
guest Play chooser.

A guest with no saved sessions opens the normal Play route and sees
Sizzek’s Apprentice ready to start when its saved Plan is present. The
explicit Start session action uses the ordinary Play preparation and
creation flow. A saved session, an explicit Plan selection, or the usual
empty chooser remains available in its applicable context.

Write scope: Play chooser, mounted guest Play entry checks, this handoff,
and the action catalog. Verify the prepared example and no Plan fallback
through the mounted entry point. The live desktop check must prove that
the new guest can start and reopen The contract without switching to
Plan or entering a document ID.
