import uuid

from sqlalchemy import select

from app.db import get_session_factory
from app.integrations.mysql_source import SourceColumnSpec, SourceTableSpec
from app.modules.catalog.models import DataSource
from app.modules.catalog.router import get_introspector_factory
from app.security.secrets import decrypt_secret


def _create_datasource(client, token: str, name: str = "test-src") -> dict:
    response = client.post(
        "/api/v1/datasources",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "name": name,
            "host": "127.0.0.1",
            "port": 3306,
            "database": "datapivot_source",
            "username": "reader",
            "password": "secret-password",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_datasource_password_is_encrypted(client, admin_token):
    body = _create_datasource(client, admin_token)
    assert "password" not in body

    with get_session_factory()() as db:
        datasource = db.scalar(select(DataSource).where(DataSource.id == uuid.UUID(body["id"])))
        assert datasource is not None
        assert datasource.password_enc != "secret-password"
        assert decrypt_secret(datasource.password_enc) == "secret-password"


def test_catalog_sync_creates_assets(client, admin_token):
    body = _create_datasource(client, admin_token, name="sync-src")

    class FakeIntrospector:
        def list_tables(self):
            return [
                SourceTableSpec(
                    "project",
                    [
                        SourceColumnSpec("project_id", "varchar(32)", False, True),
                        SourceColumnSpec("budget_cost", "decimal(18,2)", True, False),
                    ],
                )
            ]

    client.app.dependency_overrides[get_introspector_factory] = lambda: (
        lambda datasource: FakeIntrospector()
    )

    response = client.post(
        "/api/v1/catalog/sync",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"datasource_id": body["id"]},
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"tables": 1, "columns": 2}

    listing = client.get(
        "/api/v1/catalog/tables",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    table_id = listing.json()["items"][0]["id"]

    detail = client.get(
        f"/api/v1/catalog/tables/{table_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert detail.status_code == 200
    assert {column["column_name"] for column in detail.json()["columns"]} == {
        "project_id",
        "budget_cost",
    }

    search = client.get(
        "/api/v1/catalog/search?q=proj",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert search.status_code == 200
    assert len(search.json()) == 1

    filtered = client.get(
        "/api/v1/catalog/tables",
        params={"layer": "ods", "owner": "source:sync-src"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1

    empty = client.get(
        "/api/v1/catalog/tables",
        params={"layer": "dws"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert empty.status_code == 200
    assert empty.json()["total"] == 0
