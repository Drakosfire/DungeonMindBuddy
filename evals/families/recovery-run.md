# B09 controlled worker loss on 674202b

Use a clean, full-history checkout at 674202bd304d548134841920d44e0b625ca7c412.
Use the locked Python 3.13.12 environment and Node 22.23.0. Build apps/pi-worker
with npm ci --ignore-scripts and npm run build. Use the external reviewed
adapter path and point DUNGEON_RESEARCH_ROOT to the reviewed catalog.

```sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:.
"$PY" "$adapter" prepare "$private/locked"
# Review and register entry.json before check. Never reuse a spent registration.
"$PY" "$adapter" check "$private/locked"
# Only inside a new disposable App assignment via scripts.ci_app_database
# with the owner file, database URL, pg_dump and pg_restore available
"$PY" "$adapter" run "$private/locked"
# After disposal, replay from the checkout with the printed inventory digest
"$PY" "$adapter" replay "$private/locked" --inventory-sha256 "$digest"
```

One managed pytest process runs 41 mapped controls and 47 current additions,
each once. These are real service and worker tests with controlled provider
responses. No hosted access, paid inference, operator credential or browser.
After each of twelve forced losses, measure a fresh request before teardown.
Keep that outcome separate. Never replace a failed first response. Preserve
failed assertions, skips and fixture errors. Missing positions, a failed
probe capture or a remote transport attempt prevent certification. Retain
the private log, observations, receipt and separate removal evidence.
Do not infer live generation quality or pool these with the paused 99.
