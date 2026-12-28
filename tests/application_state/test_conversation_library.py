from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from uuid import uuid4
import importlib
import psycopg
import pytest
from pydantic import ValidationError
from application_state.agent_conversation import AgentConversationService
from application_state.agent_conversation import library
from application_state.agent_conversation.types import (
    ConversationCommand,
)
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateMigrationError,
    ApplicationStateNotFoundError,
)
from tests.application_state.test_agent_conversation_service import _provenance


def new(service, world="world-one"):
    p = service.get_world_pointer(world)
    return service.new_conversation(
        ConversationCommand(
            world_id=world,
            command_id=uuid4(),
            expected_pointer_revision=p.revision,
            expected_active_conversation_id=p.active_conversation_id,
        )
    ).conversation_id


def archive(service, count=3, *, keep_active=False):
    from application_state.agent_conversation.types import TurnSubmission
    from tests.application_state.test_agent_conversation_service import (
        _submitted_intent,
    )

    cid = new(service)
    for n in range(count):
        question = f"Workshop project {n}"
        service.accept_turn(
            TurnSubmission(
                world_id="world-one",
                conversation_id=cid,
                idempotency_key=uuid4(),
                expected_conversation_revision=service.get_conversation(
                    "world-one", cid
                ).revision,
                user_text=question,
                provenance=_provenance(),
                submitted_intent_v1=_submitted_intent("world-one", question),
            )
        )
    if not keep_active:
        new(service)
    return cid


def test_build_dialogue_checks_conversation_only_for_an_empty_turn_page(application_state_dsn, monkeypatch):
    from application_state.agent_conversation import repository

    service = AgentConversationService()
    world = "world-one"
    empty = new(service, world)
    pending = archive(service, 1, keep_active=True)
    get_conversation = repository.get_conversation
    lookups = []

    def record_lookup(conn, selected_world, selected_conversation):
        lookups.append((selected_world, selected_conversation))
        return get_conversation(conn, selected_world, selected_conversation)

    monkeypatch.setattr(repository, "get_conversation", record_lookup)
    # An accepted turn proves the owner even though it contributes no dialogue.
    assert service.list_build_dialogue(world, pending) == []
    assert lookups == []
    assert service.list_build_dialogue(world, empty, with_objective=True) == ([], None)
    assert lookups == [(world, empty)]
    with pytest.raises(ApplicationStateNotFoundError, match="conversation not found in verified World"):
        service.list_build_dialogue("other-world", pending)
    assert lookups == [(world, empty), ("other-world", pending)]


def test_recent_history_explicit_archive_and_stable_activity_cursor(application_state_dsn):
    from application_state.agent_conversation.types import ArchiveCommand, ConversationTrashCommand, ReopenCommand

    world = "world-one"
    service = AgentConversationService()
    first, second, current = (new(service) for _ in range(3))
    foreign = new(service, "other-world")

    def command(kind, conversation):
        pointer = service.get_world_pointer(world)
        return kind(
            world_id=world, conversation_id=conversation, command_id=uuid4(),
            expected_pointer_revision=pointer.revision,
            expected_active_conversation_id=pointer.active_conversation_id,
        )

    def ids(status, **kwargs):
        return [row["conversation_id"] for row in library.list_library(world, status=status, **kwargs)["items"]]

    # Exercise activity ordering with distinct timestamps, independent of creation order.
    with psycopg.connect(application_state_dsn) as conn:
        for chat, day in [(first, 4), (second, 2), (current, 3), (foreign, 5)]:
            conn.execute(
                "UPDATE agent.conversation SET updated_at=%s::timestamptz WHERE conversation_id=%s",
                (f"2026-11-{day:02d}T12:00:00Z", chat),
            )
    assert ids("recent") == [str(first), str(current), str(second)]
    assert ids("explicitly_archived") == []
    assert set(ids("archived")) == {str(first), str(second)}  # Legacy API selector.
    assert not library.get_name(world, first).library_archived

    page = library.list_library(world, status="recent", limit=2)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE agent.conversation SET updated_at=now() WHERE conversation_id=%s", (current,))
    assert ids("recent", before=page["next_before"]) == [str(second)]

    archive_command = command(ArchiveCommand, first)
    archived = service.archive_conversation(archive_command)
    assert archived.active_conversation_id == current
    assert service.archive_conversation(archive_command) == archived
    assert ids("explicitly_archived") == [str(first)]
    assert str(first) not in ids("recent")
    with pytest.raises(ApplicationStateNotFoundError):
        service.archive_conversation(command(ArchiveCommand, foreign))

    service.set_conversation_trash(command(ConversationTrashCommand, first), restore=False)
    assert ids("explicitly_archived") == [] and ids("trashed") == [str(first)]
    service.set_conversation_trash(command(ConversationTrashCommand, first), restore=True)
    assert ids("explicitly_archived") == [str(first)]
    service.reopen_conversation(command(ReopenCommand, first))
    assert ids("explicitly_archived") == []
    assert set(ids("recent")) == {str(first), str(second), str(current)}
    assert service.get_world_pointer(world).active_conversation_id == first

    service.archive_conversation(command(ArchiveCommand, first))
    assert ids("explicitly_archived") == [str(first)]
    assert service.get_world_pointer(world).active_conversation_id is None


