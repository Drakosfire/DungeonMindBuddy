# Direct creature attacks in standard Combat

The GM chooses a creature from the installed D&D 5e roster. Save its
release and definition together. Starting HP and AC are editable encounter
values. A name, copied notes or a custom statblock cannot confer attacks.
An earlier row keeps only its original actions when the installed data
can reproduce the entire earlier roster by digest. Hold all other old
references. New additions require the current release.

The cast route returns presentation fields and action keys. The worker
selects the installed program. Each answer binds the current actor,
target, occurrence, saved revision and decision. The host validates the
ordinary action payment against the quote and commits it with the impact
and replay receipt. A prompt alone changes nothing. Use the existing
cast Undo while the receipt is current.

An ordinary hit may contribute several typed amounts. Supply one defense
per distinct type. Each rolled component has a bound choice. Fixed parts
do not prompt. Combine matching types before applying defenses, temporary
HP and a single life transition. The GM judges
eligibility, range band, roll circumstances and defenses. Resolve
related effects or conditions at the table. This roster makes no claim
about required mixes, traits, limited uses or complete monster coverage.

A repeated attack references one installed child or a set of eligible
attacks. The roster exposes free combinations as links to their existing
action keys. A combination requires an explicit child on each use and
one defense per distinct damage type across those choices for each target.
Keep the same defenses when revisiting that target. After a complete
strike the GM can choose another target or finish early. Each submission
replays the prior observations and bound answers from the original
revision. No partial writes. Only final settlement spends one action
and stores the ordered impacts together. Defenses for a repeated
target must agree. The existing receipt supports up to seven impacts.
Resolve anything beyond this limit manually.

## Conditional hits

The installed roster includes 18 additional attacks, 283 individual
profiles and 67 combinations in total. A hit on an eligible, nonimmune
target grants Prone independently of damage taken. Bind the source
action to the standard effect on the recipient. The effect changes
later rolls, movement and standing until removed. An attacker does
not suffer the condition it caused. Life transitions own the markers
at zero HP. Creature properties come from 246 verified headers.
Preserve both printed sizes where present. Ask for an unbound
target's size and immunity, and proximity only when it affects a roll.

## Reproduction

- Rebuild the reviewed roster from RulesIngestion #605 and compare its
  SHA-256 to the bundle field in posture_sequence_roster/summary.json. Run
  posture_sequence_roster.study with RulesEngine #159 (c67cc46a).
  It verifies the installed release through the worker and reconstructs
  the prior five releases, including the first with target facts.
  The installed release and checksum belong to the reviewed image.
  Never load a client-provided directory.
- Set BUDDY_ATTACK_WORKER to the resulting attacks binary and run
  tests/test_creature_actions.py and tests/test_creature_posture.py. The 169 original and 96 additional
  attacks cover the earlier 277 delivery modes. Test all 4,428 conditional pairs across 246 definitions. 50 uniform and 17 free combinations share these children.
- Run the saved roster and conditional hit tests in tests/test_live_combat_encounters.py
  through app-db. It uses a worker double for a single
  attack and the installed worker for repeated attacks. Check authenticated
  storage, stale submissions, retries, reopen and Undo.

This work includes material from the System Reference Document 5.2.1 (“SRD 5.2.1”) by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed under the Creative Commons Attribution 4.0 International License, available at https://creativecommons.org/licenses/by/4.0/legalcode.
