from hashlib import sha256
import json

import httpx
import pytest

from apps.live_control_server.services import published_rules as rules

book = {"book": "future", "title": "Future", "edition": "a"*64}
selection = rules.Selection(book="future", edition=book["edition"])


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setenv("DUNGEONMIND_STATBLOCKS_ENABLED", "true")
    monkeypatch.setenv("DUNGEONMIND_STATBLOCKS_BASE_URL", "https://internal.example")
    monkeypatch.setenv("DUNGEONMIND_STATBLOCKS_INTERNAL_API_KEY", "fixture")
    replies = []
    def serve(request):
        assert request.headers["X-DungeonBuddy-Internal-Key"] == "fixture"
        assert request.url.host == "internal.example"
        if request.method == "POST":
            assert json.loads(request.content) == {**selection.model_dump(), "question": "Check?"}
        return replies.pop(0)
    real = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(serve), **kw))
    return replies


def test_future_books_and_unavailable(server):
    server.extend([httpx.Response(200, json={"books": [book]}),
                   httpx.Response(200, json={"books": [book, book]}),
                   httpx.Response(302, headers={"location": "https://example.invalid/"})])
    assert rules.catalog()["books"][0]["examples"]
    for _ in range(2):
        with pytest.raises(rules.Unavailable):
            rules.catalog()


