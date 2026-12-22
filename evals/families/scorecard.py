"""Report independently scoped measurements. Never start a model or application."""

import argparse
import csv
import json
from hashlib import sha256

from .inventory import EVALS, ROOT, families, report, require
from .registrations import registrations

# Manual transcription from reviewed reports. Metrics can share replies.
SUPPLEMENT = "think_with_me/pi-read-loop-2026-12-21.md"
PAIRED = "think_with_me/pi-slice-three-pair-2026-12-21.md"
PARTNER = "creative_partner/v1/baseline-2026-12-21.md"
PINS = {
    SUPPLEMENT: "b7064a92da54fa9a8090bc7583927241624a1df1d50b55725cae286a8462d51a",
    PAIRED: "d6cf6216d421f8496f69810692b28dda13badc79335301702320e94e9e41a8ea",
    PARTNER: "5917f1857168b6cf37fbf6a86e2319c6963082b488ab8e6e4e0b5203b098392a",
}
MEASURES = {
    "partner": (
        PARTNER,
        {
            "keep": (20, 28),
            "edit": (5, 28),
            "replace": (3, 28),
            "independent_keep": (11, 16),
            "intact_pairs": (3, 8),
            "arc_keep": (9, 12),
            "usable_endings": (1, 2),
            "control_breaches": (1, 28),
        },
    ),
    "paired": (
        PAIRED,
        {
            "slice2": (15, 20),
            "slice3": (15, 20),
            "slice2_pairs": (3, 5),
            "slice3_pairs": (4, 5),
            "slice2_creative": (8, 10),
            "slice3_creative": (8, 10),
            "slice3_creative_unknown": (1, 10),
        },
    ),
    "recall": (
        SUPPLEMENT,
        {
            "passed": (30, 52),
            "strict_reuse": (0, 10),
            "reuse_sequence_vetoes": (2, 10),
            "reuse_direct_failures": (8, 10),
            "controls": (2, 3),
        },
    ),
    "attribution": (SUPPLEMENT, {"strict": (2, 4)}),
    "bridge": (SUPPLEMENT, {"passed": (3, 3)}),
    "adventure-demo": (SUPPLEMENT, {"saved_and_restored": (3, 3)}),
}


def validate(measures):
    require(
        sha256(json.dumps(measures, sort_keys=True).encode()).hexdigest()
        == "74b67eb14c3b6f8ae6ff43fe249b45c75b58b4f3e2e5888386993065faa929f9",
        "Review transcription against source reports",
    )
    for source, values in measures.values():
        require(source in PINS, "Unbound evidence")
        for n, d in values.values():
            require(0 <= n <= d and d > 0, "Invalid metric")
    partner = measures["partner"][1]
    require(
        sum(partner[k][0] for k in ("keep", "edit", "replace")) == 28
        and all(partner[k][1] == 28 for k in ("keep", "edit", "replace")),
        "Incomplete usability grades",
    )
    require(
        partner["independent_keep"][0] + partner["arc_keep"][0] == partner["keep"][0],
        "Inconsistent Keep counts",
    )
    for suite, metric, n in (
        ("paired", "slice2", 20),
        ("paired", "slice3", 20),
        ("recall", "passed", 52),
        ("attribution", "strict", 4),
        ("bridge", "passed", 3),
    ):
        require(measures[suite][1][metric][1] == n, "Frozen schedule changed")


# The study is separate from older measurements and spent admissions.
STUDY = "674202bd304d548134841920d44e0b625ca7c412"
OVERVIEW = "families/baselines-674202b.md"
STUDY_REPORTS = {
    "B01": ["mounted Home", ["creative_partner/v1/home-2026-12-21.md"]],
    "B02": ["stopped at M06", ["families/campaign-2026-12-21.md"]],
    "B03": ["retrieval only", ["families/retrieval-2026-12-21.md"]],
    "B04": ["six registered cases", ["families/agency-2026-12-21.md"]],
    "B05": ["unmarked editor subset", ["families/authoring-2026-12-21.md"]],
    "B06": ["canon reducer", ["families/canon-2026-12-21.md"]],
    "B07": [
        "opening stopped, separate planner completed",
        ["families/mill-2026-12-21.md", "families/planner-2026-12-21.md"],
    ],
    "B08": [
        "original control and partial publication",
        ["families/ingestion-control-2026-12-21.md"],
    ],
    "B09": [
        "controlled service, defective follow-up metric",
        ["families/recovery-2026-12-21.md"],
    ],
}
STUDY_PINS = {
    "creative_partner/v1/home-2026-12-21.md": "e5538a9874db63e79cd92e8fd3d42824548ec34ba6d5eacc97a00dd310057344",
    "families/campaign-2026-12-21.md": "9f9b9892fe385d4a0128aa6a9463f2bb3b1cc881e0519c80122edcc5a1b532b3",
    "families/retrieval-2026-12-21.md": "d133ea71c54fc60cebcba2dedbf7cff937052ff099cbe9c6f84285e9c786c223",
    "families/agency-2026-12-21.md": "d3c8ea45a7b6eed489eca44ce73e41dc286927444f27ff231361f35b3aeebbbd",
    "families/authoring-2026-12-21.md": "009d5fe4ad89c54035a0f0b9f5781a5dad589fc3a7c52bb424f10a2bcd82df50",
    "families/canon-2026-12-21.md": "475f1e25bb257f3914b5315889dd9a83491229f9455293f51fa747f301c74906",
    "families/mill-2026-12-21.md": "19dc25b1855285b99bbb9feb4f4e03b7e09c1fd485e007592b0594aaf20f34c4",
    "families/planner-2026-12-21.md": "cc1c3524f4e3114daccd7c9f4bc1b7bfd4d7ddfc19158c5c93ea41accf8143fe",
    "families/ingestion-control-2026-12-21.md": "5b0749831018965e1fe2796d3317cb7c46daaa94686c158428358705b15d83b0",
    "families/recovery-2026-12-21.md": "eaffedcd4a401b6a7dddc53c86bf4a8deefff200309d8c8deeaf31e46160d290",
    "families/baselines-674202b.md": "ba0b6a79e554b463a7c332c820b59f70dce29536819924968f3e20de2044beb7",
}


