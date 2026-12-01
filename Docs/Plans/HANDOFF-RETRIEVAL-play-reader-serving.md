# Play source settlement rollback reader

ACTIVE on the observed serving base
`849bac84263c1d45f1e1f2c389477359919c171d`. Own only the retained Play
receipt and settlement codec, its existing read and citation projections,
and focused tests. The isolated reader is the first release in a serial
rollout. It adds compatibility without creating the new records.

Validate existing Build selected-source and exact Play scope and settlement
readers before review. Deploy and verify the reader before enabling the
producer in #5432. Retarget and requalify that draft on the merged and serving
reader. The inline crawler overlay follows the producer and must preserve the
live conversation recovery fixes. Each production deployment requires the
existing image publication and rollback-pin checks.