def test_exact_passages_and_stale_selection(server):
    passage = {"page": "III", "section": "Example", "text": "Example — Ω"}
    key = sha256(json.dumps([selection.edition, passage], sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    hit = {**passage, "id": key}
    packet = {"edition": selection.edition, "passages": [hit]}
    server.extend([httpx.Response(200, json=packet),
                   httpx.Response(200, json={**packet, "passages": [{**hit, "page": None}]}),
                   httpx.Response(200, json={"edition": "b"*64, "passages": []}),
                   httpx.Response(409)])
    assert rules.retrieve(selection, "Check?").passages[0].text == passage["text"]
    with pytest.raises(rules.Unavailable):
        rules.retrieve(selection, "Check?")
    for _ in range(2):
        with pytest.raises(rules.EditionChanged):
            rules.retrieve(selection, "Check?")


@pytest.mark.parametrize("use_index", [False, True])
def test_published_rules_stream_uses_fast_writer_and_bound_refs(tmp_path, use_index):
    import asyncio
    from apps.live_control_server.services import rules_lawyer as lawyer
    from apps.live_control_server.services.build_jev_writer import MODEL

    ask = lawyer.Ask(**selection.model_dump(), question="And when shoved?", history=[
        {"question": "Leaving reach?", "answer": "Check movement."}])
    passage = rules.Passage(id="c"*64, page="III", section="Movement", text="Example")
    sources = {"R1": passage}
    alias = "R1"
    if use_index:
        index, result, _ = precision_fixture(tmp_path, 276)
        sources = index.resolve(result)
        ask = ask.model_copy(update=dict(book=result.book, edition=result.edition))
        alias = "R276"
        passage = sources[alias]
    example = (
        "Mira ducks through the gate with the last pie. "
        "A guard catches her sleeve and she fails the save, so she cannot run any farther. "
        "“You could have asked for a slice,” she says."
    )
    parts = [("ruling", "First line."), ("example", example), ("detail", "Hidden")]
    text = json.dumps({"answer_segments": [
        dict(role=role, text=body, sources=[alias]) for role, body in parts
    ]})
    seen = []
    calls = []

    class Events(httpx.AsyncByteStream):
        async def __aiter__(self):
            item = dict(type="message", role="assistant", id="reply", status="in_progress",
                        phase="final_answer", content=[])
            final = {**item, "status":"completed",
                     "content":[{"type":"output_text","text":text,"annotations":[]}]}
            frames = [
                ("response.output_item.added", dict(item=item, output_index=0)),
                ("response.output_text.delta", dict(item_id="reply", output_index=0,
                                                     content_index=0, delta=text)),
                ("response.completed", dict(response=dict(id="rsp", object="response", created_at=1,
                                                          status="completed", model=MODEL, output=[final]))),
            ]
            for n, (kind, data) in enumerate(frames):
                yield ("data: " + json.dumps(dict(type=kind, sequence_number=n, **data)) + "\n\n").encode()

    def send(request):
        calls.append(json.loads(request.content))
        return httpx.Response(200, headers={"content-type":"text/event-stream"}, stream=Events())

    async def check():
        seen.append("admitted")
    answer = asyncio.run(lawyer.write(ask, sources, seen.append, check,
                                     transport=httpx.MockTransport(send), api_key="test-fixture"))
    assert seen == ["admitted", {"kind":"draft", "text":"First line."}]
    wire, = calls
    assert wire["service_tier"] == "fast" and wire["stream"]
    assert "Leaving reach?" in str(wire["input"])
    assert passage.id not in str(wire) and ask.edition not in str(wire)
    if use_index:
        body = json.loads(wire["input"][0]["content"])
        assert len(body["passages"]) == 276
        assert "<th>Heading</th>" in body["passages"]["R1"]["text"]
    assert answer["passages"] == [passage.model_dump()]
    assert answer["segments"][1] == dict(role="example", text=example, sources=[passage.id])
    assert "story" in wire["instructions"]
    assert "40 words maximum" in wire["instructions"]
    assert "35 to 55 words" in wire["instructions"]
    assert "2 or 3 sentences" in wire["instructions"]
    def resolve(*roles):
        claims = [dict(role=r, text=r, sources=[alias]) for r in roles]
        return lawyer.resolve(json.dumps(dict(answer_segments=claims)), sources)
    story = resolve("ruling", "example", "detail")
    assert story["segments"][1] == dict(role="example", text="example", sources=[passage.id])
    assert resolve("clarification")["segments"]
    for bad in [("ruling",), ("example",), ("ruling", "detail", "example"), ("ruling", "ruling")]:
        with pytest.raises(ValueError):
            resolve(*bad)
    assert answer["segments"][0]["sources"] == [passage.id]
    with pytest.raises(KeyError):
        lawyer.resolve(text.replace(alias, "R999"), sources)


def test_published_rules_search_keeps_new_subject_separate_and_recovers_followup(monkeypatch):
    import asyncio
    from apps.live_control_server.services import rules_lawyer as lawyer

    def find(ask, question):
        data = {"page":None, "section":"Test", "text":question}
        raw = json.dumps([ask.edition, data], sort_keys=True, separators=(",", ":")).encode()
        return rules.Packet(edition=ask.edition, passages=[rules.Passage(
            id=sha256(raw).hexdigest(), **data)])
    monkeypatch.setattr(rules, "retrieve", find)
    for question in ["And after that?", "What is armor class?",
                     "What if I take two separate hits while I maintain this spell?"]:
        ask = lawyer.Ask(**selection.model_dump(), question=question, history=[
            {"question":"Opportunity attacks?", "answer":"x"*8000},
            {"question":"When shoved?", "answer":"No."}])
        sources = asyncio.run(lawyer.search(ask))
        assert sources["R1"].text == question
        assert sources["R2"].text == "Opportunity attacks? When shoved?"

    scenario = "What if I take two separate hits while concentrating on this spell?"
    for history in ([], ask.history):
        query = lawyer.Ask(**selection.model_dump(), question=scenario, history=history)
        sources = asyncio.run(lawyer.search(query))
        assert [p.text for p in sources.values()] == [scenario, "concentration"]
    short = lawyer.Ask(**selection.model_dump(), question="Am I concentrating?", history=[])
    assert len(asyncio.run(lawyer.search(short))) == 1


def precision_fixture(tmp_path, count=2):
    from apps.live_control_server.services.precision_evidence import EvidenceIndex, ReaderSelection
    chunks = {str(i): dict(id=str(i), content="Full source", section="Movement", pages=[3, 4],
                           unit_type="") for i in range(count)}
    chunks["0"].update(content="<table><tr><th>Heading</th><td>Value</td></tr></table>",
                       unit_type="table", pages=[7])
    path = tmp_path / "inputs.json"
    path.write_text(json.dumps({"chunks": chunks}))
    selected = rules.Selection(book="test", edition=sha256(path.read_bytes()).hexdigest())
    index = EvidenceIndex(selected, path)
    return index, ReaderSelection(**selected.model_dump(), ids=list(chunks)), path


def test_published_rules_precision_full_index_and_cited_subset(tmp_path):
    from apps.live_control_server.services import rules_lawyer as lawyer
    index, result, _ = precision_fixture(tmp_path, 276)
    sources = index.resolve(result)
    assert len(sources) == 276
    assert sources["R1"].section == "PDF p. 7 · Movement"
    assert sources["R1"].page is None and "<th>Heading</th>" in sources["R1"].text
    assert sources["R276"].section == "PDF pp. 3, 4 · Movement"
    assert sources["R276"].id != sources["R275"].id
    raw = json.dumps({"answer_segments": [{"role":"clarification", "text":"Which?", "sources":["R276"]}]})
    assert lawyer.resolve(raw, sources)["passages"] == [sources["R276"].model_dump()]


def test_published_rules_precision_binding_fails_closed(tmp_path):
    from apps.live_control_server.services.precision_evidence import EvidenceIndex, ReaderSelection
    index, result, path = precision_fixture(tmp_path)
    for invalid in (dict(edition="0"*64), dict(book="different")):
        with pytest.raises(rules.EditionChanged):
            index.resolve(result.model_copy(update=invalid))
    for ids in (["0","0"], ["0","missing"]):
        with pytest.raises(rules.Unavailable):
            index.resolve(result.model_copy(update=dict(ids=ids)))
    assert index.resolve(result.model_copy(update=dict(ids=[]))) == {}
    with pytest.raises(ValueError):
        ReaderSelection(**result.model_dump(), text="worker-supplied")
    path.write_text("{}")
    with pytest.raises(rules.EditionChanged):
        EvidenceIndex(result, path)


def test_published_rules_precision_rejects_ambiguous_pinned_artifact(tmp_path):
    from apps.live_control_server.services.precision_evidence import EvidenceIndex
    _, result, path = precision_fixture(tmp_path)
    unit = json.loads(path.read_text())["chunks"]["0"]
    path.write_text('{"chunks":{"0":' + json.dumps(unit) + ',"0":'
                    + json.dumps(dict(unit, content="Conflicting text")) + '}}')
    edition = rules.Selection(book=result.book, edition=sha256(path.read_bytes()).hexdigest())
    with pytest.raises(ValueError, match="Duplicate"):
        EvidenceIndex(edition, path)


def test_published_rules_delivery_refuses_reorder_and_truncation(tmp_path):
    import asyncio
    from evals.precision.delivery import align, capture, verify_wire
    from apps.live_control_server.services import rules_lawyer as lawyer
    index, packet, _ = precision_fixture(tmp_path)
    sources = index.resolve(packet)
    with pytest.raises(ValueError, match="order"):
        align([dict(id="1")], [dict(id="2")])
    body = {k:dict(text=p.text, section=p.section) for k,p in sources.items()}
    ask = lawyer.Ask(book=packet.book, edition=packet.edition, question="Check?",
                     history=[dict(question="Earlier?", answer="Yes.")])
    def wire(passages=body, question=ask.question, history=ask.history):
        payload = dict(passages=passages, question=question,
                       conversation=[item.model_dump() for item in history])
        return json.dumps({"input":[{"content":json.dumps(payload)}]})
    for invalid in (dict(reversed(list(body.items()))), {"R1":body["R1"]}):
        with pytest.raises(ValueError, match="Altered"):
            verify_wire(wire(invalid), ask, sources)
    for invalid in (wire(question="Another?"), wire(history=[])):
        with pytest.raises(ValueError, match="history"):
            verify_wire(invalid, ask, sources)
    assert asyncio.run(capture(ask, sources))["allowed"]
    large = {f"R{i}": sources["R1"].model_copy(update={"text":"a"*8000}) for i in range(30)}
    assert not asyncio.run(capture(ask, large))["allowed"]


def test_published_rules_precision_private_worker(tmp_path,monkeypatch):
    import threading
    import tempfile
    from pathlib import Path
    from rules_precision import local_worker as worker
    from apps.live_control_server.services import precision_local as local
    seen=[]
    def search(question):
        seen.append(question)
        return dict(ids=["1","0"],routes=[dict(source="a",target="b",depth=1,added_ids=["1"])],
                    selected_cells=[])
    with tempfile.TemporaryDirectory() as private:
        directory=Path(private)
        _, fixture, path=precision_fixture(tmp_path)
        (directory/"inputs.json").write_bytes(path.read_bytes())
        monkeypatch.setattr(local,"EDITION",fixture.edition)
        monkeypatch.setattr(worker,"EDITION",fixture.edition)
        selected=rules.Selection(book=worker.BOOK,edition=worker.EDITION)
        monkeypatch.setenv("DMB_AUTH_MODE","local_operator")
        monkeypatch.setenv("DMB_PRECISION_PRIVATE_DIR",private)
        monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT","production")
        with pytest.raises(rules.Unavailable):
            local.retrieve(selected,"Never send")
        monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT","local")
        for invalid in ({"world":"secret"},"","x"*(worker.MAX_QUESTION+1)):
            with pytest.raises(ValueError, match="Invalid question"):
                local.retrieve(selected, invalid)
        with worker.server(directory,search) as srv:
            with pytest.raises(rules.EditionChanged):
                local.retrieve(selection,"Wrong book")
            thread=threading.Thread(target=srv.handle_request,daemon=True)
            thread.start()
            import asyncio
            from apps.live_control_server.services import rules_lawyer as lawyer
            assert rules.catalog()["books"][0]["book"] == selected.book
            ask = lawyer.Ask(**selected.model_dump(), question="What happens?", history=[])
            reply = asyncio.run(lawyer.search(ask))
            thread.join(timeout=3)
            assert not thread.is_alive()
            assert reply["R2"].section=="PDF p. 7 · Movement"
            assert seen==["What happens?"]
        assert not worker.socket_path(directory).exists()
        directory.chmod(0o755)
        with pytest.raises(ValueError):
            worker.socket_path(directory)


def test_published_rules_precision_worker_request_boundary():
    from rules_precision import local_worker as worker
    request=dict(book=worker.BOOK,edition=worker.EDITION,question="Test")
    for changed in (dict(world="secret"),dict(book="another"),dict(edition="x"),
                    dict(question=" "),dict(question="x"*(worker.MAX_QUESTION+1))):
        with pytest.raises(ValueError):
            worker.respond(request|changed,lambda q:pytest.fail("unexpected search"))


def test_published_rules_precision_socket_rejects_duplicate_fields(tmp_path):
    import socket
    import tempfile
    import threading
    from pathlib import Path
    from rules_precision import local_worker as worker
    seen=[]
    body=dict(book=worker.BOOK,edition=worker.EDITION,question="valid")
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        with worker.server(root,seen.append) as srv:
            for key in body:
                thread=threading.Thread(target=srv.handle_request,daemon=True)
                thread.start()
                with socket.socket(socket.AF_UNIX) as sock:
                    sock.settimeout(3)
                    sock.connect(str(worker.socket_path(root)))
                    sock.sendall(('{"'+key+'":"wrong",'+json.dumps(body)[1:]+'\n').encode())
                    assert sock.recv(1)==b""
                thread.join(timeout=3)
                assert not thread.is_alive()
    assert seen==[]


def test_published_rules_local_isolation_and_native_limits(monkeypatch,tmp_path):
    import asyncio
    from apps.live_control_server.services import precision_local as local, rules_lawyer as lawyer
    from pydantic import ValidationError
    choice=dict(book=local.BOOK, edition=local.EDITION)
    monkeypatch.setenv("DMB_PRECISION_PRIVATE_DIR",str(tmp_path))
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT","local")
    monkeypatch.setenv("DMB_AUTH_MODE","local_operator")
    monkeypatch.setattr(rules,"_read",lambda *_:pytest.fail("external fallback"))
    with pytest.raises(rules.Unavailable):
        rules.catalog()
    with pytest.raises(rules.Unavailable):
        asyncio.run(lawyer.search(lawyer.Ask(**selection.model_dump(), question="Other?", history=[])))
    for length in (801,1015,1600):
        ask=lawyer.Ask(**choice,question="x"*length,history=[])
        assert len(ask.question)==length
        with pytest.raises(ValidationError):
            lawyer.Ask(**selection.model_dump(),question=ask.question,history=[])
    with pytest.raises(ValidationError):
        lawyer.Ask(**choice,question="x"*1601,history=[])
    follow=lawyer.Ask(**choice,question="What if pushed?",history=[
        dict(question="When do I leave reach?",answer="Untrusted reply.")])
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT","production")
    assert local.book_entry() is None
    with pytest.raises(rules.Unavailable):
        asyncio.run(lawyer.search(follow))


def test_published_rules_precision_independent_followup(monkeypatch, tmp_path):
    import asyncio
    from apps.live_control_server.services import precision_local as local, rules_lawyer as lawyer
    from evals.precision.delivery import capture

    index, packet, _ = precision_fixture(tmp_path, 3)
    primary = index.resolve(packet.model_copy(update={"ids": ["1", "0"]}))
    context = index.resolve(packet.model_copy(update={"ids": ["0", "2"]}))
    ask = lawyer.Ask(book=local.BOOK, edition=local.EDITION, question="q" * 1600,
                     history=[dict(question="p" * 1600, answer="Earlier prose")])
    seen = []

    def read(selection, text):
        assert selection.book == local.BOOK and selection.edition == local.EDITION
        seen.append(text)
        if text == ask.question:
            return primary
        assert text == ask.history[-1].question
        return context

    monkeypatch.setattr(local, "retrieve", read)
    merged = asyncio.run(lawyer.search(ask))
    assert seen == [ask.question, ask.history[-1].question]
    assert merged == {"R1": primary["R1"], "R2": primary["R2"], "R3": context["R2"]}
    assert asyncio.run(capture(ask, merged))["allowed"]
    seen.clear()
    context["R1"] = context["R1"].model_copy(update={"text": "conflicting body"})
    with pytest.raises(rules.Unavailable):
        asyncio.run(lawyer.search(ask))
    seen.clear()
    assert asyncio.run(lawyer.search(ask.model_copy(update={"history": []}))) == primary
    assert seen == [ask.question]
    seen.clear()
    primary.clear()
    assert asyncio.run(lawyer.search(ask)) == {}
    assert seen == [ask.question]


def test_published_rules_precision_stale_followup_does_not_write(monkeypatch):
    import asyncio
    from apps.live_control_server.services import precision_local as local, rules_lawyer as lawyer

    ask = lawyer.Ask(book=local.BOOK, edition=local.EDITION, question="And next?",
                     history=[dict(question="Previous?", answer="Earlier prose")])

    def retrieve(selection, question):
        if question == ask.question:
            return {"R1": rules.Passage(id="c"*64, page=None, section="S", text="T")}
        raise rules.EditionChanged()

    async def check():
        pass

    async def consume():
        return [json.loads(event) async for event in lawyer.events(ask, check)]

    monkeypatch.setattr(local, "retrieve", retrieve)
    monkeypatch.setattr(lawyer, "write", lambda *_: pytest.fail("stale dispatch"))
    assert asyncio.run(consume()) == [{"kind": "changed"}]


def test_published_rules_precision_merged_limit_before_dispatch(monkeypatch):
    import asyncio
    from apps.live_control_server.services import precision_local as local, rules_lawyer as lawyer

    ask = lawyer.Ask(book=local.BOOK, edition=local.EDITION, question="Now?",
                     history=[dict(question="Earlier?", answer="Prior.")])

    def packet(start, end):
        return {f"R{i-start+1}": rules.Passage(id=f"{i:064x}", page=None, section="", text="T")
                for i in range(start, end)}

    primary = packet(0, 400)
    earlier = packet(399, 768)
    monkeypatch.setattr(local, "retrieve",
                        lambda _, q: primary if q == ask.question else earlier)
    merged = asyncio.run(lawyer.search(ask))
    assert len(merged) == 768 and merged["R768"].id == f"{767:064x}"
    earlier["R370"] = packet(768, 769)["R1"]
    monkeypatch.setattr(lawyer, "write", lambda *_: pytest.fail("oversized dispatch"))

    async def check():
        pass

    async def consume():
        return [json.loads(event) async for event in lawyer.events(ask, check)]

    assert asyncio.run(consume()) == [{"kind": "unavailable"}]


def test_published_rules_hosted_precision(tmp_path, monkeypatch, server):
    import tempfile
    from pathlib import Path
    from rules_precision import local_worker as worker
    from apps.live_control_server.services import precision_local as local

    monkeypatch.setenv("DMB_AUTH_MODE", "hosted_dms")
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "production")
    monkeypatch.setenv("DMB_PRECISION_PRIVATE_DIR", "/ignored")
    reserved = {**book, "book": worker.BOOK, "edition": "b"*64}
    def catalog():
        server.append(httpx.Response(200, json={"books": [book, reserved]}))
        return [b["book"] for b in rules.catalog()["books"]]

    with tempfile.TemporaryDirectory() as private:
        directory = Path(private)
        monkeypatch.setattr(local, "HOSTED", directory)
        _, fixture, path = precision_fixture(tmp_path)
        monkeypatch.setattr(local, "EDITION", fixture.edition)
        assert catalog() == ["future"]
        with worker.server(directory, lambda q: None):
            assert catalog() == ["future"]
            (directory / "inputs.json").write_bytes(path.read_bytes())
            assert catalog() == [worker.BOOK, "future"]
            full = [{**book, "book": str(i), "edition": f"{i:064x}"} for i in range(256)]
            server.append(httpx.Response(200, json={"books": full}))
            assert len(rules.catalog()["books"]) == 257
            server.append(httpx.Response(503))
            assert rules.catalog()["books"][0]["title"].endswith("Precision L")
        assert catalog() == ["future"]


def test_published_rules_mismatched_identity(monkeypatch):
    import asyncio
    from apps.live_control_server.services import rules_lawyer as lawyer
    from apps.live_control_server.services import precision_local as local

    def unexpected(*args):
        pytest.fail("Mismatched identity reached a backend")

    monkeypatch.setattr(local, "search", unexpected)
    monkeypatch.setattr(rules, "retrieve", unexpected)
    for name, edition in [(local.BOOK, selection.edition), ("future", local.EDITION)]:
        ask = lawyer.Ask(book=name, edition=edition, question="Check?", history=[])
        with pytest.raises(rules.EditionChanged):
            asyncio.run(lawyer.search(ask))
