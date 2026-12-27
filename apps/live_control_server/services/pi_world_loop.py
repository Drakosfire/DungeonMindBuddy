"""Pi schedules local turns. Buddy authorizes inference, tools and durable results."""
import atexit
import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from contextlib import contextmanager, nullcontext
from hashlib import sha256
import json
import logging
import os
from pathlib import Path
from queue import Empty, Full, LifoQueue
import shutil
import socket
import subprocess
from time import monotonic

_BUNDLE = Path(__file__).resolve().parents[2] / "pi-worker/dist/worker.mjs"
_IDLE = LifoQueue(maxsize=2)
_TIMEOUT = 3.0  # IPC only. GenerationEngine and the claim owner have their own deadlines.
_LOG = logging.getLogger(__name__)


class PiUnavailable(RuntimeError):
    pass


def _encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class _Worker:
    def __init__(self):
        node = shutil.which("node")
        if not node or not _BUNDLE.is_file():
            raise PiUnavailable("Pi worker is not installed")
        self.sequence = 0
        self.scheduler = sha256(_BUNDLE.read_bytes()).hexdigest()
        self.channel, child = socket.socketpair()
        try:
            with child:
                self.process = subprocess.Popen(
                    [node, "--permission", f"--allow-fs-read={_BUNDLE}", str(_BUNDLE)],
                    stdin=child, stdout=child, stderr=subprocess.DEVNULL, env={},
                )
        except BaseException:
            self.channel.close()
            raise

    def close(self):
        self.channel.close()
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait()

    def exchange(self, payload, expected, digest=None, *, writer_input=False, review_input=None):
        """Require the exact next event before any corresponding host action."""
        if len(payload) > 1024 * 1024:
            raise PiUnavailable("Pi request exceeds the worker frame limit")
        self.channel.settimeout(_TIMEOUT)
        from .world_observation import current
        events_out = current()
        if events_out is not None:
            frame = json.loads(payload)
            if "phase" in frame:
                events_out.invocation += 1
                events_out.emit("start", pid=self.process.pid, sequence=self.sequence + 1,
                            phase=frame["phase"], scheduler=self.scheduler)
            events_out.emit("request", pid=self.process.pid, sequence=self.sequence + 1, wire=payload.decode())
        self.channel.sendall(payload + b"\n")
        self.sequence += 1
        events = (expected,) if isinstance(expected, str) else expected
        binding = {"digest": digest} if digest is not None else {}
        # The worker emits canonical compact JSON. Exact bytes reject duplicate
        # keys, unexpected arguments, excessive frames and out-of-order replies.
        projecting = review_input is not None
        if projecting:
            binding["input"] = json.loads(payload)["result"]["observation"]
        wanted = {_encode({"event": name, "sequence": self.sequence, **binding}) + b"\n": name
                  for name in events}
        deadline = monotonic() + _TIMEOUT
        received = bytearray()
        # The writer returns both bounded inputs. Embedding dialogue as JSON
        # in the provider's content string can double its escaping.
        limit = (4 if writer_input else 1) * 1024 * 1024
        while True:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise PiUnavailable("Pi worker timed out")
            self.channel.settimeout(remaining)
            chunk = self.channel.recv(65536 if writer_input or projecting else 256)
            received.extend(chunk)
            if not chunk or len(received) > limit + 1:
                raise PiUnavailable("Pi worker lost or returned an invalid event")
            if not writer_input and not any(frame.startswith(received) for frame in wanted):
                raise PiUnavailable("Pi worker returned an invalid event")
            if b"\n" in chunk:
                break
        if writer_input:
            try:
                messages = json.loads(received.decode("utf-8"))["input"]
                frame = {"event": "write", "sequence": self.sequence, **binding, "input": messages}
                if isinstance(messages, list) and received == _encode(frame) + b"\n":
                    if events_out is not None:
                        events_out.emit("exchange", pid=self.process.pid, wire=received.decode())
                    return messages
            except (ValueError, KeyError, TypeError, RecursionError):
                pass
            raise PiUnavailable("Invalid Pi writer input")
        if projecting:
            # The exact frame check above binds tool content to the authorized
            # snapshot before it can be used as reasoning input.
            review_input(json.loads(received)["input"])
        result = wanted[bytes(received)]
        if events_out is not None:
            events_out.emit("exchange", pid=self.process.pid, wire=received.decode())
        return result

    def reply(self, result, expected, digest=None):
        return self.exchange(_encode({"sequence": self.sequence, "result": result}), expected, digest)


