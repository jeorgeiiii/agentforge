"""Every HelixDB call goes through this module (HelixDB slice). HelixDB's query language has changed more than once,
so nothing else in Hephaestus builds HelixDB requests.

What Hephaestus keeps in HelixDB (a copy of the published ontology, rebuilt by graph_sync):
    node   label = object type name; properties ws (workspace id, i64), key (record key as text), src (data source
           id), text_hash (sha256 of the searchable text, absent when there is none) and vec (its vector, f32 array)
    edge   label = link name, from the record holding `via` to the record it points at; property ws
No property values are stored: records are always read back from their own database (masking, freshness and filters
stay in one place). Every request below filters by ws; vector indexes use ws as their tenant property.

Requests are built with HelixDB's Python SDK DSL (helix-db, MIT, pinned) and sent as JSON to POST /v2/query.
"""

from __future__ import annotations

import logging
import math
import threading
from dataclasses import dataclass
from typing import Any, Literal, Protocol

import httpx

from ..config import get_settings
from .common import ServiceError

log = logging.getLogger(__name__)
UNAVAILABLE = "Graph search is not available right now; use find or related."
BATCH = 200  # operations per request


class GraphUnavailable(ServiceError):
    def __init__(self, message: str = UNAVAILABLE) -> None:
        super().__init__(message, 503)


@dataclass
class GraphNode:
    key: str
    src: int
    text_hash: str | None
    vector: list[float] | None


Direction = Literal["out", "in"]


class GraphStore(Protocol):
    def healthy(self) -> bool: ...
    def node_hashes(self, ws: int, type_name: str) -> dict[str, str | None]: ...
    def upsert_nodes(self, ws: int, type_name: str, nodes: list[GraphNode]) -> None: ...
    def delete_nodes(self, ws: int, type_name: str, keys: set[str] | None = None) -> int: ...
    def replace_edges(self, ws: int, link: str, from_type: str, to_type: str, pairs: list[tuple[str, str]]) -> None: ...
    def delete_link(self, ws: int, link: str) -> None: ...
    def similar(self, ws: int, type_name: str, vector: list[float], limit: int) -> list[tuple[str, float]]: ...
    def neighbours(self, ws: int, link: str, type_name: str, keys: list[str],
                   direction: Direction) -> dict[str, list[str]]: ...
    def delete_workspace(self, ws: int) -> None: ...
    def delete_source(self, ws: int, src: int) -> None: ...


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


class MemoryGraph:
    """In-process store: tests and local demos (HELIX_URL=memory://). Not for production (lost on restart)."""

    def __init__(self) -> None:
        self.nodes: dict[tuple[int, str, str], dict[str, Any]] = {}  # (ws, type, key) -> {src, text_hash, vector}
        self.edges: dict[tuple[int, str], dict[str, Any]] = {}       # (ws, link) -> {from, to, pairs}
        self.lock = threading.Lock()

    def healthy(self) -> bool:
        return True

    def node_hashes(self, ws: int, type_name: str) -> dict[str, str | None]:
        return {k: v["text_hash"] for (w, t, k), v in self.nodes.items() if w == ws and t == type_name}

    def upsert_nodes(self, ws: int, type_name: str, nodes: list[GraphNode]) -> None:
        with self.lock:
            for node in nodes:
                self.nodes[(ws, type_name, node.key)] = {"src": node.src, "text_hash": node.text_hash,
                                                         "vector": node.vector}

    def delete_nodes(self, ws: int, type_name: str, keys: set[str] | None = None) -> int:
        with self.lock:
            gone = [n for n in self.nodes if n[0] == ws and n[1] == type_name and (keys is None or n[2] in keys)]
            for n in gone:
                del self.nodes[n]
            return len(gone)

    def replace_edges(self, ws: int, link: str, from_type: str, to_type: str, pairs: list[tuple[str, str]]) -> None:
        with self.lock:
            self.edges[(ws, link)] = {"from": from_type, "to": to_type, "pairs": list(pairs)}

    def delete_link(self, ws: int, link: str) -> None:
        with self.lock:
            self.edges.pop((ws, link), None)

    def similar(self, ws: int, type_name: str, vector: list[float], limit: int) -> list[tuple[str, float]]:
        scored = [(k, _cosine(vector, v["vector"])) for (w, t, k), v in self.nodes.items()
                  if w == ws and t == type_name and v["vector"]]
        return sorted(scored, key=lambda item: -item[1])[:limit]

    def neighbours(self, ws: int, link: str, type_name: str, keys: list[str],
                   direction: Direction) -> dict[str, list[str]]:
        edge = self.edges.get((ws, link))
        result: dict[str, list[str]] = {k: [] for k in keys}
        if edge is None:
            return result
        start, end = (edge["from"], edge["to"]) if direction == "out" else (edge["to"], edge["from"])
        if start != type_name:
            return result
        for a, b in edge["pairs"]:
            here, there = (a, b) if direction == "out" else (b, a)
            if here in result and (ws, start, here) in self.nodes and (ws, end, there) in self.nodes:
                result[here].append(there)
        return result

    def delete_workspace(self, ws: int) -> None:
        with self.lock:
            for n in [n for n in self.nodes if n[0] == ws]:
                del self.nodes[n]
            for e in [e for e in self.edges if e[0] == ws]:
                del self.edges[e]

    def delete_source(self, ws: int, src: int) -> None:
        with self.lock:
            for n in [n for n, v in self.nodes.items() if n[0] == ws and v["src"] == src]:
                del self.nodes[n]


