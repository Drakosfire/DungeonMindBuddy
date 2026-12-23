"""Verify the shipped observer against independent original Send evidence."""

from .reload_evidence import load

PROFILE = "d90d50968f6294915fa3b31bef11603ca7e1cec4b762995d9d98ee208d365652"
PAIRED = "8011b49d7d0b25fb626a7165146ad08260397155718d6245b8212580cca76dab"
EMPTY = "280f0ff3040b564ba32dc55e3ef36d815ecc036012c6b143874445836c7c23a0"
SCHEDULER = "ad4d1d0975585296bce67c276c60966ad1eb58c0650c6154e192418510a94db5"


def order(events, capture, references):
    expected = {}
    for kind in ("opening", "ballot", "writer", "review"):
        for item in capture.get(kind + "s", []):
            key = item["provider"]
            if not key or key in expected or key not in references:
                raise ValueError("Unbound Pi authorization")
            expected[key] = kind
    # Resolution may have independent decisions outside the Pi read ballots.
    observed = [
        (row["data"]["provider_attempt_id"], row["kind"])
        for row in events
        if row["kind"] in ("opening", "ballot", "review", "writer")
    ]
    if observed != [(key, expected[key]) for key in references if key in expected]:
        raise ValueError("World provider order changed")


def check(events, client, attempt, summary, references):
    if (
        events[0]["client"] != client
        or attempt["client_turn_id"] != client
        or attempt["attempt"] != 1
        or attempt["world_id"] != events[0]["world"]
        or events[-1]["invocation"] != summary["invocation_count"]
        or sum(r["kind"] == "start" for r in events) != summary["invocation_count"]
    ):
        raise ValueError("Wrong World invocation")
    if attempt["status"] == "completed" and (
        summary["invocation_count"] != 1
        or not events[-1]["data"]["returned"]
        or events[-1]["data"]["unacknowledged"] is not None
    ):
        raise ValueError("Incomplete World execution")
    ids = {"writer": [], "review": [], "opening": []}
    seen = set()
    for row in events:
        kind = row["kind"]
        if kind not in (*ids, "ballot"):
            continue
        d = row["data"]
        key = d["provider_attempt_id"]
        if (
            key in seen
            or d["turn"] != attempt["turn_id"]
            or d["conversation"] != attempt["conversation_id"]
            or d["attempt"] != 1
            or d["request_id"] != "generationengine:" + key
            or references.get(key) != d["sha256"]
        ):
            raise ValueError("Changed World authorization")
        seen.add(key)
        if kind in ids:
            ids[kind].append(key)
    opening = summary.get("opening_provider_attempt_id")
    if (
        ids["opening"] != ([opening] if opening else [])
        or ids["writer"] != summary["writer_provider_attempt_ids"]
        or ids["review"] != summary["review_provider_attempt_ids"]
    ):
        raise ValueError("Provider sequence differs from Pi capture")


RECORD_PROFILE = "64fb191231194e6415fe702884f07952a297eaa397eb4ac3c9e9ba58e35f89f5"
RECORD_MANIFEST = dict(version="world_experiment_v1",
                       opening=dict(focus_scope="document_v1", scope_question="need_v1"))


def verify_record_menu(request, questions):
    from application_state.agent_conversation import surface_action_catalog as catalog

    base = catalog.prepare_opening_intent(
        "world", dict(surface="world", user_utterance=request["message"]),
        world_opening_version="v4", source_scope="optional_v1",
    )
    scope = catalog.evidence_need(base.questions[1])
    if questions["source_scope"] != dict(type="choice", instructions=scope.question,
                                        criteria=scope.option_descriptions):
        raise ValueError("Wrong mounted evidence question")
    saved = request["surface"]["surface_id"] if request.get("origin_work") else None
    expected = catalog.focused_record_criteria(saved) if saved else {}
    criteria = questions["requested_work"]["criteria"]
    if {k: criteria[k] for k in (catalog.SAVED_ONLY, catalog.SAVED_WITH_SOURCE)
            if k in criteria} != expected:
        raise ValueError("Wrong mounted document scope")


def audit(run, count, *, record_need=False):
    from .observation import replay

    result = {}
    for group in sorted(run.glob("group-*")):
        tips = load(group, "observer-tips")
        paths = list(group.glob("*/request.json"))
        clients = {load(p.parent, "request")["turn_id"]: p.parent for p in paths}
        if not clients or len(clients) != len(paths) or len(clients) != len(tips):
            raise ValueError("Incomplete World coverage")
        world = load(paths[0].parent, "request")["owner_scope"]["world_id"]
        for key, events in replay(
            group / "observations",
            tips,
            world=world,
            profile=RECORD_PROFILE if record_need else PROFILE,
            scheduler=SCHEDULER,
        ).items():
            client = events[0]["client"]
            path = clients.pop(client)
            (attempt,) = load(path, "attempt-rows")
            (trace,) = load(path, "context-trace")["body"]["attempts"]
            refs = {}
            for item in trace["observations"]:
                if item["kind"] == "prompt_reference":
                    refs[item["provider_attempt_id"]] = item["payload_sha256"]
                elif item["kind"] == "provider_call" and item.get(
                    "review_request_sha256"
                ):
                    refs[item["provider_attempt_id"]] = item["review_request_sha256"]
            capture = load(path, "pi-capture")
            order(events, capture, refs)
            if record_need:
                from .world_projection import payload
                opening, = capture["openings"]
                prompt, = [o for o in trace["observations"] if o["kind"] == "prompt_reference"
                           and o["provider_attempt_id"] == opening["provider"]]
                verify_record_menu(load(path, "request"), payload(group, prompt)["questions"])
            check(events, client, attempt, load(path, "pi-verified"), refs)
            if client in result:
                raise ValueError("Repeated client")
            result[client] = tips[key]["digest"]
    if len(result) != count:
        raise ValueError("Missing original Send")
    return result