def _reset_after_fork():
    global _IDLE
    _IDLE = LifoQueue(maxsize=2)


if hasattr(os, "register_at_fork"):
    os.register_at_fork(after_in_child=_reset_after_fork)


@atexit.register
def _shutdown():
    while True:
        try:
            _IDLE.get_nowait().close()
        except Empty:
            return


@contextmanager
def _lease():
    try:
        worker = _IDLE.get_nowait()
    except Empty:
        worker = _Worker()
    else:
        if worker.process.poll() is not None:
            worker.close()
            worker = _Worker()
    try:
        yield worker
    except BaseException:
        worker.close()
        raise
    else:
        if worker.channel.fileno() == -1:
            return
        try:
            _IDLE.put_nowait(worker)
        except Full:
            worker.close()


def prestart_worker():
    """Let Node load the bundle without starting a turn or waiting for IPC."""
    try:
        with _lease():
            pass
    except (OSError, PiUnavailable):
        _LOG.warning("Pi prestart unavailable; first turn will retry")


def _messages(dialogue, question):
    return [{"role": t["role"], "content": t["content"]} for t in dialogue] + [
        {"role": "user", "content": question}]


def _acknowledge(worker, result, measure):
    # The owner has already returned. A lost Pi acknowledgement cannot undo the effect.
    try:
        with measure("pi_terminal"):
            worker.reply(result, "complete")
    except (OSError, PiUnavailable):
        worker.close()
        _LOG.warning("Pi acknowledgement lost after owner result")


def _bind(previous, result):
    return sha256(_encode([previous, result])).hexdigest()


async def _serve_reads(worker, rounds, binding, measure, reviewer, *, terminal_request="context", first=False):
    """Respond to Pi with the actual authorized ballot or its sealed result.

    The opening selected the first tool. Only a bound read event can execute
    that selection. The native scheduler retains search and citation policy.
    """
    while True:
        selected = None
        if not first:
            selected = rounds.current.selection_event
            rounds.apply()
        first = False
        current = rounds.current
        if current is None:
            if terminal_request != "context":
                # Bind completion to this read before placement or revision. The final
                # authorized passages will be supplied at writer projection.
                result = dict(observation=_encode(dict(closed=True, selection=sha256(
                    selected.model_dump_json().encode()).hexdigest())).decode(), offers=[])
                binding = _bind(binding, result)
                worker.reply(result, terminal_request, binding)
                return binding, False
            # Return the final tool observation when the native projection
            # supplies the authorized excerpts, before any provider dispatch.
            return binding, True
        proposal = reviewer.offer(current, selected) if reviewer and selected is not None else None
        if proposal is not None:
            binding = _bind(binding, proposal)
            projected = []
            worker.exchange(_encode({"sequence": worker.sequence, "result": proposal}),
                            "review", binding, review_input=projected.append)
            projection, = projected
            review = await reviewer.decide(projection)
            reply = (reviewer.native_call.model_dump() if review.move == "read_source"
                     else dict(move=review.move, detail=review.detail))
            binding = _bind(binding, reply)
            worker.reply(reply, "read" if review.move == "read_source" else "context", binding)
            reviewer.apply(review, rounds)
            if review.move != "read_source":
                return binding, False
        offers = current.parent.allowed_operations
        observation = dict(observation=_encode(current.world_observation()).decode(), offers=offers)
        binding = _bind(binding, observation)
        with measure("pi_read_observation"):
            worker.reply(observation, "choose", binding)
        await rounds.decide()
        event = current.selection_event
        if rounds.current is not current or event.operation not in offers:
            raise PiUnavailable("World read decision outside its active offer")
        choice = dict(operation=event.operation, selection=sha256(event.model_dump_json().encode()).hexdigest())
        binding = _bind(binding, choice)
        terminal = event.operation == "finish_retrieval"
        with measure("pi_read_selection"):
            worker.reply(choice, terminal_request if terminal else "read", binding)
        if terminal:
            rounds.apply()
            return binding, False


