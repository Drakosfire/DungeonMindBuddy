from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from apps.live_control_server.integrations.dungeonmind import native_world_source_admission
from apps.live_control_server.routes import agent
from dungeonmind.application.vnext.native_source_admission import build_native_pdf_source_records


def test_pdf_upload_and_reopen_use_verified_world(monkeypatch, application_state_dsn):
    from dungeonmind.application.vnext import native_source_admission

    records = {}
    reads = []
    validations = []

    def validate(body):
        validations.append(body)
        if body != b"%PDF-1.7\n":
            raise ValueError("Invalid structure")

    monkeypatch.setattr(native_source_admission, "validate_native_pdf_body", validate)

    class Repository:
        def get_head(self, space):
            return object()

        def retain_native_pdf_source(self, command, body):
            artifact, revision = build_native_pdf_source_records(command, body)
            validate(body)
            records[command.space_id, revision.source_revision_id] = (artifact, revision, 1, body)
            return revision

        def list_public_native_pdf_revisions(self, space, *, after_revision_id):
            return [record[1] for (owning_space, revision), record in records.items()
                    if owning_space == space and revision > after_revision_id]

        def get_native_pdf_source(self, space, revision):
            reads.append((space, revision))
            return records.get((space, revision))

        def withdraw_native_source(self, *, space_id, source_artifact_id, source_revision_id):
            record = records[space_id, source_revision_id]
            assert record[0].source_artifact_id == source_artifact_id
            del records[space_id, source_revision_id]

    def authorize(request):
        if request.headers.get("authorization") != "Bearer fixture":
            raise HTTPException(status_code=401)

    monkeypatch.setattr(agent, "enforce_native_graph_gm", authorize)
    from apps.live_control_server.services import hosted_native_graph_access
    monkeypatch.setattr(hosted_native_graph_access, "require_build_pdf_access", lambda request, *args, **kwargs: authorize(request))
    monkeypatch.setattr(agent, "_verified_world_id", lambda world_id: world_id)
    monkeypatch.setattr(native_world_source_admission, "_repository", Repository)
    monkeypatch.setattr(
        native_world_source_admission, "_source_world_binding",
        lambda _root, world: SimpleNamespace(native_world_id=f"space:{world}"),
    )
    app = FastAPI()
    app.include_router(agent.router)
    path = "/agent/worlds/world-a/build-pdf-sources"
    upload = path + "?admission_id=00000000-0000-4000-8000-000000000001"
    body = b"%PDF-1.7\n"
    auth = {"Authorization": "Bearer fixture"}
    with TestClient(app) as client:
        assert client.post(upload, content=body).status_code == 401
        rejected = client.post(upload, content=body + b"invalid", headers={
            **auth, "Content-Type": "application/pdf", "X-Pdf-Created-At": "2026-11-11T00:00:00Z",
        })
        assert rejected.status_code == 422
        assert records == {}
        admitted = client.post(upload, content=body, headers={
            **auth, "Content-Type": "application/pdf", "X-Pdf-Created-At": "2026-11-11T00:00:00Z",
        })
        assert admitted.status_code == 200, admitted.text
        assert validations == [body + b"invalid", body]
        assert client.get(path).status_code == 401
        listed = client.get(path, headers=auth).json()
        assert listed["next"] is None
        assert listed["documents"] == [admitted.json() | {"created_at": "2026-11-11T00:00:00+00:00"}]
        assert client.get(path.replace("world-a", "world-b"), headers=auth).json()["documents"] == []
        locator = admitted.json() | {"page": 1, "left": 0, "top": 0, "right": 1, "bottom": 1}
        assert client.post(path + "/open", json=locator).status_code == 401
        assert client.post(path.replace("world-a", "world-b") + "/open", json=locator,
                           headers=auth).status_code == 404
        opened = client.post(path + "/open", json=locator, headers=auth)
        assert opened.status_code == 200, opened.text
        assert opened.content == body
        assert opened.headers["cache-control"] == "no-store"

        document = {"document_revision_id": locator["source_revision_id"]}
        reads.clear()
        assert client.post(path + "/open", json=document).status_code == 401
        assert not reads
        direct = client.post(path + "/open", json=document, headers=auth)
        key = ("space:world-a", locator["source_revision_id"])
        assert reads == [key]
        assert direct.content == body
        assert direct.headers["x-pdf-sha256"] == locator["content_sha256"]
        assert direct.headers["x-pdf-created-at"] == listed["documents"][0]["created_at"]
        assert direct.headers["cache-control"] == "no-store"
        assert client.post(path.replace("world-a", "world-b") + "/open", json=document, headers=auth).status_code == 404
        for shortcut, expected in (
            (locator | {"right": 0.5}, 200),
            (locator | {"page": 2}, 422),
            (locator | {"source_revision_id": "other"}, 422),
            (locator | {"page": 2, "content_sha256": "0"*64}, 200),
        ):
            reads.clear()
            result = client.post(path + "/open", json=document | {"shortcut": shortcut}, headers=auth)
            assert result.status_code == expected
            assert reads == [key]
        for suffix in ("/open?render=true", "/region:validate"):
            assert client.post(path + suffix, json=document, headers=auth).status_code == 422
        for invalid in ({"document_revision_id": None}, document | {"page": 1}, locator | {"content_sha256": "0"*64}):
            assert client.post(path + "/open", json=invalid, headers=auth).status_code == 422
        artifact, revision, pages, raw = records[key]
        records[key] = (artifact, revision, pages, raw + b"corrupt")
        assert client.post(path + "/open", json=document, headers=auth).status_code == 422
        records[key] = (artifact.model_copy(update={"status": "retracted"}), revision, pages, raw)
        assert client.post(path + "/open", json=document, headers=auth).status_code == 404
        restricted = artifact.model_copy(update={"visibility": SimpleNamespace(kind="labels_any")})
        records[key] = (restricted, revision, pages, raw)
        assert client.post(path + "/open", json=document, headers=auth).status_code == 404
        records[key] = (artifact, revision, pages, raw)

        from apps.live_control_server.services import build_pdf_region_render

        calls = []

        def render_region(pdf, region):
            calls.append((pdf, region.page))
            return b"fixture PNG"

        monkeypatch.setattr(build_pdf_region_render, "render_region", render_region)
        render_path = path + "/open?render=true"
        assert client.post(render_path, json=locator).status_code == 401
        assert client.post(render_path.replace("world-a", "world-b"), json=locator,
                           headers=auth).status_code == 404
        assert client.post(render_path, json=locator | {"page": 2},
                           headers=auth).status_code == 422
        assert calls == []
        rendered = client.post(render_path, json=locator, headers=auth)
        assert rendered.status_code == 200, rendered.text
        assert rendered.headers["content-type"] == "image/png"
        assert rendered.headers["cache-control"] == "no-store"
        assert rendered.content == b"fixture PNG"
        assert calls == [(body, 1)]

        # A new binding version can still point at the same native space.
        for endpoint, payload in ((path, None), (path + "/open", document), (render_path, locator)):
            bindings = iter(SimpleNamespace(native_world_id="space:world-a", binding_version=n) for n in (1, 2))
            with monkeypatch.context() as changed:
                changed.setattr(native_world_source_admission, "_source_world_binding", lambda *_: next(bindings))
                result = (client.get(endpoint, headers=auth) if payload is None else
                          client.post(endpoint, json=payload, headers=auth))
            assert result.status_code == 409
            assert "documents" not in result.json()
            assert "x-pdf-sha256" not in result.headers
            assert body not in result.content and b"fixture PNG" not in result.content

        def read_crop(crop):
            assert crop == b"fixture PNG"
            return {"text": "Armor Class 16"}

        monkeypatch.setattr(agent, "read_crop_png", read_crop)
        calls.clear()
        ocr_path = path + "/ocr"
        assert client.post(ocr_path, json=locator).status_code == 401
        assert client.post(ocr_path.replace("world-a", "world-b"), json=locator,
                           headers=auth).status_code == 404
        assert client.post(ocr_path, json=locator | {"page": 2},
                           headers=auth).status_code == 422
        assert calls == []
        transcription = client.post(ocr_path, json=locator, headers=auth)
        assert transcription.status_code == 200, transcription.text
        assert transcription.json() == {"text": "Armor Class 16"}
        assert calls == [(body, 1)]

        from apps.live_control_server.services import build_pdf_capture_review

        async def review_capture(png, instruction):
            assert png == b"fixture PNG"
            assert instruction == "Extract only AC."
            return "Armor Class 16"

        monkeypatch.setattr(build_pdf_capture_review, "review_capture", review_capture)
        calls.clear()
        review_path = path + "/review"
        payload = {"region": locator, "instruction": "Extract only AC."}
        assert client.post(review_path, json=payload).status_code == 401
        assert client.post(review_path.replace("world-a", "world-b"), json=payload,
                           headers=auth).status_code == 404
        assert calls == []
        review = client.post(review_path, json=payload | {"trace": True}, headers=auth)
        assert review.status_code == 200, review.text
        assert review.headers["cache-control"] == "no-store"
        assert review.json()["trace"]["result"]["region"] == review.json()["region"]
        assert review.json()["text"] == "Armor Class 16"
        assert all(review.json()["region"][key] == value for key, value in locator.items())
        assert calls == [(body, 1)]

        from generationengine.failures import FailureCode
        from generationengine.providers.errors import ProviderError

        async def failed_review(_png, _instruction):
            raise ProviderError.from_code(
                FailureCode.CONFIGURATION_UNAVAILABLE,
                "provider configuration unavailable",
            )

        monkeypatch.setattr(build_pdf_capture_review, "review_capture", failed_review)
        diagnostic = client.post(review_path, json=payload | {"trace": True}, headers=auth)
        assert diagnostic.status_code == 503
        assert diagnostic.json()["trace"]["outcome"] == "Failed"
        failed = client.post(review_path, json=payload, headers=auth)
        assert failed.status_code == 503
        assert failed.headers["content-type"].startswith("application/json")
        assert failed.json() == {
            "detail": "Buddy could not review this capture. Check provider configuration and retry."
        }

        for review_fn in (review_capture, failed_review):
            with monkeypatch.context() as patch:
                async def rebind(png, instruction):
                    patch.setattr(native_world_source_admission, "_source_world_binding",
                                  lambda *_: SimpleNamespace(native_world_id="other"))
                    return await review_fn(png, instruction)

                patch.setattr(build_pdf_capture_review, "review_capture", rebind)
                changed = client.post(review_path, json=payload | {"trace": True}, headers=auth)
                assert changed.status_code == 409
                assert changed.json() == {"detail": "The World changed. Open the PDF again."}

        import json
        from pathlib import Path

        from apps.live_control_server.services import statblock_definition_validation

        fixtures = Path(__file__).parent / "fixtures" / "statblocks" / "v1"
        definition = json.loads((fixtures / "candidate-response.json").read_text())["definition"]
        validated = []

        def validate_definition(*, definition):
            validated.append(definition)
            return statblock_definition_validation.ValidateDefinitionBuddyResponseV1(
                outcome="success", definition_digest="sha256:fixture",
            )

        monkeypatch.setattr(statblock_definition_validation, "validate_definition", validate_definition)
        validation_path = path + "/statblock:validate"
        crop = locator | {"right": 0.5}
        candidate = {"definition": definition, "regions": [locator, crop]}
        assert client.post(validation_path, json=candidate).status_code == 401
        assert client.post(validation_path, json=candidate | {"definition": {}}, headers=auth).status_code == 422
        assert client.post(validation_path, json=candidate | {"regions": []}, headers=auth).status_code == 422
        assert client.post(validation_path, json=candidate | {"regions": [locator, crop | {"page": 2}]},
                           headers=auth).status_code == 422
        assert client.post(validation_path.replace("world-a", "world-b"), json=candidate,
                           headers=auth).status_code == 404
        assert not validated
        result = client.post(validation_path, json=candidate, headers=auth)
        assert result.status_code == 200, result.text
        assert result.json()["validation"]["definition_digest"] == "sha256:fixture"
        assert result.json()["regions"] == [
            item | {"schema_version": "dm_native_pdf_region_v1"} for item in (locator, crop)
        ]
        assert len(validated) == 1

        from application_state import pdf_statblock_review

        stored = {}
        world_review_id = "00000000-0000-4000-8000-000000000002"

        def save_review(*, world_id, review_id, expected_revision, definition, regions):
            assert expected_revision == 0
            record = {"revision": 1, "definition": definition, "regions": regions}
            stored[world_id, str(review_id)] = record
            return record

        def read_review(*, world_id, review_id):
            return stored.get((world_id, str(review_id)))

        monkeypatch.setattr(pdf_statblock_review, "save_review", save_review)
        monkeypatch.setattr(pdf_statblock_review, "read_review", read_review)
        review_route = path + "/statblock-reviews/" + world_review_id
        draft = candidate | {"expected_revision": 0}
        assert client.put(review_route, json=draft).status_code == 401
        assert client.put(review_route, json=draft | {"regions": [locator | {"page": 2}]},
                          headers=auth).status_code == 422
        assert not stored
        saved = client.put(review_route, json=draft, headers=auth)
        assert saved.status_code == 200, saved.text
        assert client.get(review_route).status_code == 401
        assert client.get(review_route.replace("world-a", "world-b"), headers=auth).status_code == 404
        assert client.get(review_route, headers=auth).json() == saved.json()
        with monkeypatch.context() as stable:
            checks = []
            def stable_binding(_, world):
                checks.append(world)
                return SimpleNamespace(native_world_id=f"space:{world}", binding_version=1)

            stable.setattr(native_world_source_admission, "_source_world_binding", stable_binding)
            reads.clear()
            assert client.get(review_route, headers=auth).json() == saved.json()
            assert checks == ["world-a"] * 3
            assert reads == [key, key]

        # Stop before loading bytes from a second binding.
        with monkeypatch.context() as moved:
            versions = iter((1, 2))
            moved.setattr(native_world_source_admission, "_source_world_binding",
                          lambda _, world: SimpleNamespace(native_world_id=f"space:{world}",
                                                           binding_version=next(versions)))
            reads.clear()
            assert client.get(review_route, headers=auth).status_code == 409
            assert reads == [key]

        # Fresh extraction must stop before fetching another crop after OCR drift.
        with monkeypatch.context() as moved:
            version = 1

            def change_during_ocr(_png):
                nonlocal version
                version += 1
                return {"text": "fixture"}

            moved.setattr(native_world_source_admission, "_source_world_binding",
                          lambda _, world: SimpleNamespace(native_world_id=f"space:{world}",
                                                           binding_version=version))
            moved.setattr(pdf_statblock_review, "read_review", lambda **_: None)
            moved.setattr(agent, "_render_build_pdf_region", lambda *a, **kw: b"crop")
            moved.setattr(agent, "read_crop_png", change_during_ocr)
            moved.setattr(build_pdf_region_render, "request_pdf_tools", lambda: (None, lambda *_: ""))
            reads.clear()
            result = client.post(review_route + "/from-regions", json={"regions": [locator, crop]}, headers=auth)
            assert result.status_code == 409, result.text
            assert reads == [key]

        # Each crop can be individually valid while the pair spans two bindings.
        for method, endpoint, payload in (
            ("GET", review_route, None),
            ("PUT", review_route, draft),
            ("POST", review_route + "/from-regions", {"regions": candidate["regions"]}),
            ("POST", validation_path, candidate),
        ):
            versions = iter((1, 1, 2, 2))
            def changing_binding(_, world):
                return SimpleNamespace(native_world_id=f"space:{world}", binding_version=next(versions))

            with monkeypatch.context() as changed:
                changed.setattr(native_world_source_admission, "_source_world_binding", changing_binding)
                changed.setattr(pdf_statblock_review, "save_review", lambda **_: pytest.fail("mixed review saved"))
                result = client.request(method, endpoint, json=payload, headers=auth)
            assert result.status_code == 409, result.text
            assert "definition" not in result.json()
        assert len(validated) == 1
        exact_validation = review_route + "/validate"
        validated.clear()
        assert client.post(exact_validation + "?expected_revision=1").status_code == 401
        assert client.post(exact_validation + "?expected_revision=2", headers=auth).status_code == 409
        assert not validated
        receipt = client.post(exact_validation + "?expected_revision=1", headers=auth)
        assert receipt.status_code == 200, receipt.text
        assert receipt.json()["revision"] == 1
        assert receipt.json()["regions"] == saved.json()["regions"]
        assert validated[0].model_dump(mode="json", by_alias=True) == saved.json()["definition"]

        withdraw_path = path.replace("build-pdf-sources", "build-source-withdrawals")
        target = {"kind": "pdf", "revision_id": locator["source_revision_id"]}
        assert client.post(withdraw_path, json=target).status_code == 401
        assert client.post(withdraw_path.replace("world-a", "world-b"), json=target, headers=auth).status_code == 404
        assert client.post(withdraw_path, json=target, headers=auth).status_code == 204
        assert client.post(path + "/open", json=locator, headers=auth).status_code == 404
        assert client.post(path + "/open", json=document, headers=auth).status_code == 404
        assert client.get(path, headers=auth).json()["documents"] == []
        assert client.get(review_route, headers=auth).status_code == 404