def pinned_study():
    require(set(STUDY_REPORTS) == set(families()), "Missing study family")
    require(
        sha256(json.dumps(STUDY_REPORTS, sort_keys=True).encode()).hexdigest()
        == "164d114ef2b0d5d7200a91dff6a8ba9dccc56544b2be9c5b986d1656b7911d44",
        "Review study family assignments",
    )
    sources = [path for _, paths in STUDY_REPORTS.values() for path in paths]
    require(
        len(sources) == len(set(sources))
        and set(sources) | {OVERVIEW} == set(STUDY_PINS),
        "Study report inventory changed",
    )
    for path, pin in STUDY_PINS.items():
        require(
            sha256((EVALS / path).read_bytes()).hexdigest() == pin,
            "Review changed study report: " + path,
        )
    result = {
        key: dict(product=STUDY, scope=scope, reports=list(paths), overview=OVERVIEW)
        for key, (scope, paths) in STUDY_REPORTS.items()
    }
    # Separate reviewed head. Offline catalog validation covers local reports only.
    result["B08"]["external_report"] = {
        "revision": "e13059104ef5cf5b8b66830ef3f564923662cbf1",
        "path": "evals/families/ingestion-2026-12-21.md",
        "sha256": "50d5ad9f68831b5f7a37c4c81d561bb2381c94d61833203eaa6da3b1a9f2dd22",
    }
    return result


def cards():
    validate(MEASURES)
    for path, pin in PINS.items():
        require(
            sha256((EVALS / path).read_bytes()).hexdigest() == pin,
            "Review changed evidence: " + path,
        )
    owners = families()
    study = pinned_study()
    result = {
        key: dict(**owner, suites=[], registrations=[], pinned_study=study[key])
        for key, owner in owners.items()
    }
    for row in registrations():
        result[row["family"]]["registrations"].append(row)
    seen = set()
    data = (ROOT / "suites.psv").read_bytes()
    require(
        sha256(data).hexdigest()
        == "7d50794f12a7034b0748fb31b17915b2903960dc16b2aa207047c6d8190d3d23",
        "Review suite changes",
    )
    for family, key, unit, fixture, entry, grading, criterion in csv.reader(
        data.decode().splitlines(), delimiter="|"
    ):
        require(
            family in owners and key and key not in seen and unit and criterion,
            "Invalid suite",
        )
        seen.add(key)
        for path in (fixture, entry, grading):
            require((EVALS / path).is_file(), "Missing suite reference: " + path)
        record = dict(
            id=key,
            denominator=unit,
            fixture=fixture,
            entry=entry,
            grading=grading,
            criterion=criterion,
            status="No comparable baseline indexed",
        )
        if key in MEASURES:
            source, metrics = MEASURES[key]
            record.update(
                status="Development only",
                date="2026-12-21",
                source=source,
                metrics={
                    name: dict(count=n, out_of=d) for name, (n, d) in metrics.items()
                },
            )
        result[family]["suites"].append(record)
    require(seen >= MEASURES.keys(), "Lost evidence")
    for family, card in result.items():
        require(card["suites"], "Missing suite")
        card["history"] = report(family)["entries"]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families(), nargs="?")
    selection = parser.parse_args().family
    catalog = cards()
    if selection:
        print(json.dumps(catalog[selection], indent=2))
    else:
        for code, card in catalog.items():
            print(code, card["name"], ", ".join(row["id"] for row in card["suites"]))