async def _world_opening(rounds, adapter, dialogue, deliver, selected, reviewer, place, invoke, compare, *, session):
    """Serve the authorized World menu through the original invocation to its terminal."""
    opening = rounds.current
    menu, reads, proposals, actions, responses = opening.world_menu()
    objective = getattr(opening.parent, "revision_objective", None)
    messages = _messages(dialogue, adapter.request.message)
    basis = [messages, menu, reads]
    options = dict(phase="world", messages=messages, menu=menu, reads=reads)
    if proposals:
        options["proposals"] = proposals
        basis.append(proposals)
    if actions:
        options['actions'] = actions
        basis.append(actions)
    if responses:
        options["responses"] = responses
        basis.append(responses)
    if objective:
        options["objective"] = sha256(objective.model_dump_json().encode()).hexdigest()
        basis.append(options["objective"])
    if session:
        options["session"] = opening.session_basis
        basis.append(options["session"])
    paired = not (rounds.pending_answer and adapter.request.conversation_baseline.question_answer)
    if paired:
        options["domain"] = "v1"
        basis.append("domain_v1")
    start = _encode(options)
    if len(start) > 1024 * 1024:
        raise PiUnavailable("Pi dialogue exceeds the worker frame limit")
    measure = getattr(getattr(adapter, "trace", None), "measure_host_work", nullcontext)
    with _lease() as worker:
        with measure("pi_world_start"):
            worker.exchange(start, "domain" if paired else "world", sha256(_encode(basis)).hexdigest())
        try:
            if paired:
                vote = await rounds.decide_domain()
                basis.append(vote)
                worker.reply(vote, "world", sha256(_encode(basis)).hexdigest())
            if not paired or "continuation" not in vote:
                await rounds.decide()
            event = opening.selection_event
            if session and (opening.session_basis != options["session"]
                            or (opening.authorization is not None and (
                                opening.authorization.parent_request_sha256 != opening.parent.digest
                                or event.parent_request_sha256 != opening.parent.digest))):
                raise PiUnavailable("Session changed during the opening")
            # A pending answer can resolve to an existing owner before an opening vote.
            work = opening.world_work
            if work not in menu and not (work is None and rounds.pending_answer and selected(event)):
                raise PiUnavailable("Unbound World decision")
            revision = getattr(event, "revision_response", None)
            revising = revision is not None and revision.relation != "new_topic"
            if revising:
                if not objective or revision.objective != objective:
                    raise PiUnavailable("Revision differs from its admitted objective")
                # The retained response, never a fresh operation, owns this step.
                work = ("read_source" if revision.relation != "repeat" and event.operation == "discover_more"
                        else "discuss")
            choice = dict(work=work, revision=revising)
            if getattr(event, "optional_research", None):
                if session or revising or work != "discuss" or "read_source" not in reads or not reviewer:
                    raise PiUnavailable("Unbound World research offer")
                choice["research"] = True
            tool = next((a for a in actions if a["work"] == work), None)
            owner = selected(event)
            if owner and not tool:
                raise PiUnavailable("Missing World tool registration")
            if tool and (choice["revision"] or not owner or selected(event, work=work) is not owner
                         or owner.key != tool["owner"]
                         or not callable(invoke)):
                raise PiUnavailable("World tool differs from its admitted owner")
        except BaseException as exc:
            _stop(worker, exc)
            raise
        with measure("pi_world_selection"):
            binding = sha256(_encode([*basis, choice])).hexdigest()
            placement = next((p for p in proposals if p["name"] == work), None)
            proposal = not choice["revision"] and placement is not None
            if not revising and work == "discuss" and len(messages) > 1:
                binding = _bind(binding, {"conversation": messages[:-1]})
            terminal_request = "revision" if revising else "place" if proposal else "session_write" if session else "context"
            request = "read" if work in reads or (placement and placement["source"]) else terminal_request
            if not revising and not session and work in ("find", "list"):
                request = "inventory"
            worker.reply(choice, "action" if tool else request, binding)
        if tool:
            return await _settle_action(worker, binding, messages, adapter.request.message, measure, tool,
                                        owner, invoke, event, rounds.close)

        try:
            # Session work describes the writer's task. It never grants mutation authority.
            action = getattr(event, "world_action", None)
            if session and work in responses:
                action = event.requested_work
            if owner or action != (work if proposal or work in responses else None):
                raise PiUnavailable("World selection differs from its admitted action")
            if proposal and not callable(place):
                raise PiUnavailable("Missing World proposal owner")
            pending_read = False
            if request == "read":
                binding, pending_read = await _serve_reads(
                    worker, rounds, binding, measure, None if proposal or revising else reviewer, terminal_request=terminal_request)
            else:
                rounds.apply()
            if rounds.current is not None:
                raise PiUnavailable("Unfinished retrieval cannot write")
            if request == "inventory":
                from .world_inventory import complete, lookup
                await rounds.close()
                if event.inventory != "local_v1":
                    raise PiUnavailable("Missing local inventory selection")
                from application_state.agent_conversation.hybrid_action import CATALOG, is_flash
                if is_flash(opening.authorization):
                    from .world_inventory import execute, snapshot, _authorize, InventoryQuery, InventoryResult
                    query = event.inventory_query
                    if query == "clarify":
                        result = InventoryResult(world_id=_authorize(adapter), results={},
                            query=InventoryQuery(records="both",terms=(),output="names"))
                    else:
                        _authorize(adapter)
                        result = execute(CATALOG, query, snapshot(adapter, query.records))
                else:
                    result = await lookup(adapter, opening.parent, action, rounds.calls)
                completed = complete(adapter, result)
                _acknowledge(worker, {"written": completed.assistant_text}, measure)
                return completed
            if revising:
                if revision.relation == "repeat":
                    if not objective.completed:
                        raise PiUnavailable("Missing prior revision receipt")
                    completed = await deliver()
                    _acknowledge(worker, "replayed", measure)
                    return completed
                await compare()
                selection = adapter.fence.turn.graph_context_execution.events[-1]
                ready = dict(selection=sha256(selection.model_dump_json().encode()).hexdigest())
                binding = _bind(binding, ready)
                worker.reply(ready, "revision_write", binding)
                completed = await deliver()
                if isinstance(completed, RevisionReassessment):
                    worker.reply("reassess", "revision_reassess", binding)
                    completed = await completed.resume()
                    if isinstance(completed, RevisionReassessment):
                        raise PiUnavailable("Repeated revision reassessment")
                _acknowledge(worker, "written", measure)
                return completed
            if session:
                return await _session_reply(worker, deliver, measure)
            projected = False

            async def resolve_target(proof):
                nonlocal binding
                with measure("pi_world_placement"):
                    bound = await place(proof)
                    result = dict(bound=bound)
                    binding = _bind(binding, result)
                    worker.reply(result, "context", binding)

            def project(material):
                nonlocal projected, binding
                if projected:
                    raise PiUnavailable("Duplicate World writer request")
                projected = True
                if pending_read:
                    result = dict(observation=_encode(material).decode(), offers=[])
                    binding = _bind(binding, result)
                    with measure("pi_read_observation"):
                        worker.reply(result, "context", binding)
                with measure("pi_world_projection"):
                    return worker.exchange(_encode({"sequence": worker.sequence, "result": material}),
                                           "write", binding, writer_input=True)

            with measure("pi_world_write"):
                completed = await deliver(project, resolve_target if proposal else None)
            if not projected:
                raise PiUnavailable("Missing Pi writer input")
            from application_state.agent_conversation.first_read import FirstRead
            if isinstance(completed, FirstRead):
                if not choice.get("research"):
                    raise PiUnavailable("Unexpected research request")
                binding = _bind(binding, completed.wire())
                worker.reply(completed.wire(), "read", binding)
                follow = reviewer.start(completed, event, opening.parent.capabilities)
                try:
                    binding, pending_read = await _serve_reads(
                        worker, follow, binding, measure, reviewer, first=True)
                finally:
                    await follow.close()
                projected = False
                completed = await deliver(project)
                if not projected or isinstance(completed, FirstRead):
                    raise PiUnavailable("Unexpected second first read")
            if isinstance(completed, RevisionReassessment):
                raise PiUnavailable("Discussion cannot reopen a revision")
        except BaseException as exc:
            _stop(worker, exc)
            raise
        # The committed transcript is the final Pi message. No new inference
        # or mutation may follow a lost acknowledgement.
        text = completed if isinstance(completed, str) else completed.assistant_text
        _acknowledge(worker, {"written": text}, measure)
        return completed