def test_saved_pdf_review_creature_draft_replays_at_exact_revision(monkeypatch, tmp_path):
    from application_state import pdf_statblock_review
    from apps.live_control_server.routes import statblock_storage

    def authorize(request):
        if request.headers.get("authorization") != "Bearer fixture":
            raise HTTPException(status_code=401)

    monkeypatch.setattr(agent, "enforce_native_graph_gm", authorize)
    from apps.live_control_server.services import hosted_native_graph_access
    monkeypatch.setattr(hosted_native_graph_access, "require_build_pdf_access", lambda request, *args, **kwargs: authorize(request))
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(statblock_storage, "statblock_data_root", lambda _: tmp_path)
    review = {"revision": 2, "regions": [], "definition": {
        "identity": {"name": "Fixture tree"},
        "ruleset": {"system": "dnd5e", "edition": "2024"},
        "movement": {"walk": 0}, "challenge": {"proficiency_bonus": 2},
    }}
    monkeypatch.setattr(pdf_statblock_review, "read_review",
                        lambda *, world_id, review_id: review if world_id == "world-a" else None)
    app = FastAPI()
    app.include_router(agent.router)
    route = ("/agent/worlds/world-a/build-pdf-sources/statblock-reviews/"
             "00000000-0000-4000-8000-000000000001/creature-draft")
    auth = {"Authorization": "Bearer fixture"}
    with TestClient(app) as client:
        assert client.post(route, params={"expected_revision": 2}).status_code == 401
        assert client.post(route, params={"expected_revision": 1}, headers=auth).status_code == 409
        assert client.post(route.replace("world-a", "world-b"), params={"expected_revision": 2},
                           headers=auth).status_code == 404
        created = client.post(route, params={"expected_revision": 2}, headers=auth)
        assert created.status_code == 200, created.text
        replay = client.post(route, params={"expected_revision": 2}, headers=auth)
        assert replay.status_code == 200 and replay.json() == created.json()


