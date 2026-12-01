# Read the guarded session startup image once

ACTIVE serial successor to #5295 at `33d4c4a47be2734aa37826d6262753f72683de19`.
The shared retrieval goal authorizes this deletion. Scope is the shared
session constructor, its existing PostgreSQL authorization test, and this
handoff.

Delete the duplicate locked image read in one startup transaction. The
first read locks the root and existing provenance/Rules rows; the complete
turn and post-lock checkpoint suffix are still reconstructed under that
transaction. Startup performs no writes before the duplicate removed here.
The existing revision/attempt/expiry and checkpoint checks still govern
activation. Each later command continues to validate its image and the
checkpoint under a new lock.

Verify one startup image read, stale authorization and storage-corruption
refusal, ordinary pending Build and Stafl recovery. Use a disposable App
clone and keep the paid cohort frozen.
