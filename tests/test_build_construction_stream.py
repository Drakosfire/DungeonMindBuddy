"""Progress is real observation of one command, never a retry/publication owner."""
import asyncio
import json
import threading
from time import monotonic

from fastapi import HTTPException
import pytest

from apps.live_control_server.services import build_construction_stream as stream
from apps.live_control_server.services.agent_turn_http_timing import AgentTurnHttpTiming

TABLE = '| Name | Work |\n| --- | --- |\n| Nia | Lantern \\| repair |\n'


@pytest.mark.parametrize('size', [1, 2, 3, 7, 19, 4096])
def test_decoder_partitions_json_escapes_and_completed_lines(size):
    markdown = TABLE + '| 雪😀 | "Dusk" \\ dawn |'
    raw = json.dumps({'summary':'decoy replacement_markdown', 'nested':{'replacement_markdown':'wrong'},
                      'replacement_markdown':markdown, 'assumptions':['not a table']}, ensure_ascii=True)
    decoder = stream.MarkdownStringProgress()
    observed = []
    for start in range(0, len(raw), size):
        if decoder.feed(raw[start:start+size]):
            observed.append(decoder.markdown)
    assert observed[-1] == markdown
    assert not decoder.invalid
    assert all(markdown.startswith(value) for value in observed)
    assert all(value.endswith('\n') for value in observed[:-1])
    assert len(observed) > 1 if size == 1 else True


def test_decoder_exposes_rows_inside_open_json_string_and_holds_partial_escape():
    decoder = stream.MarkdownStringProgress()
    assert decoder.feed('{"replacement_markdown":"| N |\\n| --- |\\n| A |\\n| B \\u')
    assert decoder.markdown.endswith('| A |\n')
    assert not decoder.feed('D83D')
    assert not decoder.feed('\\uDE')
    assert not decoder.feed('00 |')
    assert decoder.feed('\\n')
    assert decoder.markdown.endswith('| B 😀 |\n')
    assert decoder.in_string


@pytest.mark.parametrize('tail', ['"replacement_markdown":"again"}', '"x":"\\q"}', '"x":"\\uZZZZ"}'])
def test_decoder_flags_invalid_output_without_inventing_rows(tail):
    decoder = stream.MarkdownStringProgress()
    decoder.feed('{"replacement_markdown":"| N |\\n| --- |\\n| A |\\n",')
    saved = decoder.markdown
    decoder.feed(tail)
    assert decoder.invalid and decoder.markdown == saved


def test_one_command_progress_precedes_terminal_and_mailbox_coalesces():
    async def run():
        release = threading.Event()
        calls = []
        def work():
            calls.append(1)
            stream.observe({'sequence':1, 'markdown':'first'})
            release.wait(2)
            for sequence in range(2, 100):
                stream.observe({'sequence':sequence, 'markdown':'next'})
            return {'answer':'saved'}
        response=stream.turn_stream(work, 'turn')
        iterator=response.body_iterator
        first=json.loads((await anext(iterator)).removeprefix('data: '))
        assert first['kind']=='construction' and first['progress']['sequence']==1
        release.set()
        values=[json.loads(frame.removeprefix('data: ')) async for frame in iterator]
        assert values[-1]['kind']=='result' and values[-1]['response']=={'answer':'saved'}
        assert len(calls)==1
        sequences=[v['progress']['sequence'] for v in values if v['kind']=='construction']
        assert sequences[-1]==99 and sequences==sorted(set(sequences))
        for task in tuple(stream._running):
            await task
        await asyncio.sleep(0)
        assert not stream._running
    asyncio.run(run())


def test_mailbox_bounds_callbacks_before_event_loop_dispatch(monkeypatch):
    async def run():
        loop = asyncio.get_running_loop()
        original = loop.call_soon_threadsafe
        held = []
        emitted = threading.Event()
        def schedule(callback, *args, **kwargs):
            if isinstance(getattr(callback, '__self__', None), asyncio.Event):
                held.append((callback, args, kwargs))
                return None
            return original(callback, *args, **kwargs)
        monkeypatch.setattr(loop, 'call_soon_threadsafe', schedule)
        assembled = []
        def snapshot(sequence):
            assembled.append(sequence)
            return {'sequence': sequence, 'markdown': 'x' * sequence}

        def work():
            for sequence in range(1, 1001):
                stream.observe_deferred(lambda sequence=sequence: snapshot(sequence))
            emitted.set()
            return {'answer': 'saved'}
        iterator = stream.turn_stream(work, 'turn').body_iterator
        first = asyncio.create_task(anext(iterator))
        assert await asyncio.to_thread(emitted.wait, 2)
        for task in tuple(stream._running):
            await task
        assert assembled == []
        assert len(held) == 1
        callback, args, kwargs = held.pop()
        original(callback, *args, **kwargs)
        frame = json.loads((await first).removeprefix('data: '))
        assert assembled == [1000]
        assert frame['progress'] == {'sequence': 1000, 'markdown': 'x' * 1000}
        rest = [json.loads(value.removeprefix('data: ')) async for value in iterator]
        assert rest == [{'schema': 'dmb_build_turn_stream_v1', 'client_turn_id': 'turn',
                         'kind': 'result', 'response': {'answer': 'saved'}}]
        assert not held
    asyncio.run(run())


def test_disconnect_retires_only_delivery_and_the_command_finishes():
    async def run():
        release=threading.Event();finished=threading.Event();calls=[]
        def work():
            calls.append(1);stream.observe({'sequence':1})
            release.wait(2)
            stream.observe({'sequence':2});finished.set()
            return {'answer':'durably saved'}
        iterator=stream.turn_stream(work,'turn').body_iterator
        await anext(iterator)
        await iterator.aclose()
        assert not finished.is_set()
        release.set()
        assert await asyncio.to_thread(finished.wait,2)
        for task in tuple(stream._running):
            await task
        await asyncio.sleep(0)
        assert calls==[1] and not stream._running
    asyncio.run(run())


