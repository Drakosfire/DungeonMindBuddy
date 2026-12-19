"""Operation-local construction observation; never a durable page or retry owner."""
from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from contextvars import ContextVar
import json
from typing import Callable, NamedTuple
from threading import Lock

from fastapi import HTTPException
from fastapi.responses import StreamingResponse

from apps.live_control_server.services.agent_turn_http_timing import AgentTurnHttpTiming

construction_sink: ContextVar[Callable[[dict], None] | None] = ContextVar('construction_sink', default=None)
deferred_construction_sink: ContextVar[Callable[[Callable[[], dict]], None] | None] = ContextVar(
    'deferred_construction_sink', default=None,
)


class DocumentActivity(NamedTuple):
    surface: str
    world_id: str
    conversation_id: str
    document_id: str
    idempotency_key: str
    turn_id: str


activity_sink: ContextVar[Callable[..., None] | None] = ContextVar("activity_sink", default=None)
reply_sink: ContextVar[Callable[[str | None], None] | None] = ContextVar("build_reply_sink", default=None)
retrieval_sink: ContextVar[Callable[[dict], None] | None] = ContextVar('retrieval_sink', default=None)
retrieval_names_sink: ContextVar[Callable[[Callable[[], dict]], None] | None] = ContextVar(
    'retrieval_names_sink', default=None,
)
_name_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix='retrieval-names')
_name_slot = Lock()
_MAX_RETRIEVAL_FRAMES = 40
_STREAM_HEARTBEAT_SECONDS = 15
_running: set[asyncio.Task] = set()


async def drain_turns(*, timeout: float = 110) -> int:
    """After HTTP shutdown, wait for detached work without cancelling its owner."""
    active = tuple(_running)
    if not active:
        return 0
    _, pending = await asyncio.wait(active, timeout=timeout)
    return len(pending)


def observe_retrieval(value: dict) -> None:
    sink = retrieval_sink.get()
    if sink is not None:
        try:
            sink(value)
        except Exception:
            pass  # The observer cannot change the owned turn outcome.


def observe_retrieval_exclusions(recorded) -> None:
    if retrieval_sink.get() is None:
        return
    try:
        if recorded is not None and recorded.total:
            observe_retrieval({
                'stage': 'pruning',
                'total': recorded.total,
                'labels': [candidate.label[:128] for candidate in recorded.candidates[:8]],
            })
    except Exception:
        pass  # Projection is optional and runs only after the selection is recorded.


def observe_native_discovery(query, *, context=None, start_trail=False) -> None:
    if retrieval_sink.get() is None or not getattr(query, 'discovery_hops', ()):
        return
    if start_trail:
        observe_retrieval({'stage': 'native_retrieval'})
    try:
        endpoints = {node for hop in query.discovery_hops for node in (hop.from_node_id, hop.to_node_id)}
        labels = {match.entity_id: match.label[:128] for match in query.object_matches if match.entity_id in endpoints}
        labels.update((match.statement_id, match.label[:128]) for match in query.matches if match.statement_id in endpoints)
        for match in query.assertion_matches:
            if match.subject_entity_id in endpoints:
                labels.setdefault(match.subject_entity_id, match.label.rsplit(' · ', 1)[0][:128])
        sample = None
        if getattr(context, 'query', None) is query and (build_sample := getattr(context, 'replay_neighborhood', None)):
            try:
                sample = build_sample()
            except Exception:
                pass  # Optional context cannot suppress the recorded hops.
        for index, hop in enumerate(query.discovery_hops):
            observe_retrieval({
                'stage': 'hop',
                'from_id': hop.from_node_id,
                'to_id': hop.to_node_id,
                'from_label': labels.get(hop.from_node_id),
                'to_label': labels.get(hop.to_node_id),
                **({'predicate': hop.predicate, 'predicate_direction': hop.predicate_direction}
                   if getattr(hop, 'predicate', None) else {}),
                **({'neighborhood': sample} if index == 0 and sample else {}),
            })
        publish_names = retrieval_names_sink.get()
        if publish_names is not None and getattr(context, 'query', None) is query:
            missing = tuple(dict.fromkeys(node for hop in query.discovery_hops
                for node in (hop.from_node_id, hop.to_node_id)
                if not labels.get(node) or labels[node].startswith('Unnamed object')))
            if missing:
                from functools import partial
                from .retrieval_hop_names import read_retrieval_hop_names

                publish_names(partial(read_retrieval_hop_names, context, missing[:32]))
    except Exception:
        pass  # Presentation cannot interrupt the admitted query.