def test_names_are_independent_cas_and_exact_retry(application_state_dsn):
    service = AgentConversationService()
    cid = new(service)
    pointer = service.get_world_pointer("world-one")
    original = service.get_conversation("world-one", cid)
    renamed = library.rename(
        "world-one",
        cid,
        library.NameChange(title="Brin — shop work", expected_revision=0),
    )
    assert renamed.title == "Brin — shop work" and renamed.name_revision == 1
    assert (
        library.rename(
            "world-one",
            cid,
            library.NameChange(title=renamed.title, expected_revision=0),
        )
        == renamed
    )
    with pytest.raises(ApplicationStateConflictError):
        library.rename(
            "world-one", cid, library.NameChange(title="Overwrite", expected_revision=0)
        )
    assert (
        service.get_world_pointer("world-one") == pointer
        and service.get_conversation("world-one", cid) == original
    )
    assert library.get_name("world-one", cid).title == renamed.title


def test_competing_names_do_not_overwrite(application_state_dsn):
    cid = new(AgentConversationService())

    def change(title):
        try:
            return library.rename(
                "world-one", cid, library.NameChange(title=title, expected_revision=0)
            ).title
        except ApplicationStateConflictError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(change, ["First", "Second"]))
    assert len([r for r in results if r]) == 1
    assert library.get_name("world-one", cid).name_revision == 1


def test_archived_names_and_pagination_never_activate(application_state_dsn):
    service = AgentConversationService()
    new(service)
    old = archive(service, 3)
    archive(service, 1)
    pointer = service.get_world_pointer("world-one")
    first = library.list_library("world-one", status="archived", limit=1)
    assert len(first["items"]) == 1 and first["next_before"]
    second = library.list_library(
        "world-one",
        status="archived",
        limit=1,
        before=first["items"][0]["conversation_id"],
    )
    assert first["items"][0]["conversation_id"] != second["items"][0]["conversation_id"]
    page = library.read_turns("world-one", old, limit=2)
    assert [r["sequence"] for r in page["turns"]] == [2, 3]
    older = library.read_turns(
        "world-one", old, limit=2, before_sequence=page["next_before_sequence"]
    )
    assert [r["sequence"] for r in older["turns"]] == [1]
    assert older["next_before_sequence"] is None
    exact = library.read_turns("world-one", old, limit=3)
    assert [r["sequence"] for r in exact["turns"]] == [1, 2, 3]
    assert exact["next_before_sequence"] is None
    assert library.get_name("world-one", old).title == "Workshop project 0"
    library.rename(
        "world-one",
        old,
        library.NameChange(title="Old workshop project", expected_revision=0),
    )
    assert library.get_name("world-one", old).status == "archived"
    assert service.get_world_pointer("world-one") == pointer