def test_failed_terminal_send_leaves_delivery_end_unobserved():
    async def run():
        timing = AgentTurnHttpTiming(monotonic())
        calls = []

        def work():
            calls.append(1)
            return {"answer": "durably saved"}

        async def send(message):
            if message["type"] == "http.response.body":
                assert b'"answer": "durably saved"' in message["body"]
                raise OSError("observer disconnected")

        response = stream.turn_stream(work, "turn", timing=timing)
        with pytest.raises(OSError, match="observer disconnected"):
            await response.stream_response(send)
        await response.body_iterator.aclose()

        offsets = timing.offsets_ms
        assert offsets["stream_terminal_enqueued"] <= offsets["stream_terminal_frame_start"]
        assert offsets["stream_terminal_frame_end"] <= offsets["stream_terminal_delivery_start"]
        assert "stream_terminal_delivery_end" not in offsets
        assert calls == [1]

    asyncio.run(run())


@pytest.mark.parametrize('error',[HTTPException(409,detail={'code':'stale'}), ValueError('private detail')])
def test_transport_error_is_one_safe_terminal_not_an_automatic_retry(error):
    async def run():
        calls=[]
        def work():
            calls.append(1);raise error
        values=[json.loads(frame.removeprefix('data: ')) async for frame in stream.turn_stream(work,'turn').body_iterator]
        assert len(values)==1 and values[0]['kind']=='error' and calls==[1]
        assert values[0]['status']==(409 if isinstance(error,HTTPException) else 500)
        assert 'private detail' not in json.dumps(values)
    asyncio.run(run())


def test_stream_route_authenticates_before_starting_owned_execution(monkeypatch):
    import httpx
    from fastapi import FastAPI
    from types import SimpleNamespace
    from apps.live_control_server.routes import agent
    from tests.test_agent_turn_route import _payload

    app=FastAPI();app.include_router(agent.router)
    calls=[]
    def execute(body, request):
        calls.append(body.turn_id)
        stream.observe({'sequence':1})
        if activity := stream.activity_sink.get():
            activity()
        stream.observe_retrieval({'stage':'native_retrieval'})
        reply = stream.reply_sink.get()
        if reply is not None:
            reply(None)
            reply("Answer")
        return {'answer':'saved'}
    monkeypatch.setattr(agent,'_execute_agent_turn',execute)
    monkeypatch.setattr(agent,'enforce_native_graph_gm',lambda request:SimpleNamespace(subject='test'))
    payload={**_payload(), 'surface':{'surface_id':'build','instance_id':'build-test'},
        'owner_scope':{'kind':'world','world_id':'world'},
        'primary_work':{'kind':'build','object_id':'doc','expected_revision':1,'expected_content_sha256':'a'*64},
        'client_work_state':'saved_clean'}
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as client:
            response=await client.post('/agent/turn',json=payload,headers={'accept':'text/event-stream'})
            assert response.status_code==200, response.text
            frames=[json.loads(line[6:]) for line in response.text.splitlines() if line.startswith('data: ')]
            assert frames[-1]['kind']=='result' and calls==[payload['turn_id']]
            assert [frame["kind"] for frame in frames] == ["construction", "result"]
            enabled = await client.post('/agent/turn', json=payload,
                headers={'accept': 'text/event-stream', 'x-buddy-reply-stream': '1', 'x-buddy-retrieval-stream': '1', 'x-buddy-activity-stream': '1'})
            assert enabled.status_code == 200
            frames = [json.loads(line[6:]) for line in enabled.text.splitlines() if line.startswith('data: ')]
            assert [frame["kind"] for frame in frames if frame["kind"] != "retrieval_trail"] == [
                "construction", "activity_available", "reply_context_ready", "reply_text", "result",
            ]
            assert [f["frames"] for f in frames if f["kind"] == "retrieval_trail"] == [[{"sequence": 1, "stage": "native_retrieval"}]]
            def deny(_):
                raise HTTPException(403,detail='forbidden')
            monkeypatch.setattr(agent,'enforce_native_graph_gm',deny)
            refused=await client.post('/agent/turn',json=payload,headers={'accept':'text/event-stream'})
            assert refused.status_code==403 and len(calls)==2
    asyncio.run(run())


@pytest.mark.parametrize('surface', ['plan', 'play'])
@pytest.mark.parametrize('wants_prose', [False, True])
def test_discussion_surfaces_can_opt_into_reply_frames_without_construction(monkeypatch, wants_prose, surface):
    from starlette.requests import Request
    from apps.live_control_server.routes import agent
    from tests.test_agent_turn_route import _payload, _play_turn_payload

    monkeypatch.setattr(agent, "_chat_turn_principal", lambda body, request: None)
    monkeypatch.setattr(stream, "turn_stream", lambda execute, turn_id, **options: options)
    payload = {
        **_payload(), "surface": {"surface_id": "plan", "instance_id": "plan-test"},
        "owner_scope": {"kind": "world", "world_id": "world"},
        "primary_work": {"kind": "plan", "object_id": "plan", "expected_revision": 1,
                         "expected_revision_n": 1, "expected_content_sha256": "a" * 64},
        "client_work_state": "saved_clean",
    }

    body = agent.AgentTurnRequest.model_validate(payload if surface == "plan" else _play_turn_payload())
    headers = [(b"accept", b"text/event-stream"), (b"x-buddy-retrieval-stream", b"1")]
    if wants_prose:
        headers.append((b"x-buddy-reply-stream", b"1"))
    options = agent.post_agent_turn(body, Request({"type": "http", "headers": headers}))
    assert options["include_reply"] is wants_prose
    assert options["include_retrieval"] is True
    assert options["include_construction"] is False