def observe(value: dict) -> None:
    sink = construction_sink.get()
    if sink is not None:
        try:
            sink(value)
        except Exception:
            pass  # Delivery cannot change authorization, persistence or retry policy.


def observe_deferred(build: Callable[[], dict]) -> None:
    try:
        sink = deferred_construction_sink.get()
        if sink is not None:
            sink(build)
        elif construction_sink.get() is not None:
            observe(build())
    except Exception:
        pass  # Preview construction cannot change the durable result.


class MarkdownStringProgress:
    """Single-pass lexical projection of completed lines in one root JSON string.

    This is deliberately not JSON admission. GE and the proposal owner still
    validate the complete final object, including duplicate fields and content.
    """
    def __init__(self):
        self.depth = 0
        self.expect_key = False
        self.key = None
        self.in_string = False
        self.key_string = False
        self.selected = False
        self.key_chars: list[str] = []
        self.escaped = False
        self.unicode_digits: str | None = None
        self.high: int | None = None
        self.seen = False
        self.invalid = False
        self.line: list[str] = []
        self.lines: list[str] = []
        self.revision = 0

    @property
    def markdown(self):
        return ''.join(self.lines)

    def _decoded(self, char: str):
        point = ord(char)
        if self.high is not None:
            if not 0xDC00 <= point <= 0xDFFF:
                self.invalid = True
                return
            char = chr(0x10000 + ((self.high - 0xD800) << 10) + point - 0xDC00)
            self.high = None
        elif 0xD800 <= point <= 0xDBFF:
            self.high = point
            return
        elif 0xDC00 <= point <= 0xDFFF:
            self.invalid = True
            return
        self.line.append(char)
        if char == '\n':
            self.lines.append(''.join(self.line))
            self.line.clear()
            self.revision += 1

    def feed(self, delta: str) -> bool:
        before = self.revision
        for char in delta:
            if self.invalid:
                break
            if not self.in_string:
                if char == '"':
                    self.in_string = True
                    self.key_string = self.depth == 1 and self.expect_key
                    self.selected = self.depth == 1 and not self.expect_key and self.key == 'replacement_markdown'
                    self.key_chars = []
                    if self.selected:
                        if self.seen:
                            self.invalid = True
                        self.seen = True
                elif char in '{[':
                    self.depth += 1
                    if self.depth == 1 and char == '{':
                        self.expect_key = True
                elif char in '}]':
                    self.depth -= 1
                elif char == ',' and self.depth == 1:
                    self.expect_key = True
                    self.key = None
                elif char == ':' and self.depth == 1:
                    self.expect_key = False
                continue
            if self.key_string:
                self.key_chars.append(char)
            if self.unicode_digits is not None:
                if char not in '0123456789abcdefABCDEF':
                    self.invalid = True
                    break
                self.unicode_digits += char
                if len(self.unicode_digits) == 4:
                    if self.selected:
                        self._decoded(chr(int(self.unicode_digits, 16)))
                    self.unicode_digits = None
                continue
            if self.escaped:
                self.escaped = False
                if char == 'u':
                    self.unicode_digits = ''
                elif char in '"\\/bfnrt':
                    if self.selected:
                        self._decoded({'b': '\b', 'f': '\f', 'n': '\n', 'r': '\r', 't': '\t'}.get(char, char))
                else:
                    self.invalid = True
                continue
            if char == '\\':
                self.escaped = True
            elif char == '"':
                self.in_string = False
                if self.key_string:
                    try:
                        self.key = json.loads('"' + ''.join(self.key_chars))
                    except ValueError:
                        self.invalid = True
                elif self.selected:
                    if self.high is not None:
                        self.invalid = True
                    elif self.line:
                        self.lines.append(''.join(self.line))
                        self.line.clear()
                        self.revision += 1
                    self.key = None
                self.selected = False
            elif ord(char) < 0x20:
                self.invalid = True
            elif self.selected:
                self._decoded(char)
        return self.revision != before


