# Reusable Buddy App reader-fence releases

Active by operator request. Base is Buddy main after #5233. Deliver the
release contract and its fixed host operator as one PR. Deliver retention as
its serial successor on the same deployment boundary. Only the established
production operator can bootstrap the root-owned release program and helper.

## Reusable release contract

The production GitHub environment continues to hold the reviewed data-only
packet. A v2 packet pins the App source and target revisions and the immutable
backup utility alongside the existing candidate, rollback and recovery pins.
The protected workflow validates the packet fingerprint from main. The host
checks the same packet under the production lock and fetches only approved
image digests from the Buddy package. The backup image must identify the
exact predecessor from which it was built. The fixed host policy owns Docker,
PostgreSQL, backup directories, and recovery behavior. Release data contains
no shell commands, executable files, environment overrides, or host paths.

Use the existing drain, final archive, isolated restore and parity checks.
Refuse migration if the old App head or candidate target differs from the
manifest. Verify the old reader refuses the migrated App and the compatible
reader can reopen history. The fixed forward recovery configuration pauses
new Buddy turns while leaving saved history and citations accessible. This
release contract covers reader fences that preserve existing protected data.
Other migrations use their approved recovery process.

Retain v1 acceptance for previously sealed releases. Qualify two sequential
schema pairs with one installed v2 operator. Test forged policy and image pins,
failed restore, exact image identity, recovery, and locked dispatch. Rehearse
the published pilot before its production activation.

## Release storage retention

Run retention under the same production lock after an exact healthy cutover
and successful readiness/auth checks. Reuse the existing Buddy image inventory
and ownership checks. Protect serving and recovery pins, still-approved
packets, every container-referenced image, and another release's in-flight
resources. Retire only expired, successful Buddy release artifacts with proven
ownership and an eligible terminal journal. Keep verified database backups and
the newest rollback information. Database backups require a separate retention
rule and verified recoverable copies before any deletion. Failed releases and
uncertain ownership need inspection. Report reclaimed storage, preserved pins
and any skipped cleanup. Keep cleanup failure separate from deployment health.

The reusable release contract landed in #5234. The storage slice starts
from that merge and owns the installed App-fence transport, its focused tests,
and the storage instructions. It retires only rebuildable Docker downloads
and exact superseded recovery containers. It keeps App archives until an
approved off-host retention and restore process exists.
