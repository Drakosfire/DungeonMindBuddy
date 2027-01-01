# Direct creature attacks in standard Combat

The GM chooses a creature from the installed D&D 5e roster. Save its
release and definition together. Starting HP and AC are editable encounter
values. A name, copied notes or a custom statblock cannot confer attacks.
A changed release leaves earlier rows readable and prevents execution
until the source is reconciled.

The cast route returns presentation fields and action keys. The worker
selects the installed program. Each answer binds the current actor,
target, occurrence, saved revision and decision. The host validates the
ordinary action payment against the quote and commits it with the impact
and replay receipt. A prompt alone changes nothing. Use the existing
cast Undo while the receipt is current.

Only ordinary single-component attacks qualify. The GM judges
eligibility, range band, roll circumstances and defenses. Resolve
related effects or conditions at the table. This roster makes no claim
about Multiattack, traits, limited uses or complete monster coverage.

## Reproduction

- Rebuild the reviewed roster from RulesIngestion #574 and compare its
  SHA-256 to the bundle field in strike_roster/summary.json. Follow the
  installed-worker parity procedure from RulesIngestion #575 with
  RulesEngine #153 (cffa430d). The installed release and checksum
  belong to the reviewed image. Never load a client-provided directory.
- Set BUDDY_ATTACK_WORKER to the resulting attacks binary and run
  tests/test_creature_actions.py. Two Skeleton attacks and 167 transfer
  attacks cover all 181 delivery modes across 152 definitions.
- Run the saved roster test in tests/test_live_combat_encounters.py
  through app-db. It uses a worker double to isolate authenticated
  storage, stale submissions, retries, reopen and Undo.

This work includes material from the System Reference Document 5.2.1 (“SRD 5.2.1”) by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed under the Creative Commons Attribution 4.0 International License, available at https://creativecommons.org/licenses/by/4.0/legalcode.