def test_foreign_world_reads_renames_and_cursor_refuse(application_state_dsn):
    service = AgentConversationService()
    cid = new(service)
    for call in [
        lambda: library.get_name("world-two", cid),
        lambda: library.rename(
            "world-two", cid, library.NameChange(title="Foreign", expected_revision=0)
        ),
        lambda: library.read_turns("world-two", cid),
        lambda: library.list_library("world-two", before=cid),
    ]:
        with pytest.raises(ApplicationStateNotFoundError):
            call()


def test_uses_mixed_projection_answer_not_raw_completion(
    application_state_dsn, monkeypatch
):
    service = AgentConversationService()
    cid = new(service)
    tid = uuid4()
    monkeypatch.setattr(
        AgentConversationService,
        "list_turn_page",
        lambda *a, **k: ([
            SimpleNamespace(
                envelope=SimpleNamespace(
                    turn_id=tid,
                    sequence=1,
                    status="completed",
                    user_text="Mixed question",
                    provenance=SimpleNamespace(surface_id="plan", primary_work=SimpleNamespace(kind="plan")),
                ),
                assistant_text="Projected mixed answer",
            )
        ], False),
    )
    result = library.read_turns("world-one", cid)
    assert result["turns"][0]["assistant_text"] == "Projected mixed answer"


@pytest.mark.parametrize("title", ["", "   ", "two\nlines", "a\x01b", "x" * 161])
def test_invalid_names_refuse(title):
    with pytest.raises(ValidationError):
        library.NameChange(title=title, expected_revision=0)


def test_migration_preserves_old_rows_and_refuses_lossy_downgrade(
    application_state_dsn, monkeypatch
):
    cid = new(AgentConversationService())
    library.rename(
        "world-one", cid, library.NameChange(title="Retained name", expected_revision=0)
    )
    migration = importlib.import_module(
        "application_state.migrations.versions.20261024_0062_conversation_names"
    )
    with psycopg.connect(application_state_dsn) as conn:

        class Operations:
            def execute(self, query):
                return conn.execute(query)

            def get_bind(self):
                return self

            def exec_driver_sql(self, query):
                row = conn.execute(query).fetchone()
                return SimpleNamespace(scalar_one=lambda: row[0])

        monkeypatch.setattr(migration, "op", Operations())
        with pytest.raises(RuntimeError, match="recovery forward"):
            migration.downgrade()
    assert library.get_name("world-one", cid).title == "Retained name"


def test_additive_name_table_keeps_existing_agent_rows(
    application_state_dsn, monkeypatch
):
    from psycopg import sql

    service = AgentConversationService()
    new(service)
    archive(service, 2)
    migration = importlib.import_module(
        "application_state.migrations.versions.20261024_0062_conversation_names"
    )
    with psycopg.connect(application_state_dsn) as conn:
        tables = [
            r[0]
            for r in conn.execute(
                "SELECT tablename FROM pg_tables WHERE schemaname='agent' AND tablename<>'conversation_name' ORDER BY 1"
            )
        ]

        def old_rows():
            return {
                table: conn.execute(
                    sql.SQL(
                        "SELECT md5(to_jsonb(t)::text) FROM agent.{} t ORDER BY 1"
                    ).format(sql.Identifier(table))
                ).fetchall()
                for table in tables
            }

        before = old_rows()

        class Operations:
            def execute(self, query):
                return conn.execute(query)

            def get_bind(self):
                return self

            def exec_driver_sql(self, query):
                value = conn.execute(query).fetchone()[0]
                return SimpleNamespace(scalar_one=lambda: value)

        monkeypatch.setattr(migration, "op", Operations())
        migration.downgrade()
        migration.upgrade()
        assert old_rows() == before
        assert (
            conn.execute("SELECT count(*) FROM agent.conversation_name").fetchone()[0]
            == 0
        )