async def _settle_action(worker, binding, messages, question, measure, tool, owner, invoke, event, close=None):
    started = False

    async def run_action(action):
        nonlocal started
        if started:
            raise PiUnavailable("Duplicate action offer")
        started = True
        pairs = [[m["role"], m["content"]] for m in messages]
        start = dict(owner=tool["owner"], offer=action.offer, nextOffer=getattr(action, "next_offer", None))
        digest = _bind(binding, start)
        worker.reply(start, "decide", digest)
        _, result = await _serve_offers(worker, action, question, measure, pairs, digest)
        return result

    try:
        if close is not None:
            await close()
        # Synchronous transaction owners may run their own provider I/O.
        # The existing Pi invocation remains the sole agent during that call.
        with measure("pi_world_action"):
            await asyncio.sleep(0)  # Honour a pending cancellation before submitting work.
            options = {} if owner.atomic else dict(run_action=run_action)
            task = asyncio.create_task(asyncio.to_thread(invoke, event, receipt=True, **options))
            cancelled = None
            # The transaction cannot be detached or killed by cancelling its waiter.
            # Keep the lease through settlement, even on repeated cancellation.
            while not task.done():
                try:
                    await asyncio.shield(task)
                except asyncio.CancelledError as exc:
                    cancelled = exc
            receipt = task.result()
        if (receipt.outcome not in ("question", "committed", "declined")
                or receipt.turn.status != "completed"):
            raise PiUnavailable("Unsettled World tool result")
    except BaseException as exc:
        # The document context handles its own failure frame.
        if close is not None:
            _stop(worker, exc)
        raise
    _acknowledge(worker, dict(owner=tool["owner"], outcome=receipt.outcome), measure)
    if cancelled is not None:
        raise cancelled
    return receipt.turn