def turn_stream(
    execute: Callable[[], dict], client_turn_id: str, *, include_reply=False, include_retrieval=False,
    include_construction=True, include_activity=False, draft_subject=None, timing: AgentTurnHttpTiming | None = None,
) -> StreamingResponse:
    """One owned execution, continued after observer disconnect; no replay/cache."""
    async def events():
        loop = asyncio.get_running_loop()
        wake = asyncio.Event()
        lock = Lock()
        latest = None
        terminal = None
        retired = False
        wake_pending = False
        activity_pending = False
        reply_ready = False
        reply_deltas: list[str] = []
        reply_sequence = 0
        retrieval_frames: list[dict] = []
        retrieval_sequence = 0
        retrieval_beats = 0
        retrieval_generation = 0
        names_scheduled = False

        def publish(value, *, final=False):
            nonlocal latest, terminal, wake_pending
            # Bound pending snapshots before crossing the worker/loop boundary.
            with lock:
                if retired:
                    return
                if final:
                    terminal = value
                    if timing is not None:
                        timing.mark("stream_terminal_enqueued")
                else:
                    latest = value
                if wake_pending:
                    return
                wake_pending = True
                loop.call_soon_threadsafe(wake.set)

        def publish_activity(identity: DocumentActivity | None = None):
            nonlocal activity_pending, wake_pending
            with lock:
                if retired or terminal is not None or loop.is_closed():
                    return
                activity_pending = identity if type(identity) is DocumentActivity else True
                if not wake_pending:
                    wake_pending = True
                    loop.call_soon_threadsafe(wake.set)

        def publish_reply(text: str | None) -> None:
            nonlocal reply_ready, wake_pending
            with lock:
                if retired or loop.is_closed():
                    return
                if text is None:
                    reply_ready = True
                else:
                    reply_deltas.append(text)
                if not wake_pending:
                    wake_pending = True
                    loop.call_soon_threadsafe(wake.set)

        def publish_retrieval(value: dict, *, generation=None) -> None:
            nonlocal retrieval_sequence, retrieval_beats, retrieval_generation, wake_pending
            with lock:
                is_name_update = value.get('stage') == 'names'
                if (retired or terminal is not None or not is_name_update and retrieval_beats >= _MAX_RETRIEVAL_FRAMES
                        or loop.is_closed() or generation is not None and generation != retrieval_generation):
                    return
                if value.get('stage') == 'native_retrieval':
                    retrieval_generation += 1
                if not is_name_update:
                    retrieval_beats += 1
                retrieval_sequence += 1
                retrieval_frames.append({'sequence': retrieval_sequence, **value})
                if not wake_pending:
                    wake_pending = True
                    loop.call_soon_threadsafe(wake.set)

        def publish_names(build: Callable[[], dict]) -> None:
            nonlocal names_scheduled
            with lock:
                if retired or terminal is not None or names_scheduled or not _name_slot.acquire(blocking=False):
                    return
                generation = retrieval_generation
                names_scheduled = True

            def load():
                try:
                    presentation = build()
                    if presentation:
                        publish_retrieval({'stage': 'names', **presentation}, generation=generation)
                except Exception:
                    pass  # Optional names cannot affect the reply or turn.
                finally:
                    _name_slot.release()

            try:
                _name_worker.submit(load)
            except RuntimeError:
                _name_slot.release()

        from .discussion_draft import DraftChannel, draft_sink
        draft_frame = None

        def publish_draft(frame):
            nonlocal draft_frame
            draft_frame = frame
            wake.set()

        channel = DraftChannel(loop, publish_draft, draft_subject, client_turn_id) if draft_subject else None

        def work():
            draft_token = draft_sink.set(channel)
            activity_token = activity_sink.set(publish_activity if include_activity else None)
            reply_token = reply_sink.set(publish_reply if include_reply else None)
            retrieval_token = retrieval_sink.set(publish_retrieval if include_retrieval else None)
            names_token = retrieval_names_sink.set(publish_names if include_retrieval else None)
            token = construction_sink.set(publish if include_construction else None)
            deferred_token = deferred_construction_sink.set(publish if include_construction else None)
            result = {'kind': 'error', 'status': 500, 'detail': {'code': 'turn_stream_failed',
                      'message': 'The saved request needs checking. No automatic retry was sent.'}}
            try:
                result = {'kind': 'result', 'response': execute()}
            except HTTPException as exc:
                result = {'kind': 'error', 'status': exc.status_code, 'detail': exc.detail}
            except Exception:
                pass  # The route/service already owns durable uncertainty and diagnostics.
            finally:
                draft_sink.reset(draft_token)
                retrieval_names_sink.reset(names_token)
                retrieval_sink.reset(retrieval_token)
                activity_sink.reset(activity_token)
                reply_sink.reset(reply_token)
                deferred_construction_sink.reset(deferred_token)
                construction_sink.reset(token)
                publish(result, final=True)

        def release(task):
            _running.discard(task)
            if not task.cancelled():
                task.exception()

        task = asyncio.create_task(asyncio.to_thread(work))
        _running.add(task)
        task.add_done_callback(release)
        try:
            while True:
                try:
                    async with asyncio.timeout(_STREAM_HEARTBEAT_SECONDS):
                        await wake.wait()
                except TimeoutError:
                    # Comments keep idle proxies open without extending retrieval
                    # playback or entering the user's recorded trace.
                    yield ': keepalive\n\n'
                    continue
                wake.clear()
                if draft_frame is not None:
                    frame, draft_frame = draft_frame, None
                    if not channel.reply.done():
                        yield 'data: ' + json.dumps({'schema': 'dmb_build_turn_stream_v1',
                            'client_turn_id': client_turn_id, **frame}) + '\n\n'
                with lock:
                    value, latest = latest, None
                    end = terminal
                    activity, activity_pending = activity_pending, False
                    ready, reply_ready = reply_ready, False
                    deltas, reply_deltas = reply_deltas, []
                    retrieval, retrieval_frames = retrieval_frames, []
                    wake_pending = False
                if callable(value):
                    try:
                        value = value()
                    except Exception:
                        value = None
                if value is not None:
                    yield 'data: ' + json.dumps({'schema': 'dmb_build_turn_stream_v1',
                        'client_turn_id': client_turn_id, 'kind': 'construction', 'progress': value}) + '\n\n'
                if activity:
                    yield 'data: ' + json.dumps({'schema': 'dmb_build_turn_stream_v1',
                        'client_turn_id': client_turn_id, 'kind': 'activity_available',
                        **({'claim': activity._asdict()} if isinstance(activity, DocumentActivity) else {})}) + '\n\n'
                if ready:
                    yield 'data: ' + json.dumps({'schema': 'dmb_build_turn_stream_v1',
                        'client_turn_id': client_turn_id, 'kind': 'reply_context_ready'}) + '\n\n'
                if deltas:
                    reply_sequence += 1
                    yield 'data: ' + json.dumps({'schema': 'dmb_build_turn_stream_v1',
                        'client_turn_id': client_turn_id, 'kind': 'reply_text',
                        'sequence': reply_sequence, 'text': ''.join(deltas)}) + '\n\n'
                if retrieval:
                    yield 'data: ' + json.dumps({'schema': 'dmb_build_turn_stream_v1',
                        'client_turn_id': client_turn_id, 'kind': 'retrieval_trail', 'frames': retrieval}) + '\n\n'
                if end is not None:
                    with timing.phase("stream_terminal_frame") if timing is not None else nullcontext():
                        frame = 'data: ' + json.dumps({'schema': 'dmb_build_turn_stream_v1',
                            'client_turn_id': client_turn_id, **end}) + '\n\n'
                    if timing is not None:
                        timing.mark("stream_terminal_delivery_start")
                    yield frame
                    if timing is not None:
                        # StreamingResponse resumes after the ASGI send returns.
                        timing.mark("stream_terminal_delivery_end")
                    return
        finally:
            if channel is not None:
                channel.close()
            with lock:
                retired = True
                latest = terminal = None
                reply_deltas.clear()
                retrieval_frames.clear()
            # Do not cancel the one durable request when only its observer retires.

    return StreamingResponse(events(), media_type='text/event-stream',
                             headers={'Cache-Control': 'no-store', 'X-Accel-Buffering': 'no'})
