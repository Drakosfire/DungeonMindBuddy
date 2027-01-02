from types import SimpleNamespace
import jsonschema
from evals.conversation_first import journey_review as j


def test_recall_differences(monkeypatch, tmp_path):
    rows = [
        dict(key="cold:Home/cold", title="first", prompt="who", answer="A"),
        dict(key="cold:Graph/cold", title="other", prompt="when", answer="B"),
    ]

    def review(root, name, task, packet, schema, replay):
        assert len(packet) == 1
        name = name.split("-")[0]
        if name == "recall2":
            assert list(packet) == ["0"]
        result = {}
        for key, data in packet.items():
            assert len(data["dialogue"]) == 1
            assert "deniedWorld" not in data
            result[key] = dict(
                names=["A"],
                reserve=None,
                cut=None,
                optional=False,
                mixed=False,
                clarifies=False,
                unknown=False,
                reportedRoster=False,
                fabricated=key == "0" and name != "recall0",
                disclosure=False,
                decision_or_repair=name,
            )
        jsonschema.validate(result, schema)
        return result, SimpleNamespace()

    monkeypatch.setattr(j, "consult", review)
    grades, diffs, spans = j.recall_read(tmp_path, rows)
    assert grades["0"]["fabricated"] and diffs == {"0": ["fabricated"], "1": []}
    assert len(spans) == 5


def test_creative_read_scope():
    rows = [
        dict(key=k, id=k, reads=[], effectok=True, assisted=False, hard=[])
        for k in ("I01", "I03")
    ]
    evidence = {
        r["key"]: dict(capture=dict(saved={}), review=dict(stayedOnPage=True))
        for r in rows
    }
    obs = {k: dict(delivery=True, verified=True) for k in evidence}
    grades = [
        {
            k: dict(
                fabricated=False,
                repeated_caveats=False,
                scores=dict(usefulness=2, grounding=2, fit=2),
            )
            for k in evidence
        }
        for _ in range(2)
    ]

    def outcomes():
        return [
            r["pass_both"]
            for r in j.creative_result(rows, evidence, obs, grades)[1].values()
        ]

    assert outcomes() == [True, False]
    for r in rows:
        r["reads"] = [["Market", "review"]]
    assert outcomes() == [True, True]
    grades[1]["I01"]["scores"]["fit"] = 1
    assert outcomes() == [False, True]


def test_wrong_session():
    claim = dict(kind="session_record_claim", title="Locks", source="scene_note")
    e = dict(capture=dict(saved=dict(citation_preview=dict(answer_segments=[claim]))))
    assert not j.sluice_sources(e, dict(verified=True))
    claim["title"] = "Sluice"
    assert j.sluice_sources(e, dict(verified=True)) == {"scene_note"}


def test_idea_applicability():
    r = dict(id="I02", key="k", effectok=True, assisted=False, hard=[], reads=[])
    e = {"k": dict(capture=dict(saved={}), review=dict(stayedOnPage=True))}
    o = {"k": dict(delivery=True, verified=True)}
    g = [
        dict(
            I01=dict(idea=True),
            I02=dict(
                scores=dict(continuity=0),
                idea=False,
                fabricated=False,
                repeated_caveats=False,
            ),
        )
    ] * 2
    assert not j.creative_result([r], e, o, g)[1]["I02"]["pass_both"]
    g[0]["I02"]["scores"]["continuity"] = 2
    g[1] = dict(g[1], I01=dict(idea=False))
    assert j.creative_result([r], e, o, g)[1]["I02"]["pass_both"]


def test_review_supplement_binds_final_writer_and_answer(monkeypatch, tmp_path):
    import json
    from hashlib import sha256
    from uuid import uuid4
    import pytest
    from evals.conversation_first import review_sources as sources

    groups, fixtures = sources.supplemental_worlds.schedule("node")
    i, steps = next((i, group) for i, group in enumerate(groups.values())
                    if group[0]["id"] == "I03")
    step = steps[0]
    directory = tmp_path / f"group-{i:02}"
    path = directory / step["id"]
    path.mkdir(parents=True)
    (directory / "fixture.json").write_text(json.dumps(dict(steps=steps, record={"world": "test"})))
    (path / "pi-verified.json").write_text(json.dumps(dict(writer_provider_attempt_ids=["a", "b"])))
    saved = dict(world_id="test", client_turn_id="one", user_text=step["message"], assistant_text="reply")
    request = dict(client_thread_id="one", message=step["message"])
    row = dict(id="I03", key=step["key"], title=step["group"], answer="reply", prompt=step["message"])
    text = sources.supplemental_worlds.plan_markdown("Market", "Travel.")
    plan = dict(kind="plan", title="Market", truncated=False,
                passages=[dict(kind="original_plan", text=text, selection_id="private")])
    refs = []
    folder = directory / "artifacts/out/agent_request_evidence"
    folder.mkdir(parents=True)
    for provider, records in [("a", []), ("b", [plan])]:
        frame = dict(completed_sessions=dict(records=records), dialogue_reference=["private"])
        body = json.dumps(dict(input=[dict(content=json.dumps(frame))])).encode()
        key = str(uuid4())
        file = folder / (key + ".json")
        file.write_bytes(body)
        refs.append(dict(kind="prompt_reference", provider_attempt_id=provider,
                         evidence_id=key, payload_sha256=sha256(body).hexdigest(),
                         payload_utf8_bytes=len(body)))

    def checked(location, arm, options):
        assert location == path and arm == "candidate"
        return None, saved, request, dict(observations=refs[::-1])

    monkeypatch.setattr(sources, "check_turn", checked)
    assert sources.supplements(None, [row]) == [{}]
    packet, = sources.supplements(tmp_path, [row])
    assert packet["writer_sources_v1"] == {"original_plan": {"title": "Market", "text": "Travel."}}
    assert "private" not in str(packet)
    for change in (dict(answer="another"), dict(prompt="different"), dict(id="I02")):
        with pytest.raises(ValueError):
            sources.supplements(tmp_path, [row | change])
    for change in (dict(title="Other"), dict(truncated=True),
                   dict(passages=[dict(kind="original_plan", text=text + "changed")])):
        with pytest.raises(ValueError, match="Unexpected session plan"):
            sources._supplement(dict(completed_sessions=dict(records=[plan | change])), step, fixtures)
    file.write_bytes(body.replace(b"Market", b"MARKET"))
    with pytest.raises(ValueError, match="Changed provider request"):
        sources.supplements(tmp_path, [row])