def test_review_picker_only_scans_until_requested_revisions_are_known(monkeypatch):
    from uuid import uuid4

    from application_state import pdf_statblock_review
    from apps.live_control_server.services import hosted_native_graph_access

    accesses, scans, rows = [], [], []
    binding = SimpleNamespace(native_world_id="native-a")
    monkeypatch.setattr(hosted_native_graph_access, "require_build_pdf_access",
                        lambda request, world: accesses.append(world))
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(native_world_source_admission, "_source_world_binding", lambda root, world: binding)
    monkeypatch.setattr(pdf_statblock_review, "list_reviews", lambda *, world_id: rows)

    def page(space, *, after_revision_id):
        assert space == "native-a"
        scans.append(after_revision_id)
        start = int(after_revision_id or 0)
        return [SimpleNamespace(source_revision_id=str(n), content_sha256="digest")
                for n in range(start + 1, min(start + 101, 202))]

    monkeypatch.setattr(native_world_source_admission, "_repository",
                        lambda: SimpleNamespace(list_public_native_pdf_revisions=page))
    app = FastAPI()
    app.include_router(agent.router)
    route = "/agent/worlds/world-a/build-pdf-sources/statblock-reviews"
    with TestClient(app) as client:
        assert client.get(route).json() == {"reviews": []}
        assert not scans and accesses == ["world-a", "world-a"]
        first = ["1", "digest"]
        rows.extend([(uuid4(), "Saved", [first]), (uuid4(), "Stale", [first, ["1", "other"]])])
        assert [r["name"] for r in client.get(route).json()["reviews"]] == ["Saved"]
        assert scans == [""]
        scans.clear()
        rows.append((uuid4(), "Two pages", [first, ["101", "digest"]]))
        assert [r["name"] for r in client.get(route).json()["reviews"]] == ["Saved", "Two pages"]
        assert scans == ["", "100"]
        scans.clear()
        rows.append((uuid4(), "Missing", [first, ["999", "digest"]]))
        assert len(client.get(route).json()["reviews"]) == 2
        assert scans == ["", "100", "200"]
        bindings = iter([binding, SimpleNamespace(native_world_id="changed")])
        monkeypatch.setattr(native_world_source_admission, "_source_world_binding", lambda *_: next(bindings))
        assert client.get(route).status_code == 409


