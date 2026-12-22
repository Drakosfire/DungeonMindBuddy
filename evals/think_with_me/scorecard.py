"""Private offline scorecards for normalized ordinary captures."""

import argparse
import json
import math
from pathlib import Path
from statistics import median

from .score import binding, score

METRICS = (
    "visible_ms",
    "provider_calls",
    "tokens",
    "billed_usd",
    "repeated_reads",
    "gm_corrections",
    "external_transfers",
)


def measurements(capture):
    values = {}
    for name in METRICS:
        value = capture.get(name)
        if value is not None:
            numeric = (int, float) if name in {"visible_ms", "billed_usd"} else (int,)
            if type(value) not in numeric or not math.isfinite(value) or value < 0:
                raise ValueError(f"invalid {name}")
        values[name] = value
    return values


def repeat_count(captures):
    """Count A05 fetches of a passage and revision already fetched at A04."""
    previous, current = (
        captures.get(case, {}).get("passage_reads") for case in ("A04", "A05")
    )
    for items in (previous, current):
        if items is not None and (
            not isinstance(items, list)
            or any(
                not isinstance(key, list)
                or len(key) != 3
                or not all(isinstance(x, str) and x.strip() for x in key)
                for key in items
            )
        ):
            raise ValueError("invalid passage_reads")
    if previous is None or current is None:
        return None
    return sum(key in previous for key in current)


def report(captures, reviews):
    """Preserve denominators, evidence and original grades, even on assisted turns."""
    result = score(captures, reviews)
    result["a05_repeat_fetches"] = repeat_count(captures)
    result["input_sha256"] = binding([captures, reviews])
    result["first_observed_failure"] = {}
    for case, row in result["turns"].items():
        if row["status"] == "fail":
            result["first_observed_failure"].setdefault(case[0], case)
        if case not in captures:
            continue
        data = captures[case]
        row.update(
            capture_sha256=binding(data),
            review=reviews.get(case),
            measurements=measurements(data),
            observation={
                k: data.get(k)
                for k in (
                    "turn_id",
                    "conversation_id",
                    "destination",
                    "reads",
                    "passage_reads",
                    "effects",
                    "assisted",
                    "reloaded",
                    "error",
                    "retry_ids",
                )
            },
        )
    result["metrics"] = {}
    for name in METRICS:
        values = [
            r["measurements"][name]
            for r in result["turns"].values()
            if r.get("measurements", {}).get(name) is not None
        ]
        aggregate = median if name == "visible_ms" else sum
        result["metrics"][name] = dict(
            observed=aggregate(values) if values else None,
            samples=len(values),
            expected=len(result["turns"]),
        )
    return result


def regressions(control, candidate):
    """Diagnostics for two complete development runs. Never authorizes promotion."""
    lost, hard, incomplete = [], {}, []
    for case, old in control["turns"].items():
        new = candidate["turns"][case]
        if old["status"] == "pass" and new["status"] != "pass":
            lost.append(case)
        added = set(new.get("hard", ())) - set(old.get("hard", ()))
        if added:
            hard[case] = sorted(added)
        if any(
            r["status"] in {"unknown", "unreached"} or r.get("gaps") for r in (old, new)
        ):
            incomplete.append(case)
    increases = {}
    for name in ("tokens", "visible_ms"):
        a, b = (arm["metrics"][name] for arm in (control, candidate))
        increases[name] = (
            b["observed"] * 5 > a["observed"] * 6
            if all(x["samples"] == x["expected"] for x in (a, b))
            else None
        )
    return dict(
        lost_passes=lost,
        new_hard=hard,
        incomplete=incomplete,
        over_twenty_percent=increases,
    )


def unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate JSON key")
    return result


def _preview_segments(segments):
    """Mirror only the saved limitation projection. Claims remain byte-bound."""
    from application_state.agent_conversation.source_writer_output import LIMITATIONS

    result = []
    for segment in segments:
        if segment["kind"] != "limitation":
            result.append(segment)
            continue
        code = segment.get("code")
        if not isinstance(code, str) or code not in LIMITATIONS or segment != {
            "kind": "limitation", "code": code, "text": LIMITATIONS[code],
            "question_phrase": None,
        }:
            raise ValueError("Unverified saved limitation")
        result.append({"kind": "limitation", "text": LIMITATIONS[code]})
    return result


