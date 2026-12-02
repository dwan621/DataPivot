from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.integrations.lineage import parse_lineage
from app.modules.catalog.models import LineageEdge


@dataclass
class LineageGraph:
    nodes: list[str] = field(default_factory=list)
    edges: list[dict[str, str]] = field(default_factory=list)


class LineageService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def record(self, sql: str, job_id: str | None = None) -> None:
        result = parse_lineage(sql)
        if job_id:
            self.db.execute(delete(LineageEdge).where(LineageEdge.job_id == job_id))
        existing = {
            (edge.source_id, edge.target_id) for edge in self.db.scalars(select(LineageEdge))
        }
        for edge in result.edges:
            if (edge.source, edge.target) in existing:
                continue
            self.db.add(
                LineageEdge(
                    source_type="table",
                    source_id=edge.source,
                    target_type="table",
                    target_id=edge.target,
                    edge_type=edge.edge_type,
                    job_id=job_id,
                )
            )
        self.db.commit()

    def record_edge(self, source: str, target: str, job_id: str | None = None) -> None:
        existing = self.db.scalar(
            select(LineageEdge).where(
                LineageEdge.source_id == source,
                LineageEdge.target_id == target,
            )
        )
        if existing is not None:
            return
        self.db.add(
            LineageEdge(
                source_type="table",
                source_id=source,
                target_type="table",
                target_id=target,
                edge_type="table",
                job_id=job_id,
            )
        )
        self.db.commit()

    def _walk(self, table: str, depth: int, direction: str) -> LineageGraph:
        graph = LineageGraph(nodes=[table])
        frontier = {table}
        seen_edges: set[tuple[str, str]] = set()
        for _ in range(depth):
            if not frontier:
                break
            if direction == "upstream":
                rows = self.db.scalars(
                    select(LineageEdge).where(LineageEdge.target_id.in_(frontier))
                )
                pairs = [(edge.source_id, edge.target_id) for edge in rows]
            else:
                rows = self.db.scalars(
                    select(LineageEdge).where(LineageEdge.source_id.in_(frontier))
                )
                pairs = [(edge.source_id, edge.target_id) for edge in rows]
            next_frontier: set[str] = set()
            for source, target in pairs:
                if (source, target) in seen_edges:
                    continue
                seen_edges.add((source, target))
                graph.edges.append({"source": source, "target": target})
                node = source if direction == "upstream" else target
                if node not in graph.nodes:
                    graph.nodes.append(node)
                next_frontier.add(node)
            frontier = next_frontier
        return graph

    def upstream(self, table: str, depth: int = 3) -> LineageGraph:
        return self._walk(table, depth, "upstream")

    def downstream(self, table: str, depth: int = 3) -> LineageGraph:
        return self._walk(table, depth, "downstream")

    def impact(self, table: str, depth: int = 5) -> dict:
        graph = self.downstream(table, depth)
        return {
            "table": table,
            "downstream_tables": [node for node in graph.nodes if node != table],
            "edges": graph.edges,
            "depth": depth,
        }


def record_lineage_safely(db: Session, sql: str, job_id: str | None = None) -> None:
    try:
        LineageService(db).record(sql, job_id)
    except Exception:
        db.rollback()


def resolve_uuid(value: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(value)
    except ValueError:
        return None
