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
