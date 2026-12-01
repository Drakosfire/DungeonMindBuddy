# Prepare Core sources after Play intent

ACTIVE, serial successor to #5280 at serving-source `ce1c60174c6c04d53731201e046e70cb3a209cb8`.
The shared retrieval goal authorizes this slice. Its write set covers Play startup,
the existing Jev driver and receipt producer, the App execution append owner,
the shared offer filter, this handoff, and the existing Play boundary fixtures.

Move eager Core source and Graph preparation out of fresh ordinary Play
startup. The exact Run and World access checks still precede intent. On a
source-needed intent, record preparation start under the live claim, settle
its result, then run the existing shared discovery. The ordinary discussion
fixture must demonstrate zero Core preparation, and the exact-passage fixture
must demonstrate preparation after intent, checkpoint persistence and citation
reopening. Existing explicit references and historical receipts retain their
original read path.