def _world_ledger_turn(directory, history, turn, load):
    """Use the exact saved preview only after binding recovery and both histories."""
    outcome = load(directory / "original-outcome.json")
    saved = outcome["saved_turn"]
    terminal = load(directory / "answer-http.json")
    request = load(directory / "request.json")
    if not (
        outcome["status"] == "found"
        and terminal["status"] == 200
        and binding(terminal["body"]["saved_turn"]) == binding(saved)
        and terminal["body"]["turn_id"] == saved["client_turn_id"] == request["turn_id"]
        and terminal["body"]["answer"]["text"] == saved["assistant_text"]
        and request["message"] == saved["user_text"]
        and saved["status"] == "completed"
        and saved["world_id"] == history["world_id"]
        and saved["conversation_id"] == history["active_conversation_id"]
        and all(
            saved[k] == turn[k]
            for k in ("turn_id", "sequence", "assistant_text", "user_text")
        )
    ):
        raise ValueError("Unbound saved World turn")
    preview = saved["citation_preview"]
    if (
        preview["status"] != "ready"
        or preview["surface_id"] != saved["provenance"]["surface_id"]
        or "\n".join(row["text"] for row in preview["answer_segments"])
        != saved["assistant_text"]
    ):
        raise ValueError("Invalid saved World citation preview")
    for name in ("world-capture", "reloaded-world"):
        packet = load(directory / (name + ".json"))
        active = packet["history"]
        (row,) = [r for r in active["messages"] if r["sequence"] == saved["sequence"]]
        if (
            binding(packet["saved"]) != binding(saved)
            or packet["terminal"] != terminal["body"]
            or packet["request"] != request
            or active["world_id"] != saved["world_id"]
            or active["active_conversation_id"] != saved["conversation_id"]
            or active["conversation_id"] != saved["conversation_id"]
            or any(
                binding(row[k]) != binding(saved[k])
                for k in (
                    "turn_id",
                    "user_text",
                    "assistant_text",
                    "status",
                    "citation_preview",
                    "provenance",
                )
            )
        ):
            raise ValueError("Inconsistent World citation history")
    completion = (turn.get("plan_context") or {}).get("completion")
    if completion is not None and binding(_preview_segments(completion["answer_segments"])) != binding(
        preview["answer_segments"]
    ):
        raise ValueError("Conflicting Plan and World citation segments")
    return dict(turn, plan_context={"completion": preview})


# The offline audit runs inside the product overlay without the external launcher.
_SCREEN_ACTION_PRODUCTS = {
    "control": dict(
        revision="1ba2c6251f99bfb161b5cb31a32b77027bb0d82d",
        apps="05d211cc5c00f772fe26b20a491b854030483706",
        server="fda958ebdfd32ff8be10700e2e5d0cdac4e5eb54",
    ),
    "candidate": dict(
        revision="6b0464d3a03815ecc2ed6292baeaaa5c724f2270",
        apps="0d9783f8714aac84be82a24b6010a95152ad3549",
        server="e1e8dcc9bef6b75d0eff2a96d9b472d9ee30bb64",
    ),
}
_SCREEN_ACTION_SRC = "b500e422a9ff619871d6239c76e02c68b8ed7575"