def test_opt_in_reply_text_is_ordered_and_does_not_replace_construction_or_result():
    async def run():
        release = threading.Event()

        def work():
            stream.observe({"sequence": 1})
            if activity := stream.activity_sink.get():
                activity(stream.DocumentActivity("plan", "world", "conversation", "document", "key", "durable"))
            reply = stream.reply_sink.get()
            if reply is not None:
                reply(None)
                reply("A lantern")
                release.wait(2)
                reply(" lights the path.")
            return {"answer": "The canonical saved reply", "citations": ["saved"]}

        def parse(frame):
            return json.loads(frame.removeprefix("data: "))

        old = [parse(frame) async for frame in stream.turn_stream(work, "turn").body_iterator]
        assert [frame["kind"] for frame in old] == ["construction", "result"]

        reader = stream.turn_stream(work, "turn", include_reply=True, include_activity=True).body_iterator
        first = [parse(await asyncio.wait_for(anext(reader), 2)) for _ in range(4)]
        assert [frame["kind"] for frame in first] == ["construction", "activity_available", "reply_context_ready", "reply_text"]
        assert first[1]["claim"] == dict(surface="plan", world_id="world", conversation_id="conversation",
            document_id="document", idempotency_key="key", turn_id="durable")
        assert first[3]["sequence"] == 1 and first[3]["text"] == "A lantern"
        release.set()
        rest = [parse(frame) async for frame in reader]
        assert [(frame["kind"], frame.get("sequence")) for frame in rest] == [
            ("reply_text", 2), ("result", None),
        ]
        assert rest[0]["text"] == " lights the path."
        assert rest[1]["response"] == {"answer": "The canonical saved reply", "citations": ["saved"]}

    asyncio.run(run())


@pytest.mark.parametrize("failed", [False, True])
@pytest.mark.parametrize("phased", [False, True])
def test_guarded_sdk_projects_only_the_assistant_final_answer_item(failed, phased):
    import httpx
    from generationengine import GenerationClient, GenerationEngineError, TextRequest
    from generationengine.text_dispatch import TextDispatchGate
    from apps.live_control_server.services.build_reply_writer import BuildAnswerObserver, generate_build_reply
    from apps.live_control_server.services.plan_jev_writer import PlanWriterProvider

    commentary = '{"answer_segments":[{"text":"Private commentary"}]}'
    chunks = ['{"answer_segments":[{"text":"The lantern', ' lit the gate."}]}']
    model = "gpt-6-luna"
    answer = dict(type="message", role="assistant", id="answer", status="in_progress",
                  phase="final_answer", content=[])
    comment = dict(type="message", role="assistant", id="comment", status="in_progress",
                   phase="commentary", content=[])
    if not phased:
        answer.pop("phase")
    output = [
        {**item, "status": "completed", "content": [
            {"type": "output_text", "text": text, "annotations": []},
        ]}
        for item, text in ([(comment, commentary)] if phased else []) + [(answer, "".join(chunks))]
    ]

    async def run():
        observed = []
        previews = []
        lifecycle = []
        requests = []

        class Events(httpx.AsyncByteStream):
            async def __aiter__(self):
                frames = [
                    ("response.output_item.added", dict(item=comment, output_index=0)),
                    ("response.output_text.delta", dict(item_id="comment", output_index=0,
                                                       content_index=0, delta=commentary)),
                    ("response.output_item.added", dict(item=answer, output_index=1)),
                    *[("response.output_text.delta", dict(item_id="answer", output_index=1,
                                                         content_index=0, delta=text)) for text in chunks],
                ]
                if not phased:
                    frames = frames[2:]
                for index, (kind, fields) in enumerate(frames):
                    if kind == "response.output_item.added" and fields["item"]["id"] == "answer":
                        assert not deltas
                    yield ("data: " + json.dumps(dict(type=kind, sequence_number=index, **fields))
                           + "\n\n").encode()
                assert observed == (["The lantern", " lit the gate."] if phased else [])
                assert previews == ([0] if phased else [])
                if not failed:
                    result = dict(id="rsp", object="response", created_at=1, status="completed",
                                  model=model, output=output)
                    yield ("data: " + json.dumps(dict(type="response.completed",
                                                       sequence_number=len(frames), response=result))
                           + "\n\n").encode()

        async def authorize(prepared):
            assert json.loads(prepared.body)["stream"] is True
            lifecycle.append("authorized")
            return True

        async def record(event):
            lifecycle.append(event.outcome)
            return True

        def handle(request):
            requests.append(request)
            return httpx.Response(200, headers={"content-type": "text/event-stream"}, stream=Events())

        deltas = []
        preview = BuildAnswerObserver(observed.append, first_preview=lambda: previews.append(len(observed)),
                                      first_answer_delta=lambda: deltas.append(len(observed)))
        provider = PlanWriterProvider(api_key="synthetic", transport=httpx.MockTransport(handle),
            dispatch_gate=TextDispatchGate(authorize, record),
            sdk_event_observer=preview)
        client = GenerationClient(text_providers={"openai": provider})
        schema = {
            "type": "object", "additionalProperties": False, "required": ["answer_segments"],
            "properties": {"answer_segments": {"type": "array", "items": {
                "type": "object", "additionalProperties": False, "required": ["text"],
                "properties": {"text": {"type": "string"}},
            }}},
        }
        request = TextRequest(provider="openai", model=model, json_schema=schema, schema_name="reply_test",
                              user_prompt='[{"role":"user","content":"Test"}]',
                              max_transport_retries=0, max_conformance_retries=0)
        try:
            if failed:
                with pytest.raises(GenerationEngineError):
                    await generate_build_reply(client, request)
                assert provider.actual_response is None
            else:
                result = await generate_build_reply(client, request)
                assert result.text == "".join(chunks)
                selected = provider.consume_completed_text(provider.actual_response, model)
                assert selected == result.text
                preview.normalized("The lantern lit the gate.")
                preview.normalized("The lantern lit the gate.")
            assert len(requests) == 1 and lifecycle[:2] == ["authorized", "sending"]
            expected = [] if failed and not phased else ["The lantern lit the gate."]
            assert observed == (["The lantern", " lit the gate."] if phased else expected)
            assert previews == ([0] if observed else [])
            assert deltas == ([0] if phased else [])
        finally:
            await client.aclose()

    asyncio.run(run())