def test_unclaimed_mixed_rules_library_keeps_prose_without_reply_object(application_state_dsn):
    from tests.application_state.test_rules_authority_reads import seed_read_fixture

    turn, _ = seed_read_fixture(application_state_dsn, plan=True)
    completed = AgentConversationService().inspect_turn(world_id=turn.world_id, turn_id=turn.turn_id)
    assert completed.base_projection.kind == "unclaimed"
    row, = library.read_turns(turn.world_id, turn.conversation_id)["turns"]
    assert row["assistant_text"] == completed.assistant_text
    assert row["reply_object"] is None


def test_active_selection_is_independent_of_message_projection(application_state_dsn, monkeypatch):
    from application_state.storage_observation import observe_storage

    service = AgentConversationService()
    empty = {
        "schema": "dmb_active_conversation_selection_v1", "world_id": "world-one",
        "active_conversation_id": None, "pointer_revision": 0, "next_turn_sequence": 1,
    }
    with observe_storage() as missing:
        assert library.read_active_selection("world-one") == empty
    assert missing["sql_select"].count == 1
    with observe_storage() as empty_history:
        assert library.read_active_messages("world-one")["messages"] == []
    assert empty_history["sql_select"].count == 1
    cid = archive(service, 3, keep_active=True)
    pointer = service.get_world_pointer("world-one")

    def broken(*args, **kwargs):
        raise AssertionError("Message projection failed")

    monkeypatch.setattr(library, "_message_page", broken)
    with pytest.raises(AssertionError, match="Message projection failed"):
        library.read_active_messages("world-one")
    with observe_storage() as active:
        assert library.read_active_selection("world-one") == {
            **empty, "active_conversation_id": str(cid),
            "pointer_revision": pointer.revision, "next_turn_sequence": 4,
        }
    assert active["sql_select"].count == 1


def test_active_reads_require_the_schema_even_when_the_world_has_no_pointer(application_state_dsn):
    import psycopg
    from application_state.errors import ApplicationStateMigrationError

    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        schema = "application_state.schema_migrations"
        current, = conn.execute(f"SELECT version_num FROM {schema}").fetchone()

        def reject(message):
            for read in (library.read_active_selection, library.read_active_messages):
                with pytest.raises(ApplicationStateMigrationError, match=message):
                    read("no-pointer-world")

        conn.execute(f"UPDATE {schema} SET version_num='old_history_stamp'")
        try:
            reject("schema is behind")
        finally:
            conn.execute(f"UPDATE {schema} SET version_num=%s", (current,))
        conn.execute(f"INSERT INTO {schema}(version_num) VALUES ('old_history_stamp')")
        try:
            reject("multiple revisions")
        finally:
            conn.execute(f"DELETE FROM {schema} WHERE version_num='old_history_stamp'")


def test_shared_history_isolates_a_foreign_reference(application_state_dsn, monkeypatch, caplog):
    from application_state.agent_conversation import authored_reference_preview as preview
    from application_state.errors import ApplicationStateIntegrityError

    archive(AgentConversationService(), 2, keep_active=True)
    before = library.read_active_messages("world-one", retry_lineage=True)
    original = preview.project

    def invalid_capture(inputs, world):
        return original([{"schema": "dmb_authored_references_v2", "references": [{
            "schema": "dmb_authored_graph_reference_v1", "managed_world_id": "other",
            "native_world_id": "native", "binding_version": 1, "graph_revision": "pin",
            "node_id": "gate", "label": "Private foreign label",
        }]}], world)

    monkeypatch.setattr(preview, "project", invalid_capture)
    assert library.read_active_messages("world-one", retry_lineage=True) == before
    assert "Invalid message reference preview omitted" in caplog.text
    assert "Private foreign label" not in caplog.text
    with pytest.raises(ApplicationStateIntegrityError):
        library.read_active_messages("world-one")


