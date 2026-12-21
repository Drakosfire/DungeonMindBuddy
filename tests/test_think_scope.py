"""Synthetic evidence only. No inference or scoring."""

import json
from hashlib import sha256
from uuid import uuid4

import pytest
from evals.think_with_me import scope


@pytest.fixture
def capture(tmp_path):
    directory = tmp_path / "case"
    directory.mkdir()
    folder = tmp_path / "artifacts/out/agent_request_evidence"
    folder.mkdir(parents=True)

    def prompt(mode, key, body):
        uid = str(uuid4())
        data = json.dumps(body).encode()
        (folder / (uid + ".json")).write_bytes(data)
        return dict(
            kind="prompt_reference",
            api_mode=mode,
            provider_attempt_id=key,
            evidence_id=uid,
            payload_sha256=sha256(data).hexdigest(),
            payload_utf8_bytes=len(data),
            sequence=len(key),
        )

    def emit(frame, work="discuss"):
        opening = prompt("decision", "j", dict(state=dict(user_utterance="Question")))
        writer = prompt(
            "responses",
            "writer",
            dict(
                input=[
                    dict(content=json.dumps(v))
                    for v in (
                        dict(requested_work="discuss", **frame),
                        {},
                        dict(
                            user_question="Question",
                            native_body_evidence=dict(excerpts=[]),
                        ),
                    )
                ]
            ),
        )
        vote = dict(
            status="observed",
            attempt=1,
            provider_attempt_id="j",
            requested_work=work,
            trace_sequence=3,
        )
        material = dict(
            item_id="unvalidated-native-retrieval-result:j",
            role="assistant",
            state="model_context",
            text=json.dumps(
                dict(answers=dict(requested_work=dict(kind="choice", selected=work)))
            ),
        )
        snapshot = dict(
            kind="context_snapshot", stage="after", sequence=3, materials=[material]
        )
        identity = dict(turn_id="server", world_id="w", conversation_id="c")
        trace = dict(
            **identity,
            capture_status="complete",
            terminal_status="completed",
            attempt=1,
            observations=[opening, snapshot, writer],
        )
        files = {
            "context-trace": dict(body=dict(attempts=[trace])),
            "request": dict(message="Question", turn_id="client"),
            "answer-http": dict(
                body=dict(
                    saved_turn=dict(
                        **identity,
                        user_text="Question",
                        client_turn_id="client",
                        status="completed",
                    )
                )
            ),
            "turn-inventory": dict(client_turn_id="client", source_starts=[]),
            "provider-calls": {"j": {}, "writer": {}},
            "opening-evidence": dict(
                turn_id="server", vote=vote, effective=dict(saved_origin=None)
            ),
        }
        return files

    def read(files):
        for k, v in files.items():
            (directory / (k + ".json")).write_text(json.dumps(v))
        return scope.observe(directory, "Question")

    return emit, read


@pytest.mark.parametrize(
    "card,pages", [(False, False), (True, False), (False, True), (True, True)]
)
def test_materials_are_independent_of_vote(capture, card, pages):
    emit, read = capture
    frame = {}
    if card:
        frame["saved_work"] = dict(kind="plan", text=scope.BODY, truncated=False)
    title = next(iter(scope.SOURCES))
    if pages:
        frame["related_authored_pages"] = dict(
            pages=[dict(title=title, markdown=scope.SOURCES[title], read_id="id")]
        )
    observed = read(emit(frame))
    assert observed["vote"] == "discuss"
    assert observed["writer_card"] is card
    assert observed["writer_pages"] == ([title] if pages else [])


@pytest.mark.parametrize(
    "fault",
    [
        "client",
        "server",
        "retry",
        "duplicate",
        "digest",
        "choice",
        "provider",
        "wrong_text",
        "truncated",
        "page",
    ],
)
def test_reject_unbound(capture, fault):
    emit, read = capture
    frame = {}
    if fault in ("wrong_text", "truncated"):
        frame["saved_work"] = dict(
            kind="plan",
            text="other" if fault == "wrong_text" else scope.BODY,
            truncated=fault == "truncated",
        )
    if fault == "page":
        frame["related_authored_pages"] = dict(
            pages=[
                dict(title=next(iter(scope.SOURCES)), markdown="other", read_id="id")
            ]
        )
    files = emit(frame)
    trace = files["context-trace"]["body"]["attempts"][0]
    if fault == "client":
        files["request"]["turn_id"] = "wrong"
    if fault == "server":
        trace["turn_id"] = "wrong"
    if fault == "retry":
        trace["attempt"] = 2
    if fault == "duplicate":
        trace["observations"].append(trace["observations"][-1])
    if fault == "digest":
        trace["observations"][-1]["payload_sha256"] = "wrong"
    if fault == "choice":
        files["opening-evidence"]["vote"]["requested_work"] = "read_source"
    if fault == "provider":
        del files["provider-calls"]["writer"]
    with pytest.raises(ValueError):
        read(files)


@pytest.mark.parametrize("fault", [None, "provider", "kind"])
def test_controller_snapshot(capture, fault):
    emit, read = capture
    files = emit({})
    snapshot = files["context-trace"]["body"]["attempts"][0]["observations"][1]
    snapshot["snapshot_kind"] = "other" if fault == "kind" else "provider_response"
    provider = "different" if fault == "provider" else "j"
    snapshot["materials"][0]["item_id"] = (
        f"unvalidated-controller-decision:{provider}:receipt"
    )
    if fault is None:
        assert read(files)["vote"] == "discuss"
    else:
        with pytest.raises(ValueError):
            read(files)