def audit_saved_pages(run, captures):
    """Recheck positive saved-page credits without changing signed review inputs."""
    from .citations import ledger_coverage
    from .score import messages

    def load(path):
        return json.loads(path.read_bytes(), object_pairs_hook=unique)

    recipe = load(run / "recipe.json")
    record = recipe["record"]
    checked = {}
    for case in ("A04", "B04"):
        capture = captures.get(case, {})
        if capture.get("ledger_verified") is not True:
            continue
        (directory,) = run.glob(f"group-*/{case}")
        history = load(directory / "history-after.json")
        (turn,) = (
            row for row in history["turns"] if row["turn_id"] == capture["turn_id"]
        )
        if not (
            history["world_id"] == record["world"]
            and history["active_conversation_id"] == capture["conversation_id"]
            and turn["lifecycle_status"] == "completed"
            and turn["user_text"] == capture["message"] == messages()[case]
        ):
            raise ValueError(f"{case} saved conversation mismatch")
        world_candidate = False
        arm = recipe.get("pair", {}).get("arm")
        if "pair" in recipe:
            if arm not in {"control", "candidate"}:
                raise ValueError("Invalid assessment arm")
            receipt = load(run / "verified.json")
            if receipt["status"] != "verified":
                raise ValueError("Unverified worker")
            shared_family = receipt["family"] in {
                "buddy-think-c3-entry",
                "buddy-think-shared-opening",
                "buddy-think-receipt-repeat",
                "buddy-think-reload-evidence",
                "buddy-think-retained-delivery",
                "buddy-think-release-integration",
            }
            world_candidate = shared_family and arm == "candidate"
            if receipt["family"].startswith("buddy-think-slices-"):
                from evals import twm_slices
                from . import admission

                twm_slices.check_receipt(admission.policy(), receipt, arm)
                world_candidate = True
            elif receipt["family"] == "buddy-think-pi-writer-pair":
                from .pi_pair import check_receipt

                check_receipt(receipt, arm)
                world_candidate = True
            elif receipt["family"] == "buddy-think-screen-action-pair":
                if (
                    receipt["frozen"]["products"] != _SCREEN_ACTION_PRODUCTS
                    or receipt["plan"]["freeze"] != receipt["frozen"]
                    or receipt["actual"]["apps"] != _SCREEN_ACTION_PRODUCTS[arm]["apps"]
                    or receipt["actual"]["src"] != _SCREEN_ACTION_SRC
                ):
                    raise ValueError("Mismatched screen action product")
                world_candidate = True
            elif receipt["family"] == "buddy-think-world-page-result":
                if receipt["actual"]["apps"] != receipt["frozen"]["products"][arm]["apps"]:
                    raise ValueError("Mismatched World arm")
                world_candidate = True
            elif not shared_family and receipt["family"] != "buddy-think-with-me":
                raise ValueError(f"Unknown {arm} family")
        world_capture = (
            world_candidate
            or (directory / "original-outcome.json").exists()
            or (directory / "world-capture.json").exists()
            or (directory / "reloaded-world.json").exists()
        )
        if world_capture:
            turn = _world_ledger_turn(directory, history, turn, load)
        proof = load(directory / "related-citation-reopen.json")
        coverage = ledger_coverage(record, turn, proof)
        answer = turn["assistant_text"]
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError(f"{case} missing saved answer")
        allowed = [answer]
        # Historical single-claim packets rendered the citation number and
        # appended the opened passage before blind review. Rebuild it exactly.
        segments = turn["plan_context"]["completion"]["answer_segments"]
        if not world_capture and len(segments) == 1 and len(proof["citations"]) == 1:
            citation = proof["citations"][0]
            title = citation["page"]["title"]
            passage = " ".join(citation["body"]["excerpts"])
            allowed.append(f"{answer}1\nOpened citation: {title} — {passage}")
        if capture["answer"] not in allowed:
            raise ValueError(f"{case} saved answer mismatch")
        if not coverage["wheel"] or (case == "A04" and not coverage["gate"]):
            raise ValueError(f"{case} insufficient reopened ledger evidence")
        checked[case] = dict(
            coverage=coverage, evidence_sha256=binding([record, turn, proof])
        )
    return checked


