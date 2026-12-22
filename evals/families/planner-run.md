# GM Workflows · planner diagnostic

Use a clean 674202bd304d548134841920d44e0b625ca7c412 checkout with full
history, Python 3.13.12 and the frozen dependencies. Point adapter to the
absolute reviewed planner_run.py and DUNGEON_RESEARCH_ROOT to the reviewed
OverMind checkout. Use a private external directory. Preserve the first run.

```sh
export PYTHONPATH=src:. PYTHONDONTWRITEBYTECODE=1
"$PY" "$adapter" prepare "$private/locked"
# Review the exact entry.json in the research catalog first
"$PY" "$adapter" check "$private/locked"
# Supply OPENAI_API_KEY privately only for the registered run
"$PY" "$adapter" run "$private/locked"
"$PY" "$adapter" replay "$private/locked" --inventory-sha256 "$digest"
```

The four live fixtures use the same corpus, model policy, planner module
and planner evaluation tree as e9b48efe926054300507e8d7658af357d7d26262.
No matched historical transcript was located. Measure the planner component
using the original tool, round and final predicates, with all four needed
to pass. No Old Mill, live session, human preference or release credit.

In filename order, allow an initial Responses request and up to 25 tool
rounds per case, plus up to two statblock calls within each case. Ceiling
112 GPT-5.4 mini calls, no retries. No corpus writes or remote statblock
service. A rubric miss remains scored. Stop on transport, budget, evidence
or replay error. Retain partial results privately. Playback exercises the
same dispatcher and scorer against response bytes after matching request
bytes. Preserve timings and estimates separately from pass criteria.
