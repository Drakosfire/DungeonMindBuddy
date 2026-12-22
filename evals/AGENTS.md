# Buddy evaluation instructions

Follow the [repository policy](../AGENTS.md) and the [lab guide](README.md).
Derive behavior from source material. Keep gold evaluation-only and test
generalization on unseen cases. Verify the changed boundary with focused
cases and owned disposable data.

## Independent assessments

Assigned work and goals that require independent blind audits authorize spawning fresh Codex subagents for those audits without separate approval. Give each reviewer only the assigned source material and review instructions. Withhold candidate outputs, gold, expected answers, and prior findings until the independent review is recorded. Keep the audit within the assigned scope.

## Research preflight

Before implementation, benchmarking or inference for research, follow the
[shared preflight](https://github.com/Drakosfire/DungeonOverMind/blob/main/Research/preflight/README.md).
Name the strongest applicable baseline, locate its code and evidence, check
prior answers, state the unresolved decision and success criteria, and account
for every inherited or changed capability. A newer implementation cannot
silently replace the baseline. Use saved evidence first.

Require a validated plan before running. Bind the gate to the runner's actual
settings and inputs. For a new workflow register its baseline and wire the
gate before experimenting, including scratch runs. Declare intentional
ablations and justify repeats. Preserve receipts, report gains and regressions,
and promote only by an explicit reviewed decision. Keep private evidence local.

Verify inherited and replacement capabilities on the constructed worker before
benchmark queries. Require a shared receipt with live measurements. A plan,
mapped labels or raw graph counts alone cannot establish usable traversal.