async def _session_reply(worker, deliver, measure):
    completed = await deliver()
    if isinstance(completed, RevisionReassessment):
        raise PiUnavailable("Discussion cannot reopen a revision")
    _acknowledge(worker, "written", measure)
    return completed


async def run_conversation(driver, *, adapter, dialogue, write, transport, api_key=None, observe_round=None, opening=None,
                           reviewer=None, place=None, invoke=None, document=None):
    """Drive authorized retrieval or resume directly at the single writer handoff."""
    rounds = None
    if driver is not None:
        rounds = driver.prepare_rounds(transport=transport, api_key=api_key, observe_round=observe_round,
                                       opening=opening)

    from .conversation_opening import selected
    from .revision_selection import compare, pending

    async def resolve(opening):
        if rounds is not None:
            await rounds.close()
        await compare(adapter, opening, transport=transport, api_key=api_key)
        return dict(selection=sha256(adapter.fence.turn.graph_context_execution.events[-1].model_dump_json().encode()).hexdigest())

    async def deliver(project=None, resolve_target=None):
        if rounds is not None:
            await rounds.close()
        from application_state.agent_conversation.revision_replay import recalled
        events = getattr(getattr(getattr(adapter, "turn", None), "graph_context_execution", None), "events", ())
        if events and recalled(events[-1]):
            from .revision_selection import complete_replay
            return complete_replay(adapter)
        proof = driver.measured_proof() if driver is not None else None
        if resolve_target is not None:
            await resolve_target(proof)
        return await write(proof, project=project) if project is not None else await write(proof)

    try:
        parent = getattr(getattr(rounds, "current", None), "parent", None)
        session = getattr(getattr(rounds, "current", None), "session_opening", False) is True
        if session or getattr(parent, "world_opening_version", None) or getattr(parent, "opening_menu", None):
            if document is not None:
                raise PiUnavailable("A document cannot start another opening")
            async def compare_pending():
                if target := pending(adapter):
                    await resolve(target)
            if reviewer:
                reviewer.decision_options = dict(transport=transport, api_key=api_key, observe_round=observe_round)
            return await _world_opening(rounds, adapter, dialogue, deliver, selected, reviewer, place, invoke,
                                        compare_pending, session=session)
        if rounds is not None and getattr(rounds, "pending_answer", False):
            raise PiUnavailable("Pending answer has no registered opening")
        if document is not None:
            return await document.resume(rounds, deliver, lambda: pending(adapter), resolve)
        return await run_loop(dialogue=dialogue, question=adapter.request.message, rounds=rounds,
                              write=deliver, trace=getattr(adapter, "trace", None),
                              revision=lambda: pending(adapter), resolve=resolve)
    finally:
        if rounds is not None:
            await rounds.close()


