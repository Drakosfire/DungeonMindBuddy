# Rules Lawyer local acceptance · December 19, 2026

**Keep production on hold.** Buddy c63f64cf1b4 ran reviewed Precision L
through the real Rules Lawyer browser component, authenticated local rules
router, private worker and configured streaming Writer. No hosted World,
persisted conversation or benchmark question was used. The deployed
catalog still uses the published server retriever.

## What was measured

In Chromium, time Enter in the question field to insertion of the verified
ruling in the conversation. Measure first provisional text separately.
Require a terminal cited answer, open its first source, close with Escape,
save the answer and check saved counts after reload. Use a fresh local
operator browser context per scenario, 360 or 1,440 pixels wide, reduced
motion, a disposable World identifier and no external browser requests.
The harness mounted the merged reader directly. Navbar access, full app
state and signed-in production checks remain separate.

The first-use group restarted the API and worker for each question.
Startup probes run before the socket is ready. Time to worker readiness
was 4.026 s median, 4.082 s maximum across six launches, separate from
Send. The warm group used eight fresh browser contexts with one question
and one follow-up each against the same running worker. Provider caches
were uncontrolled. Different questions prevent a causal speed comparison.
The samples are small. Nearest-rank p95 is the maximum in each row.

| Process and question | n | Draft median / p95 ms | Ruling median / p95 ms | Retrieval median / p95 ms | Writer median / p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| First use, ordinary | 3 | 749 / 805 | 951 / 1189 | 190 / 206 | 753 / 1023 |
| First use, involved | 3 | 1089 / 1417 | 1446 / 1618 | 524 / 591 | 846 / 1053 |
| Warm, ordinary | 8 | 1103 / 1575 | 1398 / 1951 | 393 / 573 | 854 / 1712 |
| Warm, involved | 8 | 1029 / 1338 | 1337 / 1697 | 533 / 793 | 835 / 899 |

All 22 answers were cited, saved and restored by count. No page-width
overflow was detected at answer insertion. Browser storage was discarded
with each context. The worker reported a successful directed walk probe,
directed additions and cell selections. All temporary sockets were removed.

## Rulings and attribution

Manual inspection found the requested ruling correct in each of the 22
examples. This was a local smoke check, without independent blind grading.
The scenarios included movement, Dodge, forced movement and Disengage,
Shove, shield stacking, weapon tables, Concentration, Advantage, Light,
Resistance, critical hits, combat rounds and difficult terrain. The two
hits example applies the damage trigger separately to each hit, an
interpretation of the cited trigger. The Dodge answer got the duration
right but phrased the attacker's Disadvantage awkwardly.

Inspected 33 returned passage occurrences against SRD 5.2.1 physical
pages (PDF SHA-256 8974902d109d6e63672d7c490bde9ccf052410503d9cfa768237154fbc5e3d87).
The passages supported the rulings, including the longsword row and
Versatile definition. One heading was misleading. Page 5 contains the
rounding rule under Round Down, while the index associated it with Ability
Modifiers. The page and quoted rule were correct. Do not present inferred
section metadata as verified source headings.
The local reader now shows only the physical page locator alongside the
source body for new and saved Precision citations. Existing search metadata
and the Writer payload are unchanged. The upstream label still needs review.

## Usage

Requested and returned model was gpt-6-luna. The 22 browser answers used
480,878 input tokens including 17,897 cached, plus 1,187 output tokens.
The estimate is $0.0471 using Buddy's planner pricing table. Two separate
service checks for cover and one browser instrumentation failure bring the
total to 25 calls and about $0.0537. The first harness tried to reread a
consumed stream. The corrected check inspected the accepted transcript.
The retry reported a cache hit. Actual billing and fast-tier
adjustments were unavailable. No model ran inside the retrieval comparisons.

## Release gates still open

Require reliable source labels, full hosted cross-surface checks and
release approval. Verify existing books, access changes, unfinished work,
keyboard focus, saved citations and cleanup at both widths. Recheck
latency on the deployment host, including worker readiness. Independently
qualify automatic construction before activating an automatically built
edition. No rules execution or portability claim.