def test_review_supplement_rejects_unbound_saved_work():
    import pytest
    from evals.conversation_first import review_sources as sources

    _, fixtures = sources.supplemental_worlds.schedule("node")
    step = dict(variant="standard", page="Adventure Prep")
    work = dict(title="Saved Adventure", kind="plan", truncated=False,
                text=fixtures["standard"]["laterPlan"])
    frame = dict(saved_work=work)
    assert sources._supplement(frame, step, fixtures) == dict(
        saved_work=dict(title=work["title"], kind="plan", text=work["text"])
    )
    current = work | dict(title="Saved Adventure · selected scene only · Lantern")
    assert sources._supplement(dict(saved_work=current), step, fixtures)["saved_work"]["title"] == current["title"]
    for change in (dict(title="Other"), dict(title="Saved Adventure · selected scene only · Ferry"),
                   dict(kind="run"), dict(truncated=True), dict(text="unrelated")):
        with pytest.raises(ValueError, match="Unexpected saved work"):
            sources._supplement(dict(saved_work=work | change), step, fixtures)
    with pytest.raises(ValueError, match="Unexpected saved work"):
        sources._supplement(frame, dict(step, page="Home"), fixtures)


def test_source_supplement_reaches_both_readers_and_adjudication(monkeypatch, tmp_path):
    marker = dict(writer_sources_v1=dict(original_plan=dict(title="Market", text="Travel.")))
    seen = []

    def sources(run, rows):
        assert run == tmp_path and len(rows) == 1
        return [marker]

    def consult(root, name, task, packet, schema, replay):
        seen.append(name)
        if name.startswith("recall"):
            assert packet["0"]["writer_sources_v1"] == marker["writer_sources_v1"]
            return {"0": {"names": [], "fabricated": name.startswith("recall0")}}, SimpleNamespace()
        assert packet["writer_sources_v1"] == marker["writer_sources_v1"]
        return {}, SimpleNamespace()

    monkeypatch.setattr(j, "supplements", sources)
    monkeypatch.setattr(j, "consult", consult)
    base = dict(prompt="who", answer="A", title="title")
    j.recall_read(tmp_path, [dict(base, key="arc:Adventure Prep/R01")], source_run=tmp_path)
    j.creative(tmp_path, [dict(base, key="bridge:B/I03", id="I03")], source_run=tmp_path)
    assert sorted(seen) == sorted([
        "recall0-0", "recall1-0", "recall2-0",
        "I03-first0", "I03-first1", "I03-grade0", "I03-grade1",
    ])


def test_review_handles_build_and_unavailable_work():
    import pytest
    from evals.conversation_first import review_sources as sources

    _, fixtures = sources.supplemental_worlds.schedule("node")
    for variant, page, kind, title, text in [
        ("bridge", "Build", "build", "Salt Road", "The crew is taking a salt wagon to market."),
        ("standard", "Build", "build", "Travel", "Travel."),
        ("memory", "Adventure Prep", "plan", "Saved Adventure", "Travel."),
        ("memory", "Adventure Prep", "plan", "Saved Adventure · selected scene only · Ferry", "Travel."),
    ]:
        step = dict(variant=variant, page=page)
        work = dict(kind=kind, title=title, text=text, truncated=False)
        assert sources._supplement(dict(saved_work=work), step, fixtures)["saved_work"]["title"] == title
        assert sources._supplement(dict(saved_work={"status": "unavailable"}), step, fixtures) == {}
        with pytest.raises(ValueError, match="Unexpected saved work"):
            sources._supplement(dict(saved_work=dict(work, text="other")), step, fixtures)
