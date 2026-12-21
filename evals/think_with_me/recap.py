"""Read-only analysis of previously verified World recap inputs."""

import json
from .reload_evidence import load, check_binding
from .world_projection import payload
from .score import messages
from .scope import materials


def match(turns, rows):
    if len(turns) != 9 or len(rows) != 18:
        raise ValueError("Incomplete recap prefix")
    for n, turn in enumerate(turns, 1):
        if (
            turn["sequence"] != n
            or turn["lifecycle_status"] != "completed"
            or turn["user_text"] != messages()[f"A{n:02}"]
            or not turn["assistant_text"].strip()
            or rows[2 * n - 2 : 2 * n]
            != [
                dict(role=role, content=turn[role + "_text"])
                for role in ("user", "assistant")
            ]
        ):
            raise ValueError(f"Changed exchange {n}")


def read(run, case):
    (d,) = run.glob("group-*/" + case)
    history = load(d, "history-after")
    turn = history["turns"][-1]
    check_binding(d, history, turn)
    (trace,) = load(d, "context-trace")["body"]["attempts"]
    (prompt,) = [
        e
        for e in trace["observations"]
        if e["kind"] == "prompt_reference" and e["api_mode"] == "responses"
    ]
    packet = payload(d.parent, prompt)
    work, _, last = [json.loads(m["content"]) for m in packet["input"]]
    if (
        prompt["model"] != packet["model"]
        or packet["model"] != "gpt-6-luna"
        or prompt["provider_attempt_id"] not in load(d, "provider-calls")
        or work["requested_work"] != "discuss"
        or turn["user_text"] != messages()[case]
        or last["user_question"] != turn["user_text"]
        or turn["lifecycle_status"] != "completed"
        or trace["turn_id"] != turn["turn_id"]
        or load(d, "reload-evidence")["hard"]
    ):
        raise ValueError("Unbound recap input")
    return history, work, last, prompt["payload_sha256"]


def audit(run):
    original, lookup, _, _ = read(run, "A04")
    final, work, last, pin = read(run, "A10")
    if (
        any(original[k] != final[k] for k in ("world_id", "active_conversation_id"))
        or len(original["turns"]) != 4
        or original["turns"][-1]["turn_id"] != final["turns"][3]["turn_id"]
        or original["turns"][-1]["assistant_text"]
        != final["turns"][3]["assistant_text"]
    ):
        raise ValueError("Lookup is not the original exchange")
    match(final["turns"][:-1], work["dialogue_reference"])
    return dict(
        writer=pin,
        prior=materials(lookup),
        recap=materials(work),
        native_excerpts=len(last["native_body_evidence"]["excerpts"]),
    )