@dataclass(frozen=True)
class RevisionReassessment:
    """Host-only continuation after a verified no-effect wording response."""

    resume: Callable[[], Awaitable[object]]


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict


@dataclass(frozen=True)
class ToolObservation:
    """Only a successful read may replace the current offer without a commit."""
    evidence: dict
    offers: tuple[dict, ...]


@dataclass(frozen=True)
class AskUser:
    """End this turn with a bound offer. No worker waits for a human answer."""
    text: str
    pending: object

    @property
    def offer(self):
        card = self.pending.card()
        fields = dict(gap=[self.pending.gap])
        if card["choices"]:
            fields["choices"] = [f"candidate_{i}" for i in range(len(card["choices"]))]
        return dict(name="ask_user", description="Ask for the missing fact.", choices=fields)

    def observation(self):
        card = self.pending.card()
        return ToolObservation(dict(preview=card["preview"], candidates=[
            " · ".join(filter(None, (c["name"], c["kind"], c["detail"]))) for c in card["choices"]
        ]), (self.offer,))


async def _serve_offers(worker, action, question, measure, pairs, digest):
    """Validate one named choice at a time. Only a successful observation can replace its offer."""
    next_offer = getattr(action, "next_offer", None)
    offers = (action.offer,)
    while True:
        call = await action.choose(question)
        if call is None:
            return None, action.declined
        if not isinstance(call, ToolCall) or call.name not in {o["name"] for o in offers}:
            raise PiUnavailable("Tool outside active offer")
        signature = sha256(_encode([call.name, call.arguments])).hexdigest()
        worker.reply({"name": call.name, "arguments": call.arguments}, "invoke", signature)
        with measure("pi_invoke_" + call.name):
            result = await action.invoke(call)
        if isinstance(result, ToolObservation):
            offers = result.offers
            update = dict(outcome="observed", observation=result.evidence, offers=offers)
            if not offers or next_offer or len(_encode(update)) > 1024 * 1024 - 128:
                raise PiUnavailable("Invalid continuation")
            bound = sha256(_encode([pairs, [result.evidence, offers]])).hexdigest()
            worker.reply(update, "decide", bound)
            continue
        outcome, completed = result
        if next_offer and outcome == "committed":
            following = action.following(completed)
            if following is not None:
                if following.offer != next_offer:
                    raise PiUnavailable("Unbound dependent action")
                worker.reply({"outcome": outcome, "advance": True}, "decide", digest)
                offers = (next_offer,)
                action, next_offer = following, None
                continue
            completed = action.incomplete(completed)
        return outcome, completed


_RESUME_EVENTS = ("choose", "revision", "revision_write")


def _continuation(rounds, revision):
    """Expose facts about outstanding authority. Pi selects the next tool."""
    current = rounds.current if rounds is not None else None
    objective = revision() if current is None else None
    return dict(offers=list(current.parent.allowed_operations) if current is not None else [],
                basis=current.parent.digest if current is not None else None,
                objective=sha256(objective.model_dump_json().encode()).hexdigest() if objective is not None else None), objective


