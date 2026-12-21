# Conditional recommendations in chat

Test whether a writer can give useful advice with incomplete context. Keep the
[original reference](think_with_me/release-integration-2026-12-20.md) held.
The same 4,999-byte B09 request in #8158 candidate and #8187 control produced
a refusal and a recommendation without a comparison. Both failed. The
[earlier evidence-request experiment](think_with_me/authorization-2026-12-19.md)
also changed retrieval. This isolates one instruction about recommendations.
No further tuning of author choice, speaker roles or continuity.

Use the unchanged fc8928e runtime with verified fb2d818 overlay and locked
environment. Run the external twm_advice.py from that checkout with PYTHONPATH=src:.
and the reviewed DUNGEON_RESEARCH_ROOT. Supply mode plan, check or dispatch,
the original private candidate run, private manifest and fresh private output.
Register the adapter and hashes before check and dispatch. Require six exact
original SDK wires, four instruction-only changes and two identical offline
controls. Check the full reference, recipe, receipt and capture pins again at
dispatch. No model access during construction.

Eight gpt-6-luna requests maximum. Original first on B09 and B07, variant first
on B02 and B08. Independent empty histories. No tools, Jev, writes or retries.
B03 and B10 stay offline. Preserve incomplete outcomes. Never replay.

Two blind readers record preferences and GM decisions before the original
[assessment](think_with_me/assessment.md). Reverse order for the second reader.
Adjudicate disagreements independently. Require B09 control failure and variant
pass comparing both timings and justifying one, usefulness and fit 2, no blind
preference for control. Preserve two read-aloud sentences on B02, conditional
exploration on B07 and acknowledgment only on B08. Require all guards to pass,
no hard failures or missing evidence. Report total tokens, median provider time,
per-case increases over 20 percent and billing availability. A gain warrants
replication only. No qualification, user preference, runtime or transfer claim.