class HttpHelix:
    """A HelixDB server (the `helixdb` container). Writes are not retried after a timeout (one may have committed);
    a 409 conflict is retried once."""

    def __init__(self, url: str, api_key: str = "", timeout: float = 10.0) -> None:
        self.url = url.rstrip("/")
        self.headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {api_key}"} if api_key else {})}
        self.timeout = timeout
        self._indexed: set[tuple[str, str]] = set()

    # --- transport
    def _send(self, batch: Any, op: Literal["read", "write"]) -> dict[str, Any]:
        body = batch.to_query_json()
        for attempt in (1, 2):
            try:
                response = httpx.post(f"{self.url}/v2/query", content=body, timeout=self.timeout,
                                      headers={**self.headers, **({"x-helix-await-durable": "true"} if op == "write" else {})})
            except httpx.HTTPError as error:
                raise GraphUnavailable() from error
            if response.status_code == 409 and op == "write":
                if attempt == 1:
                    continue
                raise ServiceError("The graph database is busy; try again.", 409)
            if response.status_code >= 500:
                raise GraphUnavailable()
            if response.status_code != 200:
                log.warning("HelixDB refused a %s: %s %s", op, response.status_code, response.text[:300])
                raise ServiceError("The graph database refused a request.", 502)
            return response.json() if response.content else {}
        raise ServiceError("The graph database is busy; try again.", 409)

    def healthy(self) -> bool:
        try:
            return httpx.get(f"{self.url}/healthz", timeout=3, headers=self.headers).status_code == 200
        except httpx.HTTPError:
            return False

    # --- helpers (the DSL is imported lazily so the API starts without the package when HelixDB is off)
    @staticmethod
    def _dsl():
        from helixdb import dsl

        return dsl

    def _where(self, type_name: str, ws: int, **equal: Any):
        d = self._dsl()
        predicates = [d.SourcePredicate.eq("ws", ws)] + [d.SourcePredicate.eq(k, v) for k, v in equal.items()]
        return d.g().n_with_label_where(type_name, d.SourcePredicate.and_(predicates))

    def _ensure_indexes(self, type_name: str, dimension: int | None) -> None:
        d = self._dsl()
        wanted = [("eq", type_name)] + ([("vec", type_name)] if dimension else [])
        todo = [w for w in wanted if w not in self._indexed]
        if not todo:
            return
        batch = d.write_batch()
        for i, (kind, label) in enumerate(todo):
            spec = (d.IndexSpec.node_equality(label, "key") if kind == "eq" else
                    d.IndexSpec.node_vector(label, "vec", dimension, d.VectorDistanceMetric.COSINE, tenant_property="ws"))
            batch = batch.var_as(f"i{i}", d.g().create_index_if_not_exists(spec))
        self._send(batch.returning([]), "write")
        self._indexed.update(todo)

    # --- the interface
    def node_hashes(self, ws: int, type_name: str) -> dict[str, str | None]:
        d = self._dsl()
        result = self._send(d.read_batch().var_as("n", self._where(type_name, ws).value_map(["key", "text_hash"]))
                            .returning(["n"]), "read")
        return {str(row["key"]): row.get("text_hash") for row in result.get("n") or []}

    def upsert_nodes(self, ws: int, type_name: str, nodes: list[GraphNode]) -> None:
        if not nodes:
            return
        d = self._dsl()
        self._ensure_indexes(type_name, next((len(n.vector) for n in nodes if n.vector), None))
        existing = set(self.node_hashes(ws, type_name))
        for start in range(0, len(nodes), BATCH):
            batch = d.write_batch()
            for i, node in enumerate(nodes[start:start + BATCH]):
                values = [("src", node.src), ("text_hash", node.text_hash or "")]
                if node.vector:
                    values.append(("vec", d.PropertyValue.f32_array(node.vector)))
                if node.key in existing:
                    step = self._where(type_name, ws, key=node.key)
                    for name, value in values:
                        step = step.set_property(name, value)
                    if not node.vector:  # no searchable text any more (masked or emptied): its old vector goes
                        step = step.remove_property("vec")
                else:
                    step = d.g().add_n(type_name, [("ws", ws), ("key", node.key), *values])
                batch = batch.var_as(f"n{i}", step)
            self._send(batch.returning([]), "write")

    def delete_nodes(self, ws: int, type_name: str, keys: set[str] | None = None) -> int:
        d = self._dsl()
        present = self.node_hashes(ws, type_name)
        gone = [k for k in present if keys is None or k in keys]
        for start in range(0, len(gone), BATCH):
            part = gone[start:start + BATCH]
            predicate = d.SourcePredicate.and_([d.SourcePredicate.eq("ws", ws), d.SourcePredicate.is_in("key", part)])
            self._send(d.write_batch().var_as("d", d.g().n_with_label_where(type_name, predicate).drop())
                       .returning([]), "write")
        return len(gone)

    def replace_edges(self, ws: int, link: str, from_type: str, to_type: str, pairs: list[tuple[str, str]]) -> None:
        """New edges are added first (marked with a new generation), then the older ones are dropped, so readers
        never see the link empty while it is rebuilt (neighbours de-duplicates the overlap)."""
        import secrets

        d = self._dsl()
        gen = secrets.token_hex(6)
        for start in range(0, len(pairs), BATCH // 2):
            batch = d.write_batch()
            for i, (a, b) in enumerate(pairs[start:start + BATCH // 2]):
                batch = (batch.var_as(f"f{i}", self._where(from_type, ws, key=a))
                         .var_as(f"t{i}", self._where(to_type, ws, key=b))
                         .var_as(f"e{i}", d.g().n(d.NodeRef.var(f"f{i}")).add_e(link, d.NodeRef.var(f"t{i}"),
                                                                                  [("ws", ws), ("gen", gen)])))
            self._send(batch.returning([]), "write")
        old = d.g().e_with_label_where(link, d.SourcePredicate.eq("ws", ws)).where(d.Predicate.neq("gen", gen))
        self._send(d.write_batch().var_as("d", old.drop()).returning([]), "write")

    def delete_link(self, ws: int, link: str) -> None:
        d = self._dsl()
        self._send(d.write_batch().var_as("d", d.g().e_with_label_where(link, d.SourcePredicate.eq("ws", ws)).drop())
                   .returning([]), "write")

    def similar(self, ws: int, type_name: str, vector: list[float], limit: int) -> list[tuple[str, float]]:
        d = self._dsl()
        self._ensure_indexes(type_name, len(vector))
        result = self._send(d.read_batch().var_as("s", d.g().vector_search_nodes(type_name, "vec", vector, limit,
                                                                                tenant_value=ws)
                                                  .value_map(["key", "ws"])).returning(["s"]), "read")
        rows = [r for r in result.get("s") or [] if r.get("ws") == ws]  # the index is per tenant; checked again
        # nearest first; the request carries no distance, so the score is the rank (1.0 for the nearest)
        return [(str(r["key"]), round(1.0 - i / max(len(rows), 1), 4)) for i, r in enumerate(rows)]

    def neighbours(self, ws: int, link: str, type_name: str, keys: list[str],
                   direction: Direction) -> dict[str, list[str]]:
        result: dict[str, list[str]] = {k: [] for k in keys}
        d = self._dsl()
        for start in range(0, len(keys), BATCH):
            part = keys[start:start + BATCH]
            batch = d.read_batch()
            for i, key in enumerate(part):
                step = self._where(type_name, ws, key=key)
                step = step.out(link) if direction == "out" else step.in_(link)
                batch = batch.var_as(f"k{i}", step.value_map(["key", "ws"]))
            rows = self._send(batch.returning([f"k{i}" for i in range(len(part))]), "read")
            for i, key in enumerate(part):
                result[key] = list(dict.fromkeys(str(r["key"]) for r in rows.get(f"k{i}") or [] if r.get("ws") == ws))
        return result

    def delete_workspace(self, ws: int) -> None:
        d = self._dsl()
        self._send(d.write_batch().var_as("d", d.g().n_where(d.SourcePredicate.eq("ws", ws)).drop()).returning([]),
                   "write")

    def delete_source(self, ws: int, src: int) -> None:
        d = self._dsl()
        predicate = d.SourcePredicate.and_([d.SourcePredicate.eq("ws", ws), d.SourcePredicate.eq("src", src)])
        self._send(d.write_batch().var_as("d", d.g().n_where(predicate).drop()).returning([]), "write")


_stores: dict[str, GraphStore] = {}


def get_store() -> GraphStore | None:
    """The configured store, or None when HelixDB is off (HELIX_URL empty)."""
    settings = get_settings()
    url = (settings.helix_url or "").strip()
    if not url:
        return None
    if url not in _stores:
        _stores[url] = MemoryGraph() if url == "memory://" else HttpHelix(url, settings.helix_api_key)
    return _stores[url]


def require_store() -> GraphStore:
    store = get_store()
    if store is None or not store.healthy():
        raise GraphUnavailable()
    return store
