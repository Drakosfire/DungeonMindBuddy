"""Opt-in, process-local measurements for a single trusted offline turn.

The harness holds the only reader capability. No routes, persistent sinks,
application trace fields or feedback to the retrieval path.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from hashlib import sha256
import hmac
import secrets
from threading import Lock
from time import perf_counter_ns

_active = ContextVar("private_turn", default=None)
_lane = ContextVar("private_lane", default="unknown")


class _Window:
    def __init__(self, owner):
        self.owner = owner
        self.key = secrets.token_bytes(32)
        self.start = perf_counter_ns()
        self.lock = Lock()
        self.rows = []
        self.incomplete = False

    def snapshot(self, owner, *, references=None):
        with self.lock:
            if self.key is None or owner is not self.owner:
                raise PermissionError
            if references is not None:
                return tuple(map(self.tag, references))
            return self.incomplete, tuple(self.rows)

    def tag(self, value):
        data = value if type(value) is bytes else str(value).encode()
        return hmac.digest(self.key, data, sha256).hex()[:32]


@contextmanager
def measure(owner, operation, turn, scope):
    """Use a fresh object capability per isolated run, never a request value."""
    if type(owner) is not object:
        raise ValueError("A private reader capability is required")
    window = _Window(owner)
    token = _active.set(window)
    lane = _lane.set("unknown")
    try:
        note("turn", lambda tag: (tag(operation), tag(turn), tag(scope)))
        yield window.snapshot
    finally:
        _lane.reset(lane)
        _active.reset(token)
        with window.lock:
            window.key = window.owner = None
            window.rows.clear()


def note(kind, project):
    window = _active.get()
    if window is None:
        return
    try:
        with window.lock:
            if window.key is not None:
                payload = project(window.tag)
                window.rows.append(
                    (len(window.rows), perf_counter_ns() - window.start, _lane.get(), kind, payload)
                )
    except Exception:
        window.incomplete = True


def phase(name):
    """Wrap synchronous owners only. One invocation, even on failure."""

    def decorate(fn):
        @wraps(fn)
        def run(*args, **kwargs):
            if _active.get() is None:
                return fn(*args, **kwargs)
            token = _lane.set(name)
            note("begin", lambda _: ())
            try:
                result = fn(*args, **kwargs)
            except BaseException:
                if name == "selected":
                    note(
                        "selection_interrupted",
                        lambda tag: (tag((args[1] if len(args) > 1 else kwargs["authorization"]).event_id),),
                    )
                note("interrupted", lambda _: ())
                raise
            else:
                note("end", lambda _: ())
                return result
            finally:
                _lane.reset(token)

        return run

    return decorate


def offer(query):
    note(
        "offer",
        lambda tag: (
            tag(query.sha256),
            tag(query.authority.native_world_id),
            tag(query.authority.revision_id),
            tuple(tag(x.assertion_id) for x in query.assertion_matches),
            tuple(tag(x.statement_id) for x in query.matches),
        ),
    )


def granted(grant, family, identities):
    note(
        "grant",
        lambda tag: (tag(grant.query_sha256), tag(grant.event_id), family, tuple(map(tag, identities))),
    )


def delivered(grant, family, result):
    def project(tag):
        reads, missing = result
        if family == "assertion":
            groups = tuple(
                (tag(r.assertion.assertion_id), tuple(tag(s.evidence_ref_id) for s in r.spans)) for r in reads
            )
        else:
            groups = tuple(
                (tag(r.support.statement_id), tag(r.support.source_revision_id), tag(r.support.clause_sha256))
                for r in reads
            )
        return tag(grant.event_id), groups, tuple(map(tag, missing))

    note("delivery", project)


def reservation(budget, key, proof, outcome, proposed=None):
    def project(tag):
        before = budget._charged.get(key, 0), budget._covered.get(key, ())
        after = before if proposed is None else proposed

        def sizes(state):
            return state[0], sum(b - a for a, b in state[1])

        return (tag(key), tag(proof.evidence_ref_id), outcome, sizes(before), sizes(after))

    note("reservation", project)


def usage(call):
    def project(tag):
        values = call.get("usage") or {}
        reported = values.get("status") == "reported"

        def count(key):
            n = values.get(key)
            return n if reported and type(n) is int and n >= 0 else None

        return (
            tag(call.get("provider")),
            tag(call.get("response_model") or call.get("requested_model")),
            tag(call.get("request_id")),
            reported,
            count("input_tokens"),
            count("output_tokens"),
            count("cached_input_tokens"),
            tag(call["cost"]) if "cost" in call else None,
        )

    note("usage", project)


def clauses(completed):
    def project(tag):
        answer = completed.completion
        if hasattr(answer, "citation_map"):
            return tuple(
                (tuple(map(tag, c.evidence_ref_ids)), tuple(map(tag, c.source_read_ids)))
                for c in answer.citation_map.entries
            )
        groups = (
            "native_assertion_citations",
            "native_clause_citations",
            "native_body_citations",
            "saved_source_citations",
        )
        return (
            tag(answer.producing_provider_attempt_id),
            len(answer.answer_segments),
            tuple(
                tuple(
                    (
                        getattr(c, "segment_index", None),
                        tag(getattr(c, "read_event_id", None)),
                        tag(getattr(c, "assertion_id", None)),
                        tag(getattr(c, "evidence_ref_id", None)),
                        tag(getattr(c, "statement_id", None)),
                        tag(getattr(c, "read_revision_id", None)),
                        tag(getattr(c, "source_revision_id", getattr(c, "native_source_revision_id", None))),
                        tag(getattr(c, "clause_sha256", getattr(c, "excerpt_sha256", None))),
                    )
                    for c in getattr(answer, group, ())
                )
                for group in groups
            ),
        )

    note("clauses", project)


def packet(event, prepared):
    note(
        "writer_packet",
        lambda tag: (
            tag(event.provider_attempt_id),
            tag(prepared.body),
            tuple(tag(i) for i in getattr(event, "native_read_event_ids", ())),
            tuple(tag(i) for i in getattr(event, "included_graph_event_ids", ())),
            tuple(tag(i) for i in getattr(event, "included_source_read_event_ids", ())),
        ),
    )


def committed(method, fields, renewer):
    def project(tag):
        claim = renewer._claim
        return (
            tag(method),
            tag(claim.turn_id),
            claim.attempt,
            tuple(
                (
                    tag(event.event_id),
                    getattr(event, "sequence", None),
                    tag(getattr(event, "provider_attempt_id", None)),
                    tag(getattr(event, "authorization_event_id", None)),
                    tag(type(event).__name__),
                )
                for value in fields.values()
                for event in (value if isinstance(value, (list, tuple)) else (value,))
                if hasattr(event, "event_id")
            ),
        )

    note("commit", project)


def first_losses(snapshot, query, family, expected):
    """Compare ordered reference tokens after the turn. Never used by the broker."""
    incomplete, rows = snapshot
    if incomplete or family not in ("assertion", "statement"):
        raise ValueError("Requires a complete measurement and known family")
    offers = [payload for _, _, _, kind, payload in rows if kind == "offer" and payload[0] == query]
    if len(offers) != 1:
        raise ValueError("Require an unambiguous observed offer")
    offered = offers[0][3 if family == "assertion" else 4]
    attempts = []
    pending = {}
    for _, _, _, kind, payload in rows:
        if kind == "grant":
            q, event, lane, ids = payload
            if (q, lane) == (query, family):
                if event in pending:
                    raise ValueError("Overlapping grant retries")
                pending[event] = [ids, None]
                attempts.append(pending[event])
        elif kind == "selection_interrupted":
            pending.pop(payload[0], None)
        elif kind == "delivery" and payload[0] in pending:
            pending.pop(payload[0])[1] = payload
    outcomes = {}
    for ids, result in attempts:
        for identity in ids:
            state = "unknown"
            if result is not None:
                if identity in result[2]:
                    state = "unavailable"
                elif any(row[0] == identity for row in result[1]):
                    state = "delivered"
            outcomes.setdefault(identity, []).append(state)
    return tuple(
        ("absent",) if item not in offered else tuple(outcomes.get(item, ["not_granted"]))
        for item in expected
    )
