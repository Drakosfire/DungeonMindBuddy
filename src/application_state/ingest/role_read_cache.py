"""Reuse an immutable role graph after reading its exact current App inputs."""

from dataclasses import dataclass
from hashlib import sha256
from json import loads

from psycopg.adapt import Loader
from psycopg.rows import tuple_row

from graph_memory.extraction.corpus_reader.role_graph import RoleGraph
from .role_decisions import read_decision_rows, replay_decision_rows
from .role_publication import _project_snapshot, _snapshot


_MAX_INPUT_BYTES = 16 * 1024 * 1024
_MAX_RETAINED_ROLES = 20_000
_MAX_REVIEW_REFERENCES = 250_000


class _RawJson(Loader):
    def load(self, data):
        return bytes(data)


@dataclass(frozen=True)
class _RetainedRoles:
    binding: tuple[str, str, int]
    digest: bytes
    graph: RoleGraph


def _digest_inputs(documents, decisions):
    digest = sha256()
    for document in documents:
        size = -1 if document is None else len(document)
        digest.update(size.to_bytes(8, "big", signed=True))
        if document is not None:
            digest.update(document)
    for identifier, payload in decisions:
        key = identifier.encode("utf-8")
        digest.update(len(key).to_bytes(8, "big"))
        digest.update(key)
        digest.update(len(payload).to_bytes(8, "big"))
        digest.update(payload)
    return digest.digest()


class RoleGraphReadCache:
    """Retain a populated and an empty projection under their exact App inputs."""

    def __init__(self):
        self._last: _RetainedRoles | None = None
        self._empty: _RetainedRoles | None = None

    def retained_digest(self, binding, graph: RoleGraph) -> bytes | None:
        """Identify a role graph already matched against the caller's App inputs."""
        for retained in (self._last, self._empty):
            if retained is not None and retained.binding == binding and retained.graph is graph:
                return retained.digest
        return None

    def read(self, conn, binding) -> RoleGraph:
        """Read receipts and decisions through the caller's repeatable read snapshot."""
        with conn.cursor(row_factory=tuple_row) as cur:
            cur.adapters.register_loader("jsonb", _RawJson)
            document_rows = _snapshot(cur, *binding, include_recaps=True)
            decision_rows = tuple(read_decision_rows(cur, binding))

        size = sum(len(doc) for doc in document_rows if doc is not None)
        size += sum(
            len(identifier.encode("utf-8")) + len(payload) for identifier, payload in decision_rows
        )
        digest = _digest_inputs(document_rows, decision_rows) if size <= _MAX_INPUT_BYTES else None
        for retained in (self._last, self._empty):
            if retained is not None and retained.binding == binding and retained.digest == digest:
                return retained.graph

        documents = tuple(loads(doc) if doc is not None else None for doc in document_rows)
        decisions = ((identifier, loads(payload)) for identifier, payload in decision_rows)
        del document_rows, decision_rows
        graph = _project_snapshot(
            binding[0],
            documents,
            lambda current, role_endpoints: replay_decision_rows(
                binding[0], current=current, endpoints=role_endpoints, rows=decisions,
            ),
        )
        if (
            digest is not None
            and len(graph.roles) <= _MAX_RETAINED_ROLES
            and sum(
                len(candidate.supporting_roles) + len(candidate.cited_roles)
                for candidate in graph.review_candidates.values()
            ) <= _MAX_REVIEW_REFERENCES
        ):
            retained = _RetainedRoles(binding, digest, graph)
            if graph.claims or graph.roles:
                self._last = retained
            else:
                self._empty = retained
        return graph
