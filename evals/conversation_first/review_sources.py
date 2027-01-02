"""Optional evidence supplement for the frozen local conversation readers."""

import json

from evals.think_with_me import supplemental_run, supplemental_worlds, world_projection
from evals.think_with_me.full_replay import check_turn, require
from evals.think_with_me.reload_evidence import load


def _supplement(frame, step, fixtures):
    # Only expose known fixture material missing from the original packet.
    # Never forward the provider envelope, identifiers or arbitrary excerpts.
    facts = {}
    work = frame.get("saved_work")
    variant = step["variant"]
    if work is not None and work != {"status": "unavailable"}:
        if step["page"] == "Build":
            title, text = supplemental_worlds.build_page(variant)
            expected = ("build", title, text)
        elif variant == "memory" and step["page"] == "Adventure Prep":
            expected = ("plan", "Saved Adventure", "Travel.")
        elif variant in fixtures and step["page"] in ("Adventure Prep", "Adventure Run"):
            kind, title = ("plan", "Saved Adventure") if step["page"] == "Adventure Prep" else ("run", "Lantern")
            expected = (kind, title, fixtures[variant]["laterPlan"])
        else:
            raise ValueError("Unexpected saved work in review")
        allowed = [expected]
        if expected[0] == "plan":
            # Archived frames predate the selected scene label.
            scene = "Ferry" if variant == "memory" else "Lantern"
            allowed.append(("plan", f"Saved Adventure · selected scene only · {scene}", expected[2]))
        require(
            (work.get("kind"), work.get("title"), work.get("text", "").strip()) in allowed
            and work["truncated"] is False,
            "Unexpected saved work in review",
        )
        facts["saved_work"] = dict(kind=work["kind"], title=work["title"], text=work["text"])

    if variant in ("bridge", "memory"):
        title = "Market" if variant == "bridge" else "Ferry"
        for row in frame.get("completed_sessions", {}).get("records", []):
            for passage in row["passages"]:
                if passage["kind"] != "original_plan":
                    continue
                require(
                    row["title"] == title and row["kind"] == "plan"
                    and row["truncated"] is False
                    and passage["text"] == supplemental_worlds.plan_markdown(title, "Travel."),
                    "Unexpected session plan in review",
                )
                facts["original_plan"] = dict(title=title, text="Travel.")
    return facts


def supplements(run, rows):
    """Bind the final writer to the scheduled original Send before either reading."""
    if run is None:
        return [{} for _ in rows]
    groups, fixtures = supplemental_worlds.schedule("node")
    index = {
        step["key"]: (run / f"group-{i:02}", steps, step)
        for i, steps in enumerate(groups.values())
        for step in steps
    }
    packets = []
    for row in rows:
        directory, steps, step = index[row["key"]]
        fixture = load(directory, "fixture")
        require(
            fixture["steps"] == steps and row.get("id", step["id"]) == step["id"],
            "Changed review schedule",
        )
        path = directory / step["id"]
        _, saved, request, trace = check_turn(path, "candidate", supplemental_run.OPTIONS)
        require(
            row["title"] == step["group"]
            and row["prompt"] == step["message"] == request["message"] == saved["user_text"]
            and row["answer"] == saved["assistant_text"]
            and saved["world_id"] == fixture["record"]["world"]
            and request["client_thread_id"] == saved["client_turn_id"],
            "Different review turn",
        )
        # check_turn recomputes the Pi summary and verifies the ordered writer IDs.
        writer = load(path, "pi-verified")["writer_provider_attempt_ids"][-1]
        ref, = [item for item in trace["observations"] if item["kind"] == "prompt_reference"
                and item["provider_attempt_id"] == writer]
        body = world_projection.payload(directory, ref)
        frame = json.loads(body["input"][0]["content"])
        packets.append(dict(
            writer_sources_v1=_supplement(frame, step, fixtures),
            source_scope="Supplement only. Saved work and plans cannot establish what happened in play.",
        ))
    return packets
