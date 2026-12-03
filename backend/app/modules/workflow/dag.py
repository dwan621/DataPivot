from __future__ import annotations

from collections.abc import Sequence

from app.errors import ApiError


def topological_order(
    node_keys: Sequence[str], edges: Sequence[tuple[str, str]]
) -> list[str]:
    indegree = {key: 0 for key in node_keys}
    adjacency: dict[str, list[str]] = {key: [] for key in node_keys}
    for source, target in edges:
        adjacency[source].append(target)
        indegree[target] += 1

    ready = [key for key in node_keys if indegree[key] == 0]
    order: list[str] = []
    while ready:
        current = ready.pop(0)
        order.append(current)
        for target in adjacency[current]:
            indegree[target] -= 1
            if indegree[target] == 0:
                ready.append(target)
    if len(order) != len(node_keys):
        raise ApiError("cycle", "工作流存在环", status_code=400)
    return order


def validate_dag(node_keys: Sequence[str], edges: Sequence[tuple[str, str]]) -> None:
    if not node_keys:
        raise ApiError("empty_workflow", "工作流至少需要一个节点", status_code=400)
    if len(set(node_keys)) != len(node_keys):
        raise ApiError("duplicate_node", "节点标识重复", status_code=400)
    keys = set(node_keys)
    for source, target in edges:
        if source not in keys or target not in keys or source == target:
            raise ApiError(
                "invalid_edge", f"无效的连线: {source} -> {target}", status_code=400
            )
    topological_order(node_keys, edges)
