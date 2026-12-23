"""Replay the interrupted prefix only after delivery_rows verifies the group."""

from . import journey, pi_pair, veto_projection, world_projection
from .reload_evidence import load


def replay_failure(path, step, options):
    history = load(path, "history-after")
    turn = history["turns"][-1]
    request = load(path, "request")
    fixture = load(path.parent, "fixture")
    origin = journey.Journey(fixture["record"], fixture["steps"])
    origin.step = step
    origin.validate(request, load(path, "history-before"), step["message"], b"return=saved-turn")
    if (
        turn["lifecycle_status"] != "interrupted"
        or turn["assistant_text"] is not None
        or turn != load(path, "reload-evidence")["saved"]
        or any((path / f"{name}.json").exists() for name in (
            "original-outcome", "reloaded-world", "world-capture", "session-sources"
        ))
    ):
        raise ValueError("Contradictory interrupted answer")

    identity = pi_pair.replay(path, "candidate", request, turn, pi_options=options)
    (attempt,) = load(path, "context-trace")["body"]["attempts"]
    observations = attempt["observations"]
    prompts = [e for e in observations if e["kind"] == "prompt_reference"]
    vote = veto_projection.attach(
        "candidate", step["message"], path.parent,
        world_projection.workflow.first_requested_work([attempt]),
        [attempt], prompts, single_loop=True,
    )
    expected = dict(
        arm="candidate", turn_id=turn["turn_id"],
        loop=world_projection.loop_evidence(identity, "interrupted"),
        evidence_reviews=world_projection.review_evidence(
            observations, identity, registered_reads=True,
            interrupted=True, max_reviews=options["max_reviews"],
        ),
        **world_projection.partial(path.parent, vote, prompts, single_loop=True),
    )
    if (
        vote["status"] != "observed"
        or identity["scheduler"] != options["expected_scheduler"]
        or vote.get("provider_attempt_id") != identity["opening_provider_attempt_id"]
        or expected != load(path, "opening-evidence")
    ):
        raise ValueError("Changed interrupted opening")
    # No completed outcome, delivery timings or account exist for this Send.
    (row,) = load(path, "attempt-rows")
    return dict(request=request, saved=dict(row, user_text=turn["user_text"], assistant_text=None))
