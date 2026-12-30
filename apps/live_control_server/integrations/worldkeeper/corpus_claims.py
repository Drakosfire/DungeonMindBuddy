"""Compile admitted corpus statements without interpreting names as World object IDs."""

from dataclasses import replace

from worldkeeper.application import contracts as wk

from graph_memory.extraction.corpus_reader.admission import Finding
from graph_memory.vnext.domain_runtime import CAMPAIGN_SCOPE_AXIS, GM_LABEL
from graph_memory.vnext.world_vocabulary import classification

CONTEXT = "dungeonbuddy.domain_metadata:world_context_v1"
ANCHOR = "dungeonbuddy.time:fictional_anchor_v1"
SCHEMA = "dmb_corpus_claim_v1"


def claim_intent(
    space: str,
    producer: str,
    finding: Finding,
    *,
    evidence: dict[str, str],
    campaign: str | None,
    session: int | None,
    audience_schema: bool,
) -> wk.WorldChangeIntent:
    """Only admitted evidence IDs and approved local relationships can cross this boundary."""
    expected = set(finding.current + finding.earlier)
    if (
        not finding.current
        or set(finding.current) & set(finding.earlier)
        or evidence.keys() != expected
        or not all(evidence.values())
        or len(set(evidence.values())) != len(expected)
    ):
        raise ValueError("Expected exact current and earlier passage bindings")

    record = finding.record
    historical = bool(finding.earlier)
    observed = False
    temporal = wk.TemporalScope(kind="unknown")
    if "proposition" in record:
        if (
            session is not None
            or record["id"] != finding.local_id
            or set(record["evidence"]) != expected
            or not set(finding.related) <= set(record["links"])
            or finding.local_id in finding.related
        ):
            raise ValueError("Reference supplied as a session event")
        kind = "reference"
        prefix = "Reference"
        text = record["proposition"]
        mode, basis = "fact", "asserted"
        content = {k: record[k] for k in ("category", "entities", "proposition")}
    else:
        if (
            not campaign
            or type(session) is not int
            or session < 1
            or (record["kind"] == "link") != historical
            or tuple(record["now"]) != finding.current
            or tuple(record["past"]) != finding.earlier
            or any(not a.startswith(f"{session}.") for a in finding.current)
            or any(not 0 < int(a.split(".")[0]) < session for a in finding.earlier)
        ):
            raise ValueError("Expected a campaign and session for recap evidence")
        kind = record["kind"]
        standing = record["standing"]
        observed = kind == "event" and standing == "observed"
        # A report is evidence of what was reported, not independent evidence
        # that its contents occurred. A decision does not complete its action.
        mode, basis, prefix = {
            "reported": ("fact", "asserted", "Reported"),
            "hypothesis": ("belief", "speculative", "Hypothesis"),
            "disputed": ("belief", "speculative", "Disputed"),
            "proposed": ("plan", "asserted", "Proposed"),
            "observed": (
                "observed_event" if observed else "fact",
                "asserted",
                "Observed",
            ),
        }[standing]
        if historical:
            prefix = "Historical connection · " + prefix
            if basis == "asserted":
                basis = "inferred"
        if observed:
            temporal = wk.TemporalScope.domain_ref(
                ANCHOR, {"start": {"session": session}}
            )
        text = record["text"]
        if text.strip() in ("", "?"):
            text = " · ".join(record[k] for k in ("actor", "predicate", "target"))
        if record["reporter"].strip() not in ("", "?", "narrator"):
            prefix += " · " + record["reporter"]
        if record["uncertainty"].strip() not in ("", "?"):
            text += " · " + record["uncertainty"]
        content = {
            k: v for k, v in record.items() if k not in {"now", "past", "answers"}
        }
    if not text.strip():
        raise ValueError("Empty corpus statement")

    payload = {
        "schema": SCHEMA,
        "kind": kind,
        "statement": content,
        "session": session,
        "local_id": finding.local_id,
        "current": [evidence[k] for k in dict.fromkeys(finding.current)],
        "earlier": [evidence[k] for k in dict.fromkeys(finding.earlier)],
        "related": list(finding.related),
    }
    model = wk.AudienceAssertionMetadata if audience_schema else wk.AssertionMetadata
    status = {"lifecycle": "active"} if audience_schema else {"standing": "provisional"}
    metadata = model(
        scope=(wk.ScopeBinding(CAMPAIGN_SCOPE_AXIS, campaign),) if campaign else (),
        visibility=wk.Visibility("labels_any", (GM_LABEL,)),
        epistemic_basis=basis,
        claim_mode="dungeonbuddy.claim:" + mode,
        evidence_ref_ids=tuple(sorted(evidence.values())),
        temporal_scope=temporal,
        **status,
    )

    summary = replace(
        metadata, domain_metadata=(wk.DomainMetadata.from_json(CONTEXT, payload),)
    )
    label = " ".join(text.split())
    facts = [
        wk.CreateFact(
            "name",
            "dnd5e:name",
            wk.LiteralFactValue.from_json(f"{prefix} · {label}"),
            metadata,
        ),
        wk.CreateFact(
            "statement",
            "dnd5e:summary",
            wk.LiteralFactValue.from_json(f"{prefix} · {text}"),
            summary,
        ),
    ]
    if observed:
        facts.append(
            wk.CreateFact(
                "kind",
                "dnd5e:classification",
                wk.TermRefFactValue(classification("event")),
                metadata,
            )
        )
    return wk.WorldChangeIntent(
        space, producer, (wk.CreateObject("claim", tuple(facts)),)
    )
