from __future__ import annotations


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class FakeDoris:
    def __init__(self) -> None:
        self.executed: list[str] = []

    def execute(self, sql: str, params=None) -> list[dict]:
        self.executed.append(sql)
        return []


def test_model_design_instantiate_and_execute(client, admin_token, app, db_session):
    from app.modules.catalog.models import DataSource

    db_session.add(
        DataSource(
            name="模型执行源",
            type="mysql",
            host="127.0.0.1",
            port=3306,
            database="datapivot",
            username="demo",
            password_enc="x",
        )
    )
    db_session.commit()

    headers = _headers(admin_token)
    layers = client.get("/api/v1/theme-domain-layers", headers=headers)
    assert layers.status_code == 200, layers.text
    assert [item["code"] for item in layers.json()] == ["L1", "L2", "L3"]

    table_layers = client.get("/api/v1/table-layers", headers=headers)
    assert table_layers.status_code == 200, table_layers.text
    assert {item["code"] for item in table_layers.json()} >= {
        "ODS",
        "DWD",
        "DWS",
        "DWM",
        "APP",
    }

    domain = client.post(
        "/api/v1/theme-domains",
        json={
            "layer_id": layers.json()[0]["id"],
            "name": "合同域",
            "code": "contract_domain",
        },
        headers=headers,
    )
    assert domain.status_code == 201, domain.text

    logical = client.post(
        "/api/v1/design-models",
        json={
            "model_type": "logical",
            "name": "合同逻辑模型",
            "code": "logical_contract",
            "attributes": [
                {"code": "project_id", "data_type": "string", "nullable": False},
                {"code": "amount", "data_type": "decimal", "precision": 18},
            ],
        },
        headers=headers,
    )
    assert logical.status_code == 201, logical.text

    app_layer = next(
        item for item in table_layers.json() if item["code"] == "APP"
    )
    physical = client.post(
        f"/api/v1/design-models/{logical.json()['id']}/instantiate",
        json={
            "name": "合同物理模型",
            "code": "physical_contract",
            "table_name": "app_contract_test",
            "layer_id": app_layer["id"],
        },
        headers=headers,
    )
    assert physical.status_code == 201, physical.text
    assert "CREATE TABLE" in physical.json()["ddl"]

    from app.modules.design.router import get_doris_client

    fake = FakeDoris()
    app.dependency_overrides[get_doris_client] = lambda: fake
    executed = client.post(
        f"/api/v1/design-models/{physical.json()['id']}/execute", headers=headers
    )
    assert executed.status_code == 200, executed.text
    assert executed.json()["registered"] is True
    assert fake.executed and "app_contract_test" in fake.executed[0]

    tables = client.get(
        "/api/v1/data-tables", params={"keyword": "app_contract_test"}, headers=headers
    )
    assert tables.status_code == 200, tables.text
    assert tables.json()["total"] == 1