def test_active_messages_never_select_or_decode_execution_and_keep_exact_cursor(
    application_state_dsn, monkeypatch
):
    from application_state.agent_conversation import repository as repo
    from application_state.storage_observation import observe_storage

    service = AgentConversationService()
    cid = archive(service, 5, keep_active=True)
    pointer = service.get_world_pointer("world-one")

    def forbidden(*a, **k):
        raise AssertionError("Full turn validation on message read")

    monkeypatch.setattr(repo, "_turn_from_row", forbidden)
    original = psycopg.Cursor.execute
    original_connect = psycopg.Connection.connect.__func__
    selects = []
    connections = 0

    def audited_connect(connection_class, *args, **kwargs):
        nonlocal connections
        connections += 1
        return original_connect(connection_class, *args, **kwargs)

    def audited(cursor, query, *args, **kwargs):
        if isinstance(query, str) and query.lstrip().lower().startswith("select"):
            selects.append(query)
            from application_state.agent_conversation.authored_reference_preview import SELECT as reference_select
            projections = query.replace(reference_select, "").replace(library._SAVED_STATBLOCK_PREVIEW_SELECT, "")
            if "AS variant_approval_requested" in projections:
                projection = library._VARIANT_APPROVAL_PREVIEW_SELECT
                assert "jsonb_path_exists(t.graph_context_execution," in projection
                assert projection.count("graph_context_execution") == 1
                assert projections.count(projection) == 1
                projections = projections.replace(library._VARIANT_APPROVAL_PREVIEW_SELECT, "")
            if "AS opening_action" in projections:
                projection = library._OPENING_ACTION_SELECT
                assert projection.count("graph_context_execution") == 2
                assert "jsonb_path_query_first(t.graph_context_execution," in projection
                assert ")->>'world_action' END AS opening_action" in projection
                assert "jsonb_path_exists(t.graph_context_execution," in projection
                assert "exists(@.build_suggestion.placement)" in projection
                assert "END AS build_was_bound" in projection
                assert projections.count(projection) == 1
                projections = projections.replace(projection, "", 1)
            # Delivery reads only the opening surface discriminator, never the ledger.
            delivery = repo.delivery_status_sql()
            assert delivery.count("graph_context_execution") == 1
            projections = projections.replace(delivery, "")
            # Saved revisions project two named fields of the final event only.
            for field in ("revision_receipt", "revision_replay"):
                projections = projections.replace(
                    "t.graph_context_execution #> '{events,-1," + field + "}' END AS " + field, "", 1
                )
            assert "graph_context_execution" not in projections
            if "graph_context_execution" in query.replace(delivery, ""):
                assert "AS authored_reference_inputs" in query
                assert "jsonb_path_query_array" in query
            if "AS statement_access" in projections:
                from application_state.agent_conversation.statement_access import MESSAGE_ACCESS

                assert projections.count(MESSAGE_ACCESS) == 1
                assert MESSAGE_ACCESS.count("graph_context_receipt") == 1
                assert "graph_context_receipt->'frame'" in MESSAGE_ACCESS
                assert "source_body_sha256" in MESSAGE_ACCESS
                assert "clause_text" not in MESSAGE_ACCESS and "quote" not in MESSAGE_ACCESS
                projections = projections.replace(MESSAGE_ACCESS, "")
            if "graph_context_receipt" in projections:
                assert projections.count("graph_context_receipt") == 1
                assert "graph_context_receipt->'work_context'->'source_basis'" in projections
        return original(cursor, query, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(psycopg.Cursor, "execute", audited)
        page = library.read_active_messages("world-one", limit=2)
        older = library.read_active_messages(
            "world-one", limit=2, before_sequence=page["next_before_sequence"]
        )
        archived = library.read_messages("world-one", cid, limit=2)
        patch.setattr(psycopg.Connection, "connect", classmethod(audited_connect))
        # psycopg.connect was bound before replacing the class method.
        patch.setattr(psycopg, "connect", lambda *args, **kwargs: audited_connect(psycopg.Connection, *args, **kwargs))
        selects.clear()
        plain = library.read_active_messages("world-one", limit=2, retry_lineage=True)
        original_connections = connections
        original_selects = selects.copy()
        connections = 0
        selects.clear()
        with observe_storage() as measured:
            observed = library.read_active_messages("world-one", limit=2, retry_lineage=True)
    assert observed == plain
    assert selects == original_selects
    assert measured["sql_select"].count == len(original_selects)
    assert measured["connection"].count == connections == original_connections == 1
    assert measured["commit"].count == 1
    assert "sql_mutation" not in measured
    for phase in ("history_schema_readiness", "history_active_pointer", "history_message_fetch", "history_message_references",
                  "history_retry_lineage", "history_message_projection"):
        assert measured[phase].count == 1 and measured[phase].failures == 0
    assert page["conversation_id"] == page["active_conversation_id"] == str(cid)
    assert page["pointer_revision"] == pointer.revision
    assert [row["sequence"] for row in page["messages"]] == [4, 5]
    assert [row["sequence"] for row in older["messages"]] == [2, 3]
    assert all(
        row["provenance"]["world_id"] == "world-one" and row["idempotency_key"]
        for row in page["messages"]
    )
    assert archived["messages"] == [
        {
            k: v
            for k, v in row.items()
            if k not in {"revision", "idempotency_key", "provenance", "citation_preview", "authored_references", "reply_object"}
        }
        for row in page["messages"]
    ]
    assert service.get_world_pointer("world-one") == pointer


def test_library_refuses_stale_schema_before_loading_messages(application_state_dsn, monkeypatch):
    from application_state import cli
    from application_state.agent_conversation import repository

    archive(AgentConversationService(), 2, keep_active=True)
    monkeypatch.setattr(cli, "_alembic_head", lambda: "newer-schema")
    monkeypatch.setattr(repository.Conversation, "model_validate",
                        lambda *_: pytest.fail("decoded message owner before checking schema"))
    monkeypatch.setattr(library, "_message_page",
                        lambda *_: pytest.fail("loaded messages before checking schema"))
    with pytest.raises(ApplicationStateMigrationError, match="behind Alembic head"):
        library.read_active_messages("world-one")
    with pytest.raises(ApplicationStateMigrationError, match="behind Alembic head"):
        library.list_library("world-one")


def test_active_message_pointer_and_rows_are_one_snapshot(
    application_state_dsn, monkeypatch
):
    service = AgentConversationService()
    cid = archive(service, 2, keep_active=True)
    read = library._message_page
    successor = []

    def concurrent(conn, *args, **kwargs):
        successor.append(new(service))
        return read(conn, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(library, "_message_page", concurrent)
        old = library.read_active_messages("world-one")
    assert old["conversation_id"] == str(cid) and len(old["messages"]) == 2
    current = library.read_active_messages("world-one")
    assert current["conversation_id"] == str(successor[0]) and current["messages"] == []
    absent = library.read_active_messages("unrelated-world")
    assert (
        absent["conversation_state"] == "absent"
        and absent["messages"] == []
        and absent["pointer_revision"] == 0
    )


def test_retry_history_excludes_unrelated_turns(application_state_dsn):
    service = AgentConversationService()
    cid = archive(service, keep_active=True)
    selected = service.list_turns("world-one", cid)[-1]
    page = library.read_retry_attempts("world-one", cid, selected.turn_id, limit=1)

    assert page["turns"] == []
    assert page["next_before_sequence"] is None
    other = new(service)
    with pytest.raises(ApplicationStateNotFoundError):
        library.read_retry_attempts("world-one", other, selected.turn_id)



def test_retry_history_hydrates_populated_page(application_state_dsn, monkeypatch):
    from application_state.agent_conversation.types import TurnFailure, TurnSubmission
    from tests.application_state.test_agent_conversation_service import _ref, _submitted_intent

    world = "world-one"
    service = AgentConversationService()
    cid = new(service)
    provenance = _provenance().model_copy(update={"surface_id": "build", "primary_work": _ref("build", "draft", "revision")})

    def accept():
        return service.accept_turn(
            TurnSubmission(
                world_id=world,
                conversation_id=cid,
                idempotency_key=uuid4(),
                expected_conversation_revision=service.get_conversation(world, cid).revision,
                user_text="Workshop project",
                provenance=provenance,
                submitted_intent_v1=_submitted_intent(world, "Workshop project", surface_id="build"),
            )
        )

    def interrupt(turn):
        running = service.begin_turn(world, cid, turn.turn_id, expected_revision=turn.revision)
        return service.fail_turn(
            TurnFailure(
                world_id=world,
                conversation_id=cid,
                turn_id=turn.turn_id,
                expected_revision=running.revision,
                failure_code="synthetic_before_dispatch",
            ),
            interrupted=True,
        )

    root = interrupt(accept())
    middle = accept()

    def link(previous, successor, ordinal):
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute(
                """INSERT INTO agent.turn_retry
                   (predecessor_id, successor_id, root_id, world_id, conversation_id,
                    predecessor_revision, ordinal) VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                (previous.turn_id, successor.turn_id, root.turn_id, world, cid,
                 previous.revision, ordinal),
            )

    link(root, middle, 1)
    middle = interrupt(middle)
    selected = accept()
    link(middle, selected, 2)

    page = library.read_retry_attempts(world, cid, selected.turn_id, limit=2)
    assert [row["turn_id"] for row in page["turns"]] == [
        str(root.turn_id), str(middle.turn_id)
    ]
    first = library.read_retry_attempts(world, cid, selected.turn_id, limit=1)
    assert first["turns"] == page["turns"][1:]
    assert first["next_before_sequence"] == middle.sequence
    older = library.read_retry_attempts(
        world, cid, selected.turn_id, limit=1, before_sequence=middle.sequence
    )
    assert older["turns"] == page["turns"][:1]
    assert older["next_before_sequence"] is None

    contexts = [row["retry_context"] for row in page["turns"]]
    assert [context["ordinal"] for context in contexts] == [0, 1]
    assert [context["successor_id"] for context in contexts] == [
        str(middle.turn_id), str(selected.turn_id)
    ]
    assert all(context["reason"] == "inactive" for context in contexts)
    from application_state.agent_conversation import repository, retry

    page_connections = []
    read_page = repository.list_turn_page
    read_contexts = retry.library_contexts

    def track_page(conn, *args, **kwargs):
        page_connections.append(conn)
        return read_page(conn, *args, **kwargs)

    def check_snapshot(conn, *args, **kwargs):
        assert page_connections == [conn]
        assert conn.execute("SHOW transaction_isolation").fetchone() == ("repeatable read",)
        assert conn.execute("SHOW transaction_read_only").fetchone() == ("on",)
        return read_contexts(conn, *args, **kwargs)

    monkeypatch.setattr(repository, "list_turn_page", track_page)
    monkeypatch.setattr(retry, "library_contexts", check_snapshot)
    transcript = library.read_turns(world, cid)
    assert transcript["turns"][:2] == page["turns"]


def test_turn_page_checks_parent_only_when_no_turn_proves_membership(application_state_dsn, monkeypatch):
    from application_state.agent_conversation import repository
    from unittest.mock import Mock

    service = AgentConversationService()
    cid = archive(service, 1)
    lookup = Mock(wraps=repository.get_conversation)
    monkeypatch.setattr(repository, "get_conversation", lookup)
    assert len(library.read_turns("world-one", cid)["turns"]) == 1
    assert len(service.list_turns("world-one", cid, opening=True)) == 1
    lookup.assert_not_called()

    assert service.list_turns("world-one", cid, before_sequence=1) == []
    lookup.assert_called_once()
    with pytest.raises(ApplicationStateNotFoundError):
        library.read_turns("world-two", cid)
    with pytest.raises(ApplicationStateNotFoundError):
        service.list_turns("world-one", uuid4())


def test_transcript_without_build_turns_uses_one_transaction(
    application_state_dsn, monkeypatch,
):
    conversation = archive(AgentConversationService(), 1)

    original_unit_of_work = library.unit_of_work
    transactions = []

    def track_transaction(*args, **kwargs):
        transactions.append(True)
        return original_unit_of_work(*args, **kwargs)

    monkeypatch.setattr(library, "unit_of_work", track_transaction)
    page = library.read_turns("world-one", conversation)
    row, = page["turns"]
    assert row["retry_context"] is None

    empty = library.read_turns("world-one", conversation, before_sequence=1)
    assert empty["turns"] == []
    assert empty["next_before_sequence"] is None
    assert len(transactions) == 2


def test_lightweight_retry_lineage_is_scoped_and_display_only(application_state_dsn):
    from application_state.agent_conversation.types import TurnFailure, TurnSubmission
    from tests.application_state.test_agent_conversation_service import _ref, _submitted_intent

    service = AgentConversationService()
    world = "world-one"
    cid = new(service, world)
    provenance = _provenance(world).model_copy(update={
        "surface_id": "build", "primary_work": _ref("build", "source-one", "2"),
        "supporting_work": [],
    })
    def admit():
        return service.accept_turn(TurnSubmission(
            world_id=world, conversation_id=cid, idempotency_key=uuid4(),
            expected_conversation_revision=service.get_conversation(world, cid).revision,
            user_text="Question", provenance=provenance,
            submitted_intent_v1=_submitted_intent(world, "Question", surface_id="build"),
        ))
    parent = admit()
    running = service.begin_turn(world, cid, parent.turn_id, expected_revision=parent.revision)
    parent = service.fail_turn(TurnFailure(world_id=world, conversation_id=cid,
        turn_id=parent.turn_id, expected_revision=running.revision,
        failure_code="synthetic_before_dispatch"), interrupted=True)
    child = admit()
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""INSERT INTO agent.turn_retry
            (predecessor_id, successor_id, root_id, world_id, conversation_id, predecessor_revision, ordinal)
            VALUES (%s,%s,%s,%s,%s,%s,1)""",
            (parent.turn_id, child.turn_id, parent.turn_id, world, cid, parent.revision))

    old = library.read_active_messages(world)
    assert old["schema"] == "dmb_active_conversation_messages_v4"
    assert all("retry_lineage" not in row for row in old["messages"])
    page = library.read_active_messages(world, retry_lineage=True)
    assert page["schema"] == "dmb_active_conversation_messages_v5"
    rows = {row["turn_id"]: row for row in page["messages"]}
    assert rows[str(parent.turn_id)]["retry_lineage"] == {
        "root_id": str(parent.turn_id), "predecessor_id": None,
        "successor_id": str(child.turn_id), "ordinal": 0,
    }
    assert rows[str(child.turn_id)]["retry_lineage"] == {
        "root_id": str(parent.turn_id), "predecessor_id": str(parent.turn_id),
        "successor_id": None, "ordinal": 1,
    }
    assert "eligible" not in rows[str(parent.turn_id)]["retry_lineage"]
    older = library.read_active_messages(world, limit=1,
        before_sequence=rows[str(child.turn_id)]["sequence"], retry_lineage=True)
    assert older["messages"][0]["retry_lineage"]["successor_id"] == str(child.turn_id)
    assert library.read_active_messages("another-world", retry_lineage=True)["messages"] == []


def test_history_session_reuses_connection_with_independent_snapshot(application_state_dsn, monkeypatch):
    from application_state.agent_conversation import service as sessions

    cid = archive(AgentConversationService(), 2, keep_active=True)
    idle = sessions.IdleTurnConnection()
    read = library._message_page

    def observe(conn, *args, **kwargs):
        assert conn is original
        assert conn.execute("SHOW transaction_isolation").fetchone()["transaction_isolation"] == "repeatable read"
        assert conn.execute("SHOW transaction_read_only").fetchone()["transaction_read_only"] == "on"
        return read(conn, *args, **kwargs)

    monkeypatch.setattr(library, "_message_page", observe)
    try:
        with sessions.reuse_turn_connection(idle=idle):
            with sessions._turn_write() as original:
                assert original.execute("SELECT 1").fetchone() == (1,)
            assert library.read_active_messages("world-one")["conversation_id"] == str(cid)
        with sessions.reuse_turn_connection(idle=idle), sessions._turn_write() as next_read:
            assert next_read is original
            assert next_read.execute("SHOW transaction_read_only").fetchone() == ("off",)
    finally:
        idle.close()
