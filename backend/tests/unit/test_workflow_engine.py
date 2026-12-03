from __future__ import annotations

import pytest

from app.errors import ApiError
from app.modules.workflow.dag import topological_order, validate_dag


def test_topological_order_respects_dependencies():
    order = topological_order(["a", "b", "c", "d"], [("a", "b"), ("b", "c")])
    assert order.index("a") < order.index("b") < order.index("c")
    assert set(order) == {"a", "b", "c", "d"}


def test_cycle_is_rejected():
    with pytest.raises(ApiError) as exc:
        validate_dag(["a", "b"], [("a", "b"), ("b", "a")])
    assert exc.value.code == "cycle"


def test_edge_to_unknown_node_is_rejected():
    with pytest.raises(ApiError) as exc:
        validate_dag(["a"], [("a", "missing")])
    assert exc.value.code == "invalid_edge"


def test_empty_workflow_is_rejected():
    with pytest.raises(ApiError) as exc:
        validate_dag([], [])
    assert exc.value.code == "empty_workflow"