def test_pdf_first_upload_checks_structure_and_binding_before_genesis(monkeypatch, application_state_dsn):
    from io import BytesIO

    from pypdf import PdfWriter

    source = native_world_source_admission
    binding = SimpleNamespace(native_world_id="space:one")
    command = SimpleNamespace(space_id=binding.native_world_id)
    events = []

    def observe(event):
        import psycopg
        from tests.application_state.test_purge_journal import _insert

        with psycopg.connect(application_state_dsn, autocommit=True) as conn:
            for world, space in (("one", "other"), ("other", "space:one")):
                with pytest.raises(psycopg.errors.LockNotAvailable):
                    _insert(conn, world, space, target_kind="world")
        events.append(event)

    repo = SimpleNamespace(get_head=lambda _: None, retain_native_pdf_source=lambda *_: observe("retain"))
    monkeypatch.setattr(source, "_repository", lambda: repo)
    monkeypatch.setattr(source, "_source_world_binding", lambda *_: binding)
    monkeypatch.setattr(source, "_genesis_descriptors", lambda: (None, None))
    monkeypatch.setattr(source, "get_world_container", lambda _: SimpleNamespace(created_at="2026-11-11T00:00:00Z"))
    monkeypatch.setattr(source, "initialize_empty_knowledge_space", lambda **_: observe("initialize"))
    with pytest.raises(ValueError):
        source.retain_pdf_in_bound_world("one", binding, command, b"%PDF-1.7\ninvalid")
    assert events == []

    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    output = BytesIO()
    writer.write(output)
    body = output.getvalue()
    reads = iter([binding, SimpleNamespace(native_world_id="space:other")])
    monkeypatch.setattr(source, "_source_world_binding", lambda *_: next(reads))
    with pytest.raises(source.NativeWorldSourceAdmissionError, match="binding changed"):
        source.retain_pdf_in_bound_world("one", binding, command, body)
    assert events == []

    monkeypatch.setattr(source, "_source_world_binding", lambda *_: binding)
    source.retain_pdf_in_bound_world("one", binding, command, body)
    assert events == ["initialize", "retain"]


@pytest.mark.parametrize("world,space", [("one", "other"), ("other", "space:one")])
def test_pdf_upload_stops_before_native_access_on_world_removal(monkeypatch, application_state_dsn, world, space):
    import psycopg
    from tests.application_state.test_purge_journal import _insert

    source = native_world_source_admission
    binding = SimpleNamespace(native_world_id="space:one")
    with psycopg.connect(application_state_dsn) as conn:
        _insert(conn, world, space, target_kind="world")
    monkeypatch.setattr(source, "_repository", lambda: pytest.fail("opened a claimed World"))
    with pytest.raises(source.NativeWorldSourceAdmissionError) as blocked:
        source.retain_pdf_in_bound_world("one", binding, SimpleNamespace(space_id="space:one"), b"")
    assert blocked.value.code == "world_removal_pending"
    with pytest.raises(source.NativeWorldSourceAdmissionError) as changed:
        source.retain_pdf_in_bound_world("one", binding, SimpleNamespace(space_id="other"), b"")
    assert changed.value.code == "native_graph_binding_changed"
