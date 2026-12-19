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


def test_published_rules_stream_uses_fast_writer_and_bound_refs():
    import asyncio
    from apps.live_control_server.services import rules_lawyer as lawyer
    from apps.live_control_server.services.build_jev_writer import MODEL

    ask = lawyer.Ask(**selection.model_dump(), question="And when shoved?", history=[
        {"question": "Leaving reach?", "answer": "Check movement."}])
    passage = rules.Passage(id="c"*64, page="III", section="Movement", text="Example")
    sources = {"R1": passage}
    text = json.dumps({"answer_segments": [{"text": "First line.", "sources": ["R1"]}]})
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
    assert passage.id not in str(wire) and selection.edition not in str(wire)
    assert answer["passages"] == [passage.model_dump()]
    assert answer["segments"][0]["sources"] == [passage.id]
    with pytest.raises(KeyError):
        lawyer.resolve(text.replace("R1", "R2"), sources)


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
