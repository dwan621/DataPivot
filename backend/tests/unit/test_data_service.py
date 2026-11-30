import uuid

import pytest

from app.errors import ApiError
from app.modules.dashboard.service import DashboardService
from app.modules.service_gateway.schemas import DataApiCreate
from app.modules.service_gateway.service import ServiceGateway


def _gateway(db_session):
    return ServiceGateway(db_session, executor=lambda api, params: (["value"], [[1]]))


def _api(gateway):
    return gateway.create_api(
        DataApiCreate(
            name="回款率 API",
            code=f"api-{uuid.uuid4().hex[:8]}",
            metric_code="collection_rate",
        )
    )


def test_api_key_required(db_session):
    gateway = _gateway(db_session)
    api = _api(gateway)
    with pytest.raises(ApiError):
        gateway.invoke(api.code, {}, None)


def test_invoke_with_key_and_log(db_session):
    gateway = _gateway(db_session)
    api = _api(gateway)
    key = gateway.create_key("tester")
    result = gateway.invoke(api.code, {}, key.key)
    assert result.rows == [[1]]
    logs = gateway.list_logs(api.code, 10, 0)
    assert len(logs) == 1


def test_dashboard_required_cards():
    body = DashboardService(None).project_ops()
    assert {
        "contract_amount",
        "output_value",
        "revenue",
        "gross_margin",
        "collection_rate",
    } <= set(body.cards)
