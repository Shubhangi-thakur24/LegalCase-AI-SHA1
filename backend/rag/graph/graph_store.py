"""In-memory evidence-linked graph store for legal documents.

Provides entity/relationship nodes with uniqueness constraints and
document/chunk provenance tracking. No external server required --
the graph lives in memory and is loaded on demand to keep RAM usage
proportional to active case activity.
"""

from __future__ import annotations

import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class GraphNode:
    """A node in the evidence graph."""

    node_id: str
    node_type: str  # "document", "chunk", "entity"
    properties: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class GraphEdge:
    """A directed edge in the evidence graph."""

    edge_id: str
    source_node_id: str
    target_node_id: str
    edge_type: str  # "MENTIONS", "CONTAINS", "RELATES_TO"
    properties: dict[str, Any] = field(default_factory=dict)


class EvidenceGraph:
    """In-memory graph linking documents, chunks, and extracted entities.

    Uniqueness constraints:
      - Document nodes: keyed by document_id (one per document).
      - Chunk nodes: keyed by (document_id, chunk_index).
      - Entity nodes: keyed by (normalized_name, entity_type, document_id)
        so the same entity mentioned in different documents gets distinct
        nodes, while repeated mentions within one document collapse to one.

    Provenance:
      - Every entity and relationship records the source document_id and
        chunk_id it was extracted from.
    """

    def __init__(self) -> None:
        self._nodes: dict[str, GraphNode] = {}
        self._edges: dict[str, GraphEdge] = {}
        # Indexes for fast lookup.
        self._node_by_doc: dict[str, str] = {}  # document_id -> node_id
        self._chunk_by_doc_index: dict[tuple[str, int], str] = (
            {}
        )  # (document_id, chunk_index) -> node_id
        self._entity_key_to_node: dict[tuple[str, str, str], str] = (
            {}
        )  # (name, type, doc_id) -> node_id
        self._edges_by_source: dict[str, list[str]] = defaultdict(list)
        self._edges_by_target: dict[str, list[str]] = defaultdict(list)
        self._entities_by_type: dict[str, list[str]] = defaultdict(list)

    # ------------------------------------------------------------------
    # Node management (idempotent / uniqueness enforced)
    # ------------------------------------------------------------------

    def add_document_node(
        self,
        *,
        document_id: str,
        case_id: str,
        filename: str,
        status: str = "PROCESSED",
        language: str | None = None,
    ) -> str:
        """Add or return the existing document node."""
        if document_id in self._node_by_doc:
            return self._node_by_doc[document_id]

        node_id = f"doc:{document_id}"
        node = GraphNode(
            node_id=node_id,
            node_type="document",
            properties={
                "document_id": document_id,
                "case_id": case_id,
                "filename": filename,
                "status": status,
                "language": language or "unknown",
            },
        )
        self._nodes[node_id] = node
        self._node_by_doc[document_id] = node_id
        return node_id

    def add_chunk_node(
        self,
        *,
        document_id: str,
        case_id: str,
        chunk_index: int,
        text: str,
        page_number: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Add or return the existing chunk node."""
        key = (document_id, chunk_index)
        if key in self._chunk_by_doc_index:
            return self._chunk_by_doc_index[key]

        node_id = f"chunk:{document_id}:{chunk_index}"
        node = GraphNode(
            node_id=node_id,
            node_type="chunk",
            properties={
                "document_id": document_id,
                "case_id": case_id,
                "chunk_index": chunk_index,
                "text": text[:2000],  # truncate stored text
                "page_number": page_number,
                "metadata": metadata or {},
            },
        )
        self._nodes[node_id] = node
        self._chunk_by_doc_index[key] = node_id
        return node_id

    def add_entity_node(
        self,
        *,
        name: str,
        entity_type: str,
        document_id: str,
        chunk_id: str | None = None,
        case_id: str | None = None,
        properties: dict[str, Any] | None = None,
    ) -> str:
        """Add or return an entity node, keyed by (name, type, document_id)."""
        normalized_name = " ".join(name.strip().split())
        key = (normalized_name.lower(), entity_type.lower(), document_id)

        existing = self._entity_key_to_node.get(key)
        if existing is not None:
            return existing

        node_id = f"entity:{uuid.uuid4().hex[:12]}"
        node = GraphNode(
            node_id=node_id,
            node_type="entity",
            properties={
                "name": normalized_name,
                "entity_type": entity_type,
                "document_id": document_id,
                "chunk_id": chunk_id,
                "case_id": case_id,
                **(properties or {}),
            },
        )
        self._nodes[node_id] = node
        self._entity_key_to_node[key] = node_id
        self._entities_by_type[entity_type.lower()].append(node_id)
        return node_id

    # ------------------------------------------------------------------
    # Edge management
    # ------------------------------------------------------------------

    def add_edge(
        self,
        *,
        source_node_id: str,
        target_node_id: str,
        edge_type: str,
        document_id: str | None = None,
        chunk_id: str | None = None,
        properties: dict[str, Any] | None = None,
    ) -> str:
        """Add a directed edge (idempotent by source+target+type)."""
        for existing_id in self._edges_by_source.get(source_node_id, []):
            existing = self._edges[existing_id]
            if (
                existing.target_node_id == target_node_id
                and existing.edge_type == edge_type
            ):
                return existing_id

        edge_id = f"edge:{uuid.uuid4().hex[:12]}"
        edge = GraphEdge(
            edge_id=edge_id,
            source_node_id=source_node_id,
            target_node_id=target_node_id,
            edge_type=edge_type,
            properties={
                "document_id": document_id,
                "chunk_id": chunk_id,
                **(properties or {}),
            },
        )
        self._edges[edge_id] = edge
        self._edges_by_source[source_node_id].append(edge_id)
        self._edges_by_target[target_node_id].append(edge_id)
        return edge_id

    def link_document_chunk(
        self, *, document_id: str, chunk_index: int
    ) -> None:
        """Create CONTAINS edge from document node to chunk node."""
        doc_node = self._node_by_doc.get(document_id)
        chunk_node = self._chunk_by_doc_index.get((document_id, chunk_index))
        if doc_node and chunk_node:
            self.add_edge(
                source_node_id=doc_node,
                target_node_id=chunk_node,
                edge_type="CONTAINS",
                document_id=document_id,
            )

    def link_entity_mention(
        self, *, entity_node_id: str, document_id: str, chunk_id: str | None = None
    ) -> None:
        """Create MENTIONS edge from document/chunk to entity node."""
        source = None
        if chunk_id:
            # find chunk node by id
            for nid, node in self._nodes.items():
                if node.node_id == chunk_id:
                    source = nid
                    break
        if source is None:
            source = self._node_by_doc.get(document_id)
        if source and entity_node_id:
            self.add_edge(
                source_node_id=source,
                target_node_id=entity_node_id,
                edge_type="MENTIONS",
                document_id=document_id,
                chunk_id=chunk_id,
            )

    def link_entity_relationship(
        self,
        *,
        source_entity_id: str,
        target_entity_id: str,
        relationship_type: str,
        document_id: str | None = None,
        chunk_id: str | None = None,
    ) -> None:
        """Create RELATES_TO edge between two entity nodes."""
        self.add_edge(
            source_node_id=source_entity_id,
            target_node_id=target_entity_id,
            edge_type="RELATES_TO",
            document_id=document_id,
            chunk_id=chunk_id,
            properties={"relationship_type": relationship_type},
        )

    # ------------------------------------------------------------------
    # Query
    # ------------------------------------------------------------------

    def get_node(self, node_id: str) -> GraphNode | None:
        return self._nodes.get(node_id)

    def get_document_node(self, document_id: str) -> str | None:
        return self._node_by_doc.get(document_id)

    def get_chunk_node(
        self, document_id: str, chunk_index: int
    ) -> str | None:
        return self._chunk_by_doc_index.get((document_id, chunk_index))

    def get_entities_for_document(
        self, document_id: str
    ) -> list[GraphNode]:
        """Return all entity nodes extracted from a document."""
        return [
            node
            for node in self._nodes.values()
            if node.node_type == "entity"
            and node.properties.get("document_id") == document_id
        ]

    def get_entities_for_case(
        self, case_id: str
    ) -> list[GraphNode]:
        """Return all entity nodes extracted from documents in a case."""
        return [
            node
            for node in self._nodes.values()
            if node.node_type == "entity"
            and node.properties.get("case_id") == case_id
        ]

    def find_entities_by_name(
        self,
        name: str,
        entity_type: str | None = None,
        case_id: str | None = None,
    ) -> list[GraphNode]:
        """Find entity nodes by normalized name (case-insensitive)."""
        normalized = " ".join(name.strip().split()).lower()
        results: list[GraphNode] = []
        for node in self._nodes.values():
            if node.node_type != "entity":
                continue
            if case_id is not None and node.properties.get("case_id") != case_id:
                continue
            if node.properties.get("name", "").lower() != normalized:
                continue
            if entity_type is not None and node.properties.get(
                "entity_type", ""
            ).lower() != entity_type.lower():
                continue
            results.append(node)
        return results

    def get_related_entities(
        self, entity_node_id: str, max_hops: int = 2
    ) -> list[tuple[str, str, str]]:
        """BFS traversal returning (edge_type, target_node_id, target_name)."""
        visited: set[str] = {entity_node_id}
        frontier: deque[tuple[str, int]] = deque([(entity_node_id, 0)])
        results: list[tuple[str, str, str]] = []

        while frontier:
            current_id, depth = frontier.popleft()
            if depth >= max_hops:
                continue
            for edge_id in self._edges_by_source.get(current_id, []):
                edge = self._edges[edge_id]
                target_id = edge.target_node_id
                if target_id in visited:
                    continue
                visited.add(target_id)
                target = self._nodes.get(target_id)
                if target:
                    results.append(
                        (
                            edge.edge_type,
                            target_id,
                            target.properties.get("name", target_id),
                        )
                    )
                    frontier.append((target_id, depth + 1))
        return results

    def stats(self) -> dict[str, int]:
        """Return graph statistics."""
        return {
            "total_nodes": len(self._nodes),
            "document_nodes": sum(
                1 for n in self._nodes.values() if n.node_type == "document"
            ),
            "chunk_nodes": sum(
                1 for n in self._nodes.values() if n.node_type == "chunk"
            ),
            "entity_nodes": sum(
                1 for n in self._nodes.values() if n.node_type == "entity"
            ),
            "total_edges": len(self._edges),
        }

    def clear(self) -> None:
        """Clear all graph data (for memory management)."""
        self._nodes.clear()
        self._edges.clear()
        self._node_by_doc.clear()
        self._chunk_by_doc_index.clear()
        self._entity_key_to_node.clear()
        self._edges_by_source.clear()
        self._edges_by_target.clear()
        self._entities_by_type.clear()