@pytest.mark.parametrize('enabled', [False, True])
def test_retrieval_trail_is_opt_in_ordered_and_bounded(enabled):
    def work():
        stream.observe_retrieval({'stage': 'native_retrieval'})
        for i in range(100):
            stream.observe_retrieval({'stage': 'hop', 'from_id': str(i), 'to_id': str(i + 1)})
        return {'status': 'complete'}

    async def run():
        response = stream.turn_stream(work, 'turn', include_retrieval=enabled)
        events = [json.loads(item.removeprefix('data: ')) async for item in response.body_iterator]
        assert events[-1]['kind'] == 'result'
        assert events[-1]['response'] == {'status': 'complete'}
        frames = [frame for event in events if event['kind'] == 'retrieval_trail' for frame in event['frames']]
        if not enabled:
            assert frames == []
        else:
            assert [frame['sequence'] for frame in frames] == list(range(1, 41))
            assert frames[0]['stage'] == 'native_retrieval'
            assert [frame['from_id'] for frame in frames[1:]] == [str(i) for i in range(39)]
    asyncio.run(run())


def test_issued_saved_source_reads_stream_without_leaking_the_search_query():
    from apps.live_control_server.services.native_retrieval_activity import announce_source_search, observed_native_source_reads

    def work():
        announce_source_search()
        list(observed_native_source_reads((('section-handle', object(), 'Session 6 recap'),)))
        return {'status': 'complete'}

    async def run():
        response = stream.turn_stream(work, 'turn', include_retrieval=True)
        events = [json.loads(item.removeprefix('data: ')) async for item in response.body_iterator]
        assert [frame for event in events if event['kind'] == 'retrieval_trail' for frame in event['frames']] == [
            {'sequence': 1, 'stage': 'source', 'operation': 'search', 'label': None},
            {'sequence': 2, 'stage': 'source', 'operation': 'read', 'label': 'Session 6 recap'},
        ]
        assert events[-1]['kind'] == 'result'

    asyncio.run(run())


def test_retrieval_observer_failure_cannot_interrupt_reply():
    def reject(_):
        raise RuntimeError('observer unavailable')

    token = stream.retrieval_sink.set(reject)
    try:
        stream.observe_retrieval({'stage': 'native_retrieval'})
    finally:
        stream.retrieval_sink.reset(token)


def test_native_discovery_projects_only_recorded_endpoints_and_short_labels():
    from types import SimpleNamespace as Row

    query = Row(
        object_matches=[Row(entity_id='start', label='Caelynn'), Row(entity_id='unrelated', label='Omitted')],
        matches=[Row(statement_id='event', label='Entered the duel')],
        assertion_matches=[Row(subject_entity_id='clerk', label='Mossglade · approved entry')],
        discovery_hops=[Row(from_node_id='start', to_node_id='event',
            predicate='dungeonbuddy:about', predicate_direction='incoming'),
            Row(from_node_id='event', to_node_id='clerk')],
    )
    frames = []
    token = stream.retrieval_sink.set(frames.append)
    try:
        stream.observe_native_discovery(query)
    finally:
        stream.retrieval_sink.reset(token)

    assert frames == [
        {'stage': 'hop', 'from_id': 'start', 'to_id': 'event', 'from_label': 'Caelynn',
         'to_label': 'Entered the duel', 'predicate': 'dungeonbuddy:about', 'predicate_direction': 'incoming'},
        {'stage': 'hop', 'from_id': 'event', 'to_id': 'clerk', 'from_label': 'Entered the duel', 'to_label': 'Mossglade'},
    ]


def test_world_discovery_starts_a_trail_only_for_recorded_hops():
    from types import SimpleNamespace as Row

    frames = []
    token = stream.retrieval_sink.set(frames.append)
    try:
        stream.observe_native_discovery(None, start_trail=True)
        stream.observe_native_discovery(Row(discovery_hops=[]), start_trail=True)
        assert not frames
        query = Row(object_matches=[], matches=[], assertion_matches=[],
                    discovery_hops=[Row(from_node_id='a', to_node_id='b')])
        stream.observe_native_discovery(query, start_trail=True)
    finally:
        stream.retrieval_sink.reset(token)
    assert [frame['stage'] for frame in frames] == ['native_retrieval', 'hop']


def test_live_discovery_attaches_context_only_once_and_only_for_its_own_query():
    from types import SimpleNamespace as Row

    query = Row(object_matches=[], matches=[], assertion_matches=[], discovery_hops=[
        Row(from_node_id='root', to_node_id='first'), Row(from_node_id='root', to_node_id='second'),
    ])
    sample = {'revision_id': 'exact-revision', 'nodes': [], 'links': []}
    frames = []
    token = stream.retrieval_sink.set(frames.append)
    try:
        stream.observe_native_discovery(query, context=Row(query=Row(), replay_neighborhood=lambda: sample))
        stream.observe_native_discovery(query, context=Row(query=query, replay_neighborhood=lambda: sample))
    finally:
        stream.retrieval_sink.reset(token)

    assert [frame.get('neighborhood') for frame in frames] == [None, None, sample, None]


