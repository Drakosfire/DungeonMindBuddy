from types import SimpleNamespace as Row

import pytest

from evals.think_with_me import native


def test_reject_shared_database():
    app = {"system_identifier": "123", "oid": "8"}
    with pytest.raises(ValueError, match="distinct"):
        native.publish(app, dict(app), {}, None)


def test_both_native_hits_required(monkeypatch):
    catalogs = [
        Row(catalog_sha256=k, source=Row(revision=Row(source_revision_id=k)))
        for k in ("first", "second")
    ]
    matches = [
        Row(catalog_sha256=k, matched_terms=["brass", "wheel"])
        for k in ("first", "second")
    ]
    capture = Row(
        members=[1, 2],
        published_recaps=(),
        published_recaps_incomplete=False,
        unavailable_source_count=0,
        authority=object(),
    )
    monkeypatch.setattr(
        native, "score_native_body_search", lambda *args: (catalogs, matches)
    )
    assert native._check_search(capture) == {"first": "first", "second": "second"}
    matches[1].matched_terms = ["wheel"]
    with pytest.raises(ValueError, match="search matches"):
        native._check_search(capture)
    capture.unavailable_source_count = 1
    with pytest.raises(ValueError, match="inventory"):
        native._check_search(capture)


@pytest.fixture
def readback(monkeypatch):
    monkeypatch.setattr(native, "_bind", lambda *args: "reader")
    monkeypatch.setattr(native, "require_read_only_core", lambda dsn: None)
    scope = Row(native_world_id="space", binding_version=1, model_dump=lambda **kw: {})
    prepared = Row(direct_source_index={}, binding=scope, authority=scope)
    members = []
    record = dict(world="world", sources={})
    receipts = {}
    for title, body in native.fixture.SOURCES.items():
        key = str(len(members))
        record["sources"][title] = dict(document_id=key, revision=1, sha256=key)
        origin = Row(
            namespace=native.ORIGIN_NAMESPACE,
            object_id=key,
            revision_id="registry-revision:1",
        )
        prepared.direct_source_index[key, key, key] = Row(origin=origin)
        members.append(
            Row(
                evidence_ref_id=key,
                artifact=Row(source_artifact_id=key),
                revision=Row(source_revision_id=key, content_sha256=key),
                presentation_name=title,
                access_start_byte=0,
                access_end_byte=len(body),
                body=body,
            )
        )
        receipts[title] = dict(
            state="admitted",
            world_id="world",
            space_id="space",
            document_id=key,
            loaded_revision=1,
            body_sha256=key,
            source_revision_id=key,
            source_artifact_id=key,
            evidence_ref_id=key,
            span_start_byte=0,
            span_end_byte=len(body),
            admission_id=native.workspace_admission_id(scope, "world", key, 1, key),
        )
    monkeypatch.setattr(
        native.corpus, "prepare_native_source_context", lambda **kw: prepared
    )
    prepared.admitted_source_metadata = [Row(evidence_ref_ids=(m.evidence_ref_id,)) for m in members]
    monkeypatch.setattr(
        native.corpus, "open_native_corpus_member",
        lambda context, ref: (members[int(ref)], members[int(ref)].body),
    )
    monkeypatch.setattr(
        native.corpus, "read_native_corpus_member", lambda **kw: kw["member"].body
    )
    monkeypatch.setattr(native, "_check_search", lambda capture: {"0": "a", "1": "b"})
    return (
        lambda: native.verify({}, {}, record, receipts, None),
        receipts,
        members,
        prepared,
    )


def test_readback_provenance(readback):
    verify, receipts, members, prepared = readback
    assert verify()["catalogs"] == {"0": "a", "1": "b"}
    members[0].body = "wrong"
    with pytest.raises(ValueError, match="Reopened"):
        verify()
    prepared.direct_source_index["0", "0", "0"].origin.object_id = "other"
    with pytest.raises(ValueError, match="admission differs"):
        verify()


@pytest.mark.parametrize(
    "key",
    [
        "evidence_ref_id",
        "loaded_revision",
        "body_sha256",
        "admission_id",
        "source_revision_id",
    ],
)
def test_reject_stale_receipt(readback, key):
    verify, receipts, *_ = readback
    next(iter(receipts.values()))[key] = "stale"
    with pytest.raises(ValueError, match="admission differs"):
        verify()


def test_writable_core_stops_before_source_access(monkeypatch):
    monkeypatch.setattr(native, "_bind", lambda *args: "writer")

    def reject(dsn):
        assert dsn == "writer"
        raise ValueError("writable login")

    monkeypatch.setattr(native, "require_read_only_core", reject)
    monkeypatch.setattr(
        native.corpus,
        "prepare_native_source_context",
        lambda **kw: pytest.fail("opened source context"),
    )
    with pytest.raises(ValueError, match="writable login"):
        native.verify({}, {}, {"world": "world"}, {}, None)


def test_fixture_rejects_unexpected_admission_before_read(readback, monkeypatch):
    verify, _, _, prepared = readback
    prepared.admitted_source_metadata.append(Row(evidence_ref_ids=("extra",)))
    monkeypatch.setattr(native.corpus, "open_native_corpus_member", lambda *_: pytest.fail("Unexpected read"))
    with pytest.raises(ValueError, match="fixture inventory"):
        verify()


@pytest.mark.parametrize("refs", [(("0", "1"), ("extra",)), (("0",), ("0",))])
def test_fixture_requires_one_receipt_per_source_before_read(readback, monkeypatch, refs):
    verify, _, _, prepared = readback
    prepared.admitted_source_metadata = [Row(evidence_ref_ids=row) for row in refs]
    monkeypatch.setattr(native.corpus, "open_native_corpus_member", lambda *_: pytest.fail("Unexpected read"))
    with pytest.raises(ValueError, match="fixture inventory"):
        verify()