class DocumentInvocation:
    """One admitted work offer. Only Pi may enter the chosen owner or consume its next grant."""

    def __init__(self, worker, messages, menu, actions, basis, measure):
        self.worker, self.messages, self.actions, self.measure = worker, messages, actions, measure
        self.initial = [messages, menu, actions, basis]
        self.binding = None
        self.closed = False
        start = dict(phase="document", messages=messages, menu=menu, actions=actions, document=basis)
        worker.exchange(_encode(start), "document", sha256(_encode(self.initial)).hexdigest())

    def select(self, work, observation, *, owner=None, invoke=None):
        if self.closed or self.binding is not None:
            raise PiUnavailable("Duplicate document selection")
        tool = next((a for a in self.actions if a["work"] == work), None)
        if (owner is not None) != bool(tool) or (tool and (not callable(invoke) or owner.key != tool["owner"])):
            raise PiUnavailable("Unbound document owner")
        if work is None and not owner:
            raise PiUnavailable("No document operation")
        selection = sha256(observation.model_dump_json().encode()).hexdigest()
        choice = dict(work=work, selection=selection)
        self.binding = sha256(_encode([*self.initial, choice])).hexdigest()
        self.worker.reply(choice, "action" if tool else "document_work", self.binding)
        if tool:
            self.closed = True
            return asyncio.run(_settle_action(self.worker, self.binding, self.messages,
                                             self.messages[-1]["content"], self.measure,
                                             tool, owner, invoke, observation))

    def _catalog_grant(self, step):
        """Bind the full immutable ballot, acquired batch or evidence limit before serving Pi."""
        if self.closed or not self.binding:
            raise PiUnavailable("No pending document catalog")
        if step.kind == "decision":
            descriptor = [step.phase, [q.name for q in step.questions]]
        elif step.kind == "acquire":
            descriptor = ["acquire", [a.id for a in step.actions]]
        elif step.kind == "terminal":
            if step.status == "refused":
                raise ValueError(f"Jev refused delivery: {step.reason}")
            descriptor = [step.status, list(step.relevant_ids)]
        else:
            raise PiUnavailable("Invalid document catalog")
        state = dict(catalog=descriptor, basis=sha256(step.model_dump_json().encode()).hexdigest())
        self.binding = _bind(self.binding, state)
        return self.worker.reply(state, ("catalog_vote", "catalog_read", "catalog_material"), self.binding)

    def serve_catalog(self, driver, decide, read):
        while True:
            grant = driver.step
            request = self._catalog_grant(grant)
            if grant != driver.step:
                raise PiUnavailable("document grant changed")
            if request == "catalog_vote" and grant.kind == "decision":
                decide(driver)
            elif request == "catalog_read" and grant.kind == "acquire":
                read(driver)
            elif request == "catalog_material" and grant.kind == "terminal":
                return grant
            else:
                raise PiUnavailable("Mismatched document grant")

    def select_material(self, selector, decide):
        grant = selector.step
        if (grant.phase != "writer_selection" or self._catalog_grant(grant) != "catalog_vote"
                or grant != selector.step):
            raise PiUnavailable("Invalid writer selection")
        decide(selector)
        return selector.receipt

    def resolve_document_target(self, dispatch, decide):
        """A single authorized vote can resolve placement and the first read atomically."""
        if self.closed or not self.binding or getattr(self, "targeted", False):
            raise PiUnavailable("No outstanding document target")
        self.targeted = True
        parent = dispatch.parent
        offers = list(parent.allowed_operations)
        state = dict(target=offers, basis=parent.digest)
        self.binding = _bind(self.binding, state)
        self.worker.reply(state, "target", self.binding)
        work, _ = decide(dispatch)
        event = dispatch.selection_event
        if (event.requested_work != work or event.parent_request_sha256 != dispatch.parent.digest
                or (event.operation is not None and event.operation not in offers)):
            raise PiUnavailable("Selection does not belong to the active target")
        choice = dict(operation=event.operation, selection=sha256(event.model_dump_json().encode()).hexdigest())
        self.binding = _bind(self.binding, choice)
        self.worker.reply(choice, "read" if event.operation else "document_place", self.binding)
        return work

    def _consume(self):
        if not self.binding or self.closed:
            raise PiUnavailable("No outstanding document tool")
        self.closed = True

    def settle(self, outcome, turn):
        if outcome not in ("question", "committed", "declined", "replayed") or turn.status != "completed":
            raise PiUnavailable("Unsettled document result")
        self._consume()
        _acknowledge(self.worker, outcome, self.measure)
        return turn

    async def resume(self, rounds, write, revision, resolve):
        self._consume()
        state, objective = _continuation(rounds, revision)
        digest = _bind(self.binding, state)
        event = self.worker.reply(state, _RESUME_EVENTS, digest)
        return await _serve_resume(self.worker, event, digest, state, objective, rounds, write, revision, resolve,
                                   self.measure)