def test_live_discovery_defers_unresolved_names_until_after_publishing_hops(monkeypatch):
    from types import SimpleNamespace as Row
    from apps.live_control_server.services import retrieval_hop_names

    frames, jobs = [], []
    query = Row(object_matches=[Row(entity_id='root', label='Caelynn')], matches=[],
        assertion_matches=[Row(subject_entity_id='target', label='Unnamed object 2 · attacks')],
        discovery_hops=[Row(from_node_id='root', to_node_id='target')])
    context = Row(query=query)
    def load(actual_context, nodes):
        assert actual_context is context
        assert nodes == ('target',)
        return {'labels': {'target': 'Red gnat swarm'}, 'kinds': {'target': 'dungeonbuddy:character'}}
    monkeypatch.setattr(retrieval_hop_names, 'read_retrieval_hop_names', load)
    token = stream.retrieval_sink.set(frames.append)
    names_token = stream.retrieval_names_sink.set(jobs.append)
    try:
        stream.observe_native_discovery(query, context=context)
    finally:
        stream.retrieval_names_sink.reset(names_token)
        stream.retrieval_sink.reset(token)
    assert [frame['stage'] for frame in frames] == ['hop']
    assert len(jobs) == 1
    assert jobs[0]() == {'labels': {'target': 'Red gnat swarm'}, 'kinds': {'target': 'dungeonbuddy:character'}}


def test_slow_live_names_do_not_hold_the_terminal_reply():
    started = threading.Event()
    released = threading.Event()
    finished = threading.Event()

    def load_names():
        started.set()
        try:
            released.wait(timeout=3)
            return {'target': 'Mossglade'}
        finally:
            finished.set()

    def execute():
        stream.retrieval_names_sink.get()(load_names)
        assert started.wait(timeout=2)
        return {'answer': 'saved'}

    async def run():
        response = stream.turn_stream(execute, 'slow-names', include_retrieval=True)
        return [json.loads(frame[6:]) async for frame in response.body_iterator if frame.startswith('data: ')]

    try:
        result = asyncio.run(asyncio.wait_for(run(), timeout=2))
        assert [event['kind'] for event in result] == ['result']
        assert started.is_set() and not released.is_set()
    finally:
        released.set()
        assert finished.wait(timeout=2)


def test_hop_names_require_the_exact_world_revision_and_subject():
    from types import SimpleNamespace as Row
    from dungeonmind.application.vnext.records import ParsedLiteralValue, ParsedTermRefValue
    from apps.live_control_server.services.retrieval_hop_names import admitted_hop_names

    row = Row(identity=Row(entity_id='target', space_id='world', revision_id='pinned'),
        found=True, completeness=Row(status='complete'), assertions=[
            Row(subject_entity_id='target', predicate='dnd5e:name', value=ParsedLiteralValue('Mossglade', '""')),
            Row(subject_entity_id='different', predicate='dnd5e:name', value=ParsedLiteralValue('Other name', '""')),
            Row(subject_entity_id='target', predicate='dnd5e:classification', value=ParsedTermRefValue('dungeonbuddy:character')),
        ])
    assert admitted_hop_names((row,), ('target',), world_id='world', revision_id='pinned') == {
        'labels': {'target': 'Mossglade'}, 'kinds': {'target': 'dungeonbuddy:character'},
    }
    with pytest.raises(ValueError, match='pinned identity'):
        admitted_hop_names((row,), ('target',), world_id='world', revision_id='newer')


def test_pruning_projects_bounded_actual_exclusions_only():
    from types import SimpleNamespace as Row

    from application_state.agent_conversation.jev_retrieval_contract import retrieval_exclusions_for_replay

    candidates = [Row(kind='object', handle=f'entity:{i}', label='x' * 200) for i in range(10)]
    candidates.append(Row(kind='object', handle='included', label='Keep me'))
    answers = {f'candidate_{i}': Row(selected='exclude') for i in range(10)}
    answers['candidate_10'] = Row(selected='include')
    frames = []
    token = stream.retrieval_sink.set(frames.append)
    try:
        stream.observe_retrieval_exclusions(
            retrieval_exclusions_for_replay(Row(candidates=candidates), Row(answers=answers)))
        stream.observe_retrieval_exclusions(None)
    finally:
        stream.retrieval_sink.reset(token)

    assert frames == [{'stage': 'pruning', 'total': 10, 'labels': ['x' * 128] * 8}]


def test_pruning_without_opt_in_skips_candidate_projection():
    class NoCandidateAccess:
        @property
        def total(self):
            accesses.append('total')
            return 1

    accesses = []
    stream.observe_retrieval_exclusions(NoCandidateAccess())
    assert accesses == []


