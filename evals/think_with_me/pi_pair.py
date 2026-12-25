"""Slice 2 frozen World comparison. The shared header binds both distinct executables."""

FAMILY = "buddy-think-pi-writer-pair"
SRC = "0881f3126a475851744ce9fad5a605bd6acc617d"
PRODUCTS = {
    "control": dict(
        revision="4d01fd375b3db3d753d9a3269a4e40583a51d17e",
        apps="ac04a5b33bc4b11489c7cb126ac5ea839ed9c0ee",
        server="f297cf69e276a91d35a52119c5d9171014a11dd7",
        scheduler="f4dc3aec63b3212894019600d7698cd00c98509b186b51045bcd6e6592dabd68",
    ),
    "candidate": dict(
        revision="c3f7d6c1166dd76ac23ab920d4111567ee7e85e9",
        apps="d59fd36f45478d36b8ecda3f95edb7035c73c67c",
        server="c246f3d266319e6e2b4ed3ad29405d8cc28ab584",
        scheduler="5ecfa1e4ba39ab17a9c30930a9acf6b24f105f34ad8f4dde8b61b7e9c2cacf39",
    ),
}


def options(arm):
    return dict(
        expected_scheduler=PRODUCTS[arm]["scheduler"], projection=arm == "candidate"
    )


def matched(spec, arm):
    from . import c3

    pins = spec["pins"]
    if spec["pair"]["first"] != "control":
        raise ValueError("Unexpected Pi comparison order")
    if spec["pair"]["arm"] != arm or pins["scheduler"] != PRODUCTS[arm]["scheduler"]:
        raise ValueError("Unregistered Pi scheduler for arm")
    pair = {k: p["scheduler"] for k, p in PRODUCTS.items()}
    return c3.matched(dict(spec, pins=dict(pins, scheduler=pair)))


def check_receipt(receipt, arm):
    frozen = receipt["frozen"]
    if (
        receipt["family"] != FAMILY
        or frozen["products"] != PRODUCTS
        or receipt["plan"]["freeze"] != frozen
        or receipt["actual"]["apps"] != PRODUCTS[arm]["apps"]
        or receipt["actual"]["src"] != SRC
    ):
        raise ValueError("Mismatched Pi product")


def replay(path, arm, request, turn, *, pi_options=None):
    from . import pi_capture
    from .reload_evidence import load

    import json

    trace = load(path, "context-trace")["body"]
    verified = pi_capture.verify(
        path,
        request,
        turn,
        trace,
        **(options(arm) if pi_options is None else pi_options),
    )
    if (
        json.dumps(verified, sort_keys=True)
        != json.dumps(load(path, "pi-verified"), sort_keys=True)
        or verified["lifecycle_status"] != turn["lifecycle_status"]
    ):
        raise ValueError("Changed Pi observation")
    return verified


def loop_choice(vote, selected, fallback):
    from application_state.agent_conversation.surface_action_catalog import (
        SUGGESTIONS_WITH_SOURCE,
        WORLD_SUGGESTIONS,
    )

    work = vote["requested_work"]
    action = selected.get("world_action")
    operation = selected["operation"]
    reading = operation == "discover_more"
    relation = (selected.get("revision_response") or {}).get("relation")
    if relation not in (None, "new_topic"):
        if action or selected.get("preview_capability"):
            raise ValueError("Unexpected action on pending revision")
        return "read_source" if reading and relation != "repeat" else "discuss"
    if action in WORLD_SUGGESTIONS and action != work:
        raise ValueError("Unrequested suggestion")
    if (
        work in ("inspect_relationship", "preview_document", "read_source", "discuss")
        or work in WORLD_SUGGESTIONS
    ):
        keep = False
        if work in WORLD_SUGGESTIONS:
            keep = vote["requested_result"] == "use_action" and all(
                vote["answers"][name]["probabilities"][vote[name]] > 0.5
                for name in ("requested_work", "requested_result")
            )
        source = work in SUGGESTIONS_WITH_SOURCE or work in (
            "inspect_relationship",
            "preview_document",
            "read_source",
        )
        if (
            action != (work if keep else None)
            or operation != ("discover_more" if source else "finish_retrieval")
            or selected.get("preview_capability")
            or selected.get("draft_origin")
            or selected.get("saved_origin")
        ):
            raise ValueError("Inconsistent suggestion or source selection")
        return work if keep else ("read_source" if source else "discuss")
    return fallback


def check_choice(summary, vote, selected, *, single_loop=False):
    from application_state.agent_conversation.surface_action_catalog import CAPABILITIES

    # A split action vote may resolve to discussion. Reads preserve the raw choice.
    if (
        selected["operation"] != "finish_retrieval"
        or selected.get("draft_origin")
        or selected.get("saved_origin")
    ):
        expected = vote["requested_work"]
    else:
        expected = selected.get("world_action") or "discuss"
        preview = selected.get("preview_capability")
        if preview is not None:
            owner = CAPABILITIES[preview]
            expected = (
                owner.preview_key
                if expected == "discuss" and owner.proposal_type
                else "discuss"
            )
    if single_loop:
        expected = loop_choice(vote, selected, expected)
    if (
        summary["opening_provider_attempt_id"] != vote["provider_attempt_id"]
        or summary["work"] != expected
    ):
        raise ValueError("Inconsistent Pi selection")


def check_revision(path, summary, relation, *, single_loop=False):
    from . import pi_capture
    from .reload_evidence import load

    record = load(path, "pi-capture")
    if pi_capture._digest(record, sort=True) != summary["capture_sha256"]:
        raise ValueError("Changed Pi capture after replay")
    observed = (
        summary["revision"]
        if single_loop
        else record["events"][1]["result"]["revision"]
    )
    if observed is not (relation is not None and relation != "new_topic"):
        raise ValueError("Inconsistent Pi revision")
