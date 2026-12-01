# Prepare Core sources after Play intent

ACTIVE serial successor to #5408 at `9b0a32895efde820782e8425ffd1a53fb044d2f1`
on `main`. Release implementation #5281 is the source of the port. The
isolated branch is `codex/play-deferred-source-producer-main`. Its write set covers Play startup,
the existing Jev driver and receipt producer, the App execution append owner,
the shared offer filter, this handoff, the action catalog, and the existing Play boundary fixtures.

Move eager Core source and Graph preparation out of fresh ordinary Play
startup. The exact Run and World access checks still precede intent. On a
source-needed intent, record preparation start under the live claim, settle
its result through the same preparation owner as Plan and Build, then run
main's existing selected discovery. The ordinary discussion
fixture must demonstrate zero Core preparation, and the exact-passage fixture
must demonstrate preparation after intent, checkpoint persistence and citation
reopening. Existing explicit references and historical receipts retain their
original read path.

Before shipping a producer revision, verify the serving and rollback images
can both read the pending receipt and the started and settled records from
#5408. Preserve the existing deployment and signed-in acceptance gates.
