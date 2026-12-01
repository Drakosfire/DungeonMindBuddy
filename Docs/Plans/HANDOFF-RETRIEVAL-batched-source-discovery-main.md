# Restore batched native source discovery on main

ACTIVE serial successor to #5411 on `main` at
`e06ae4044ec6fac6a0a6ba2284e2b61b54eaf347`. Isolated branch
`codex/restore-batched-source-discovery-main` owns the existing Core source
adapter and its focused capture tests. Port the first-witness batch from
release #5379.

After the committed discovery grant, verify the World binding and make one
ordered Core batch for the first authorized witness per exact source pair.
Keep individual fallback opens in witness order only for unavailable pairs.
Preserve source membership, the exact capture and Event pins, and the final
binding and access checks. Retain the existing App grant and outcome commits.

Compare exact members and bodies with the individual opens, count actual
source-view batch and single opens, and cover fallback and access drift.
Run the ordinary Stafl and Event ballot fixtures for citation reopening.
This is a component saving. Measure the integrated latency at release
qualification.