@pytest.mark.parametrize('surface', ['plan', 'play'])
def test_world_retrieval_route_is_opt_in_and_conversation_authorized(monkeypatch, surface):
    import httpx
    from fastapi import FastAPI
    from apps.live_control_server.routes import agent
    from tests.test_agent_turn_route import _payload, _play_turn_payload

    app = FastAPI()
    app.include_router(agent.router)
    calls = []
    authorized = True

    def authorize(body, request):
        if not authorized:
            raise HTTPException(403, detail='forbidden')

    def execute(body, request):
        calls.append(body.turn_id)
        stream.observe({'sequence': 1})
        stream.observe_retrieval({'stage': 'native_retrieval'})
        assert (stream.reply_sink.get() is not None) == ('x-buddy-reply-stream' in request.headers)
        if activity := stream.activity_sink.get():
            activity()
        return {'answer': 'saved'}

    monkeypatch.setattr(agent, '_chat_turn_principal', authorize)
    monkeypatch.setattr(agent, '_execute_agent_turn', execute)
    payload = _play_turn_payload() if surface == 'play' else {
        **_payload(), 'surface': {'surface_id': 'plan', 'instance_id': 'plan-main'},
        'owner_scope': {'kind': 'world', 'world_id': 'managed-world-1'},
        'primary_work': {'kind': 'plan', 'object_id': 'plan-1', 'expected_revision': 7,
                         'expected_revision_n': 3, 'expected_content_sha256': 'a' * 64},
        'client_work_state': 'saved_clean', 'plan_context_policy': {'policy': 'auto_plan_world'},
    }

    async def run():
        nonlocal authorized
        headers = {'accept': 'text/event-stream', 'x-buddy-retrieval-stream': '1', 'x-buddy-reply-stream': '1', 'x-buddy-activity-stream': '1'}
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            legacy = await client.post('/agent/turn', json=payload)
            assert legacy.json() == {'answer': 'saved'}
            unsolicited = await client.post('/agent/turn', json=payload, headers={'accept': 'text/event-stream'})
            assert unsolicited.status_code == 422
            enabled = await client.post('/agent/turn', json=payload, headers=headers)
            assert enabled.status_code == 200
            frames = [json.loads(line[6:]) for line in enabled.text.splitlines() if line.startswith('data: ')]
            assert [frame['kind'] for frame in frames if frame['kind'] != 'activity_available'] == ['retrieval_trail', 'result']
            assert sum(frame['kind'] == 'activity_available' for frame in frames) == int(surface == 'plan')
            assert frames[-1]['response'] == legacy.json()
            authorized = False
            refused = await client.post('/agent/turn', json=payload, headers=headers)
            assert refused.status_code == 403
            assert calls == [payload['turn_id']] * 2

    asyncio.run(run())


@pytest.mark.parametrize('mode', ['no_graph', 'require_graph', 'rejected_start'])
def test_plan_trail_observes_only_the_admitted_fresh_graph_entry(monkeypatch, mode):
    from types import SimpleNamespace as Row
    from apps.live_control_server.services import agent_turn_service
    from apps.live_control_server.services.plan_graph_need_dispatch import settle_graph_need

    actions = []
    frames = []

    def commit(_name, *, action, **_fields):
        actions.append(action)
        if mode == 'rejected_start' and action == 'start':
            raise ValueError('Rejected start')
        return fence.turn

    monkeypatch.setattr(agent_turn_service, '_require_fresh_execution_append', lambda turn: turn)
    fence = Row(turn=Row(graph_context_execution=Row(events=[])), commit=commit)
    adapter = Row(fence=fence, native_source_authority=None)
    query = Row(object_matches=[], matches=[], assertion_matches=[],
                discovery_hops=[Row(from_node_id='a', to_node_id='b')])

    def acquire():
        assert actions == ['authorize', 'start']
        assert [frame['stage'] for frame in frames] == ['intent', 'native_retrieval']
        return Row(query=query), query

    def observe(frame):
        if frame['stage'] == 'hop':
            assert actions[-1] == 'settle'
        frames.append(frame)

    token = stream.retrieval_sink.set(observe)
    try:
        choice = 'no_graph' if mode == 'no_graph' else 'require_graph'
        if mode == 'rejected_start':
            with pytest.raises(ValueError, match='Rejected start'):
                settle_graph_need(adapter, Row(choice=choice, parent=Row(exclusion_guidance_version='v2')), prepare_graph=acquire)
        else:
            settle_graph_need(adapter, Row(choice=choice, parent=Row(exclusion_guidance_version='v2')), prepare_graph=acquire)
    finally:
        stream.retrieval_sink.reset(token)

    assert [frame['stage'] for frame in frames] == (
        ['intent', 'native_retrieval', 'hop'] if mode == 'require_graph' else [])


@pytest.mark.parametrize('mode', ['read_source', 'clarify_request', 'rejected_start'])
def test_play_trail_observes_the_actual_source_owner(monkeypatch, mode):
    from types import SimpleNamespace as Row
    from uuid import uuid4
    from application_state.agent_conversation.native_context import NativePlayWorldPendingV1
    from apps.live_control_server.services import agent_turn_service
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
    from tests.test_surface_native_execution import component

    receipt, _ = component('play')
    pending = NativePlayWorldPendingV1(managed_world_id='world', question='What happened?')
    events = []
    frames = []

    def append(_name, _key, event):
        if mode == 'rejected_start':
            raise ValueError('Rejected start')
        events.append(event)
        return fence.turn

    monkeypatch.setattr(agent_turn_service, '_require_fresh_execution_append', lambda turn: turn)
    fence = Row(turn=Row(graph_context_receipt=Row(native_query=pending)), append=append)

    def acquire():
        assert events[-1].kind == 'native_play_source_started_v1'
        assert [frame['stage'] for frame in frames] == ['intent', 'native_retrieval']
        return None, receipt.native_query, None, receipt.source_authority

    adapter = Row(fence=fence, _broker_execution=lambda: Row(events=events), request=Row(world_question=False), prepare_deferred_discussion_query=acquire)
    intent = Row(event_id=uuid4(), requested_work='clarify_request' if mode == 'clarify_request' else 'read_source',
                 defers_source_reads=mode == 'clarify_request')
    token = stream.retrieval_sink.set(frames.append)
    try:
        if mode == 'rejected_start':
            with pytest.raises(ValueError, match='Rejected start'):
                PlanJevDriver._prepare_discussion_source(Row(adapter=adapter), intent, ())
        else:
            PlanJevDriver._prepare_discussion_source(Row(adapter=adapter), intent, ())
    finally:
        stream.retrieval_sink.reset(token)

    if mode == 'read_source':
        assert frames[0]['selected'] == 'read_source'
        assert events[-1].kind == 'native_play_source_settled_v1'
    else:
        assert not frames and not events