@contextmanager
def document_invocation(*, dialogue, question, menu, actions, basis, trace):
    measure = getattr(trace, "measure_host_work", nullcontext)
    with _lease() as worker:
        with measure("pi_document_start"):
            document = DocumentInvocation(worker, _messages(dialogue, question), menu, actions, basis, measure)
        try:
            yield document
            if not document.closed:
                raise PiUnavailable("Document owner returned without a receipt")
        except BaseException as exc:
            _stop(worker, exc)
            raise


async def run_loop(*, dialogue, question, rounds, write, trace, revision=lambda: None, resolve=None, action=None):
    """Respond to Pi's requests only while the corresponding host step is legal."""
    measure = getattr(trace, "measure_host_work", nullcontext)
    messages = _messages(dialogue, question)
    pairs = [[item["role"], item["content"]] for item in messages]
    digest = sha256(_encode(pairs)).hexdigest()
    if action is not None:
        if rounds is not None or revision() or write is not None:
            raise ValueError("A named action owns its decision and result")
        next_offer = getattr(action, "next_offer", None)
        start = dict(phase="decide", messages=messages, offer=action.offer,
                     **({"nextOffer": next_offer} if next_offer else {}))
    else:
        state, objective = _continuation(rounds, revision)
        start = dict(phase="resume", messages=messages, resume=state)
        digest = sha256(_encode([pairs, state])).hexdigest()
    payload = _encode(start)
    if len(payload) > 1024 * 1024:
        raise PiUnavailable("Pi dialogue exceeds the worker frame limit")
    with _lease() as worker:
        with measure("pi_start"):
            event = worker.exchange(payload, "decide" if action else _RESUME_EVENTS, digest)
        try:
            if action is not None:
                status, result = await _serve_offers(worker, action, question, measure, pairs, digest)
                _acknowledge(worker, {"outcome": status} if status else "declined", measure)
                return result
            return await _serve_resume(worker, event, digest, state, objective, rounds, write, revision, resolve, measure)
        except BaseException as exc:
            _stop(worker, exc)
            raise


async def _serve_resume(worker, event, digest, state, objective, rounds, write, revision, resolve, measure):
    while event == "choose":
        current = rounds.current
        if current is None or not state["offers"] or current.parent.digest != state["basis"]:
            raise PiUnavailable("No matching retrieval offer")
        await rounds.decide()
        selection = current.selection_event
        if rounds.current is not current or selection.operation not in state["offers"]:
            raise PiUnavailable("Selection outside the current offer")
        result = dict(operation=selection.operation, selection=sha256(selection.model_dump_json().encode()).hexdigest())
        digest = _bind(digest, result)
        with measure("pi_selection"):
            worker.reply(result, "read", digest)
        rounds.apply()
        state, objective = _continuation(rounds, revision)
        digest = _bind(digest, state)
        with measure("pi_next_turn"):
            event = worker.reply(state, _RESUME_EVENTS, digest)
    if state["offers"] or (event == "revision") != (objective is not None):
        raise PiUnavailable("Unsettled retrieval or revision")
    if objective is not None:
        result = await resolve(objective)
        digest = _bind(digest, result)
        worker.reply(result, "revision_write", digest)
    completed = await write()
    if isinstance(completed, RevisionReassessment):
        with measure("pi_reassessment"):
            worker.reply("reassess", "revision_reassess", digest)
        completed = await completed.resume()
        if isinstance(completed, RevisionReassessment):
            raise PiUnavailable("Repeated revision reassessment")
    _acknowledge(worker, "written", measure)
    return completed


def _stop(worker, exc):
    try:
        if isinstance(exc, asyncio.CancelledError):
            worker.reply("cancel", "cancelled")
        else:
            worker.reply("failed", "failed")
    except (OSError, PiUnavailable):
        pass
