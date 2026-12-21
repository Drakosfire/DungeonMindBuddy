"""Campaign Home registration. Only the shared Home launcher dispatches."""

from evals.creative_partner import suite

FAMILY = "buddy-mireward-home-674202b"
EVIDENCE = suite.ROOT / "home-2026-12-21.md"


def registration(gate, actual, frozen):
    previous = dict(
        actual,
        history="18-independent-threads",
        surface="mounted-empty-Home",
        retrieval="empty-world-readonly-core",
    )
    changed = {
        "history": "One fresh conversation per campaign target.",
        "surface": "Start on Home with the seven campaign documents saved.",
        "retrieval": "Measure actual authorized page reads and exact passage reopening.",
    }
    metrics = dict(
        writer=["writer_ready"],
        apps=["scheduler_roundtrip", "monitored_tables"],
        src=["app_clone"],
        controller=["controller_ready"],
        surface=["browser_ready"],
        history=["empty_thread", "groups", "sends"],
        retrieval=["readonly_core", "pages"],
    )
    common = dict(
        baseline="creative-partner-mounted-home-674202b",
        evidence_sha256=gate.digest(EVIDENCE),
        freeze=frozen,
    )
    entry = dict(
        common,
        capabilities=previous,
        known=[],
        construction={
            k: {v: metrics[k] for v in sorted({previous[k], actual[k]})} for k in actual
        },
    )
    plan = dict(
        common,
        mode="ablation",
        inherit=sorted(set(actual) - changed.keys()),
        changes={k: dict(to=actual[k], why=v) for k, v in changed.items()},
        question="Does Buddy connect two identities and preserve seven campaign time boundaries with saved evidence?",
        prior_work="The Home delivery baseline had no saved sources. The existing campaign validators check fixtures only.",
        decision="Separate missed reads, source attribution, chronology and delivery. No comparative or promotion claim.",
        success="Retain 2 identity and 7 temporal positions separately with 4 and 11 witness markers, blind judgments and delivery vetoes.",
        repeat_reason="First Home measurement of these nine open campaign questions. One original Send each.",
    )
    return entry, plan