def test_quiet_stream_keeps_delivery_open_without_an_extra_turn(monkeypatch):
    monkeypatch.setattr(stream, '_STREAM_HEARTBEAT_SECONDS', .01)
    release = threading.Event()
    executions = []

    def execute():
        executions.append(True)
        assert release.wait(timeout=3)
        return {'answer': 'saved'}

    async def run():
        response = stream.turn_stream(execute, 'quiet', include_retrieval=True)
        frames = response.body_iterator
        try:
            assert await anext(frames) == ': keepalive\n\n'
            assert await anext(frames) == ': keepalive\n\n'
            release.set()
            async for frame in frames:
                if frame.startswith('data: '):
                    assert json.loads(frame[6:])['response'] == {'answer': 'saved'}
                    break
            else:
                pytest.fail('Terminal reply was lost')
        finally:
            release.set()
            await frames.aclose()
        assert executions == [True]

    asyncio.run(run())


def test_first_answer_delta_precedes_prose_and_survives_timing_failure():
    from apps.live_control_server.services.build_reply_writer import BuildAnswerObserver

    seen = []

    def broken_mark():
        seen.append("delta")
        raise RuntimeError("timing unavailable")

    observer = BuildAnswerObserver(seen.append, first_answer_delta=broken_mark,
                                   first_preview=lambda: seen.append("preview"))
    observer.delta("")
    assert not seen
    observer.delta('{"answer_segments":[')
    assert seen == ["delta"]
    observer.delta('{"text":"Lantern"}]}')
    observer.normalized("Lantern")
    assert seen == ["delta", "preview", "Lantern"]


def test_normalized_preview_never_replays_partial_prose_or_breaks_delivery():
    from types import SimpleNamespace
    from apps.live_control_server.services.build_reply_writer import BuildAnswerObserver

    seen = []
    observer = BuildAnswerObserver(seen.append)
    observer(SimpleNamespace(type="response.output_item.added", output_index=0,
        item=SimpleNamespace(type="message", role="assistant", id="one", phase="final_answer")))
    observer(SimpleNamespace(type="response.output_text.delta", item_id="one", output_index=0,
        delta='{"answer_segments":[{"text":"Partial'))
    observer.normalized("Partial answer")
    assert seen == ["Partial"]

    def disconnected(text):
        seen.append(text)
        raise RuntimeError("closed")

    observer = BuildAnswerObserver(disconnected)
    observer.normalized("Selected")
    observer.normalized("Selected")
    assert seen == ["Partial", "Selected"]


