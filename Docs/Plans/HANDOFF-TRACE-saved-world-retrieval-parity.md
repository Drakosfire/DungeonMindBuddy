# Saved Plan and Play retrieval parity

ACTIVE on main base `5aa75838ef0653d2c0dc68f3a1aa17fe58029f05` in the
graph-timeline-layouts checkout. The production overlay preparation supplied
the attempt-bound parity fix. The change here owns only the saved trace
projection and its focused tests. No overlap with production writer lanes.

Reopen the existing bound Plan and Play settlement reader, and join saved
intent to the exact settlement inside the same attempt. Cover the settled
and truncated execution prefixes and preserve existing Build replay.