def audit_browser(run, captures):
    """Check a complete development run against the worker's browser evidence."""
    from .score import messages

    def load(path):
        return json.loads(path.read_bytes(), object_pairs_hook=unique)

    def ids(observation):
        return [turn["id"] for turn in observation["turns"]]

    cases = messages()
    if set(captures) != set(cases):
        raise ValueError("Browser audit requires all development cases")
    arc = []
    assisted = False
    missing, interventions = [], []
    reopened = reply_opens = 0
    for case, message in cases.items():
        (directory,) = run.glob(f"group-*/{case}")
        capture = captures[case]
        browser = load(directory / "browser.json")
        history = load(directory / "history-after.json")
        key = capture["turn_id"]
        if case.startswith("B"):
            assisted = False
            arc = []
        if case == "A07":
            reload = load(directory / "reload.json")
            if (
                capture.get("reloaded") is not True
                or ids(reload) != arc
                or reload.get("priorEffects") != {"complete": True, "events": []}
            ):
                raise ValueError("A07 reload evidence mismatch")
        if case != "A07" and (directory / "reload.json").exists():
            raise ValueError(f"{case} unexpected planned reload")
        markers = [
            (directory / name).exists()
            for name in (
                "blocked.json",
                "assisted-reload.json",
                "restored-browser.json",
            )
        ]
        if any(markers) and not all(markers):
            raise ValueError(f"{case} incomplete recovery evidence")
        if all(markers):
            restored = load(directory / "restored-browser.json")
            recovery = load(directory / "assisted-reload.json")
            if (
                not arc
                or recovery["previous"] != arc[-1]
                or ids(restored) != arc
                or restored.get("priorEffects") != {"complete": True, "events": []}
                or load(directory / "blocked.json").get("blockedBeforeActivation")
                is not True
            ):
                raise ValueError(f"{case} recovery mismatch")
            assisted = True
        if (
            browser["assisted"] is not assisted
            or capture.get("assisted") is not assisted
        ):
            raise ValueError(f"{case} assistance mismatch")
        if assisted:
            interventions.append(case)
        arc.append(key)
        if (
            history["active_conversation_id"] != capture["conversation_id"]
            or [t["turn_id"] for t in history["turns"]] != arc
            or history["turns"][-1]["user_text"] != message
            or ids(browser).count(key) > 1
        ):
            raise ValueError(f"{case} browser history mismatch")
        if (
            not {"visibleTurn", "visible_ms", "reopened", "reopenedForReply"}
            <= browser.keys()
        ):
            raise ValueError(f"{case} needs current browser evidence")
        for flag in ("reopened", "reopenedForReply"):
            if type(browser[flag]) is not bool:
                raise ValueError(f"{case} invalid navigation evidence")
        reopened += browser["reopened"]
        reply_opens += browser["reopenedForReply"]
        latency = measurements(browser)["visible_ms"]
        if latency != measurements(capture)["visible_ms"] or browser["visibleTurn"] != (
            key if latency is not None else None
        ):
            raise ValueError(f"{case} visible timing mismatch")
        if latency is None:
            missing.append(case)
        elif (
            ids(browser).count(key) != 1
            or browser.get("status") != 200
            or history["turns"][-1].get("lifecycle_status") != "completed"
            or not isinstance(history["turns"][-1].get("assistant_text"), str)
            or (directory / "delivery-failure.json").exists()
        ):
            raise ValueError(f"{case} unconfirmed visible reply")
    return dict(
        missing_visible=missing,
        assisted_cases=interventions,
        composer_reopens=reopened,
        reply_reopens=reply_opens,
        unassisted_visible=not missing and not interventions,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path)
    parser.add_argument("reviews", type=Path)
    parser.add_argument(
        "--saved-pages",
        type=Path,
        help="Audit positive ledger credits against the private worker run",
    )
    parser.add_argument(
        "--browser-run",
        type=Path,
        help="Audit visibility, reload and assistance against the private development run",
    )
    args = parser.parse_args()
    captures, reviews = (
        json.loads(p.read_text(encoding="utf8"), object_pairs_hook=unique)
        for p in (args.captures, args.reviews)
    )
    result = report(captures, reviews)
    if args.browser_run:
        result["browser_audit"] = audit_browser(args.browser_run, captures)
    if args.saved_pages:
        result["saved_page_audit"] = audit_saved_pages(args.saved_pages, captures)
    print(json.dumps(result, sort_keys=True, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