@pytest.mark.parametrize("outcome", ["read", "missing", "disconnect", "placement", "no_editor", "composed", "build", "no_build"])
def test_bound_draft_reply(monkeypatch, outcome):
    from concurrent.futures import Future
    from types import SimpleNamespace
    from uuid import uuid4
    import httpx
    from fastapi import FastAPI, Request
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services.discussion_draft import draft_sink
    from tests.test_agent_turn_route import _payload

    app = FastAPI()
    app.include_router(agent.router, prefix="/api/live")
    actor = SimpleNamespace(subject="owner", role="gm", auth_method="local_operator")
    monkeypatch.setattr(agent, "enforce_native_graph_gm", lambda request: actor)
    turn = uuid4()
    received = Future()
    placement = outcome in ("placement", "no_editor", "composed")
    from apps.live_control_server.services.discussion_draft import AdventureTarget, BuildTarget
    build = outcome in ("build", "no_build")
    surface = "build" if build else "plan"
    target = (BuildTarget if build else AdventureTarget)(conversation_id=uuid4(), pointer_revision=4, document_id=str(uuid4()),
                             revision=3, content_sha256="a"*64)

    def execute(body, request):
        reply = Future()
        draft_sink.get().call_soon_threadsafe(reply, "world-a", turn, 1, surface, "original",
            **({"purpose": f"{surface}_authoring", "target": target} if placement or build else {}))
        received.set_result(reply)
        return {"answer": "saved" if reply.result(timeout=3) else "continued"}

    monkeypatch.setattr(agent, "_execute_agent_turn", execute)
    body = agent.AgentTurnRequest.model_validate({
        **_payload(), "surface": {"surface_id": surface, "instance_id": "original"},
        "owner_scope": {"kind": "world", "world_id": "world-a"},
        "graph_request": {"mode": "world", "world_id": "world-a", "campaign_id": None, "revision_pin": None,
                          "focus": {"kind": "none", "campaign_id": None, "session_id": None}},
    })
    headers = [(b"accept", b"text/event-stream"), (b"x-buddy-retrieval-stream", b"1"),
               (b"x-buddy-draft-stream", b"1")]
    request = Request({"type": "http", "headers": headers, "app": app, "method": "POST",
                       "path": "/api/live/agent/turn", "query_string": b""})

    async def run():
        response = await asyncio.to_thread(agent.post_agent_turn, body, request)
        events = response.body_iterator
        frame = json.loads((await anext(events)).removeprefix("data: "))
        assert frame.pop("kind") == "draft_requested"
        assert frame.pop("world_id") == "world-a"
        assert frame.pop("schema") == "dmb_build_turn_stream_v1"
        assert frame["turn_id"] == str(turn) and frame["client_turn_id"] == body.turn_id
        frame["draft"] = None if outcome == "missing" else dict(
            title="Private", text="Only this writer", selection="", truncated=False)
        if placement:
            from application_state.agent_conversation.types import world_turn_key
            from application_state.agent_conversation.plan_authoring import PlanAuthoringCaptureV1
            from tests.application_state.test_plan_authoring import capture_payload
            from tests.application_state.test_plan_contextual_targets import composed_snapshot
            from tests.application_state.test_plan_placement import complete_paragraph_only_catalog

            assert frame.pop("target") == target.model_dump(mode="json")
            assert frame.pop("idempotency_key") == str(world_turn_key("world-a", body.turn_id))
            assert frame["purpose"] == "plan_authoring"
            assert "draft_markdown" not in frame
            frame["draft"] = None

            def payload(**changes):
                capture = (composed_snapshot(selected=True) if outcome == "composed"
                           else PlanAuthoringCaptureV1.model_validate(capture_payload()))
                capture = capture.model_copy(update=dict(world_id="world-a", document_id=target.document_id,
                    expected_pointer_revision=4, conversation_id=target.conversation_id,
                    idempotency_key=world_turn_key("world-a", body.turn_id)) | changes)
                catalog = None if outcome == "composed" else complete_paragraph_only_catalog(capture)
                return {"capture": capture.model_dump(mode="json", by_alias=True),
                        "catalog": catalog.model_dump(mode="json", by_alias=True) if catalog else None}

            frame["authoring"] = None if outcome == "no_editor" else payload()
        if build:
            from hashlib import sha256
            from application_state.agent_conversation.types import world_turn_key

            assert frame.pop("target") == target.model_dump(mode="json")
            assert frame["purpose"] == "build_authoring"
            key = frame.pop("idempotency_key")
            assert key == str(world_turn_key("world-a", body.turn_id))
            text = "A copper lamp."
            basis = dict(world_id="world-a", document_id=target.document_id, registry_revision=target.revision,
                         content_sha256=target.content_sha256, draft_sha256=sha256(text.encode()).hexdigest(),
                         editor_sha256="b"*64, visibility="internal", caret=1, draft_generation=3, selection_generation=2)
            capture = dict(idempotency_key=key, conversation_id=str(target.conversation_id),
                           expected_pointer_revision=4, basis=basis, draft_markdown=text)
            frame.update(draft=None, build=capture if outcome == "build" else None)
        reply = received.result(timeout=1)
        path = "/api/live/agent/worlds/world-a/conversation/draft-reply"
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            if outcome == "disconnect":
                await events.aclose()
                assert reply.cancelled()
            else:
                for malformed in (True, "1", 1.0, 0):
                    assert (await client.post(path, json=frame | {"attempt": malformed})).status_code == 422
                for key, wrong in dict(client_turn_id="later", turn_id=str(uuid4()), attempt=2,
                                       surface_id="play", instance_id="other", request_id=str(uuid4())).items():
                    expected = 422 if (placement or build) and key == "surface_id" else 404
                    assert (await client.post(path, json=frame | {key: wrong})).status_code == expected
                if outcome == "build":
                    for patch in (dict(idempotency_key=str(uuid4())), dict(conversation_id=str(uuid4())),
                                  dict(expected_pointer_revision=5), dict(basis=basis | {"document_id":"another"}),
                                  dict(basis=basis | {"world_id":"another"}), dict(basis=basis | {"editor_sha256":None}),
                                  dict(basis=basis | {"registry_revision":4}), dict(basis=basis | {"content_sha256":"c"*64})):
                        assert (await client.post(path, json=frame | {"build":capture | patch})).status_code == 404
                    for patch in (dict(purpose="draft"), dict(purpose="plan_authoring"),
                                  dict(build=capture | {"draft_markdown":"substituted"})):
                        assert (await client.post(path, json=frame | patch)).status_code == 422
                if outcome == "placement":
                    for key, wrong in dict(world_id="world-b", document_id=str(uuid4()), base_revision=5,
                                           base_content_sha256="b"*64, conversation_id=uuid4(),
                                           idempotency_key=uuid4(), expected_pointer_revision=8).items():
                        assert (await client.post(path, json=frame | {"authoring": payload(**{key: wrong})})).status_code == 404
                    incomplete = payload()
                    incomplete["catalog"]["entries"].pop()
                    for patch in ({"authoring": incomplete}, {"purpose": "draft"}, {"purpose": "saved_scene"},
                                  {"draft": dict(title="Private", text="extra", selection="", truncated=False)}):
                        assert (await client.post(path, json=frame | patch)).status_code == 422
                assert (await client.post(path.replace("world-a", "world-b"), json=frame)).status_code == 404
                actor.subject = "other"
                assert (await client.post(path, json=frame)).status_code == 404
                actor.subject, actor.auth_method = "owner", "hosted_guest"
                assert (await client.post(path, json=frame)).status_code == 404
                actor.auth_method = "local_operator"
                assert not reply.done()
                result = await client.post(path, json=frame)
                assert result.status_code == 204 and not result.content
                if outcome == "read":
                    assert reply.result().model_dump() == frame["draft"]
                if outcome in ("placement", "composed"):
                    assert reply.result().model_dump(mode="json", by_alias=True) == frame["authoring"]
                if outcome == "build":
                    assert reply.result().draft_markdown == text and reply.result().basis.document_id == target.document_id
                if outcome in ("no_editor", "no_build"):
                    assert reply.result() is None
                end, = [json.loads(row.removeprefix("data: ")) async for row in events]
                assert end["kind"] == "result"
                assert end["response"]["answer"] == ("saved" if outcome in ("read", "placement", "composed", "build") else "continued")
            assert (await client.post(path, json=frame)).status_code == 404

    asyncio.run(run())
