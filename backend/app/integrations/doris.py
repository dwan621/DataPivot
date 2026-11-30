from __future__ import annotations

import base64
import json
import re
import uuid
from typing import Any

import httpx
import pymysql

from app.config import Settings


class DorisError(RuntimeError):
    pass


_NAMED_PARAM = re.compile(r":([A-Za-z_][A-Za-z0-9_]*)")


def format_named_params(
    sql: str, params: tuple[Any, ...] | dict[str, Any] | None
) -> tuple[str, tuple[Any, ...] | dict[str, Any] | None]:
    """Convert sqlglot-style ``:name`` params to pymysql pyformat."""
    if not isinstance(params, dict):
        return sql, params
    escaped = sql.replace("%", "%%")
    return _NAMED_PARAM.sub(r"%(\1)s", escaped), params


class DorisClient:
    def __init__(
        self,
        settings: Settings,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.settings = settings
        self._http = http_client or httpx.Client(
            base_url=f"http://{settings.doris_host}:{settings.doris_http_port}",
            timeout=60.0,
        )
        credentials = f"{settings.doris_user}:{settings.doris_password}"
        self._auth = "Basic " + base64.b64encode(credentials.encode("utf-8")).decode("ascii")

    def execute(
        self, sql: str, params: tuple[Any, ...] | dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        connection = pymysql.connect(
            host=self.settings.doris_host,
            port=self.settings.doris_port,
            user=self.settings.doris_user,
            password=self.settings.doris_password,
            database=self.settings.doris_database,
            connect_timeout=5,
            read_timeout=60,
            write_timeout=60,
            cursorclass=pymysql.cursors.DictCursor,
        )
        sql, params = format_named_params(sql, params)
        try:
            with connection.cursor() as cursor:
                cursor.execute(sql, params)
                rows = cursor.fetchall()
            connection.commit()
            return list(rows)
        finally:
            connection.close()

    def table_exists(self, table: str) -> bool:
        rows = self.execute("SHOW TABLES LIKE %s", (table,))
        return bool(rows)

    def create_table(self, ddl: str) -> None:
        self.execute(ddl)

    def stream_load(self, table: str, rows: list[dict], columns: list[str]) -> int:
        if not rows:
            return 0
        label = f"datapivot_{table}_{uuid.uuid4().hex}"
        body = "\n".join(
            json.dumps(
                {column: row.get(column) for column in columns},
                ensure_ascii=False,
                default=str,
            )
            for row in rows
        )
        path = f"/api/{self.settings.doris_database}/{table}/_stream_load"
        headers = {
            "Authorization": self._auth,
            "label": label,
            "format": "json",
            "read_json_by_line": "true",
            "Expect": "100-continue",
        }
        content = body.encode("utf-8")
        response = self._http.put(path, content=content, headers=headers)
        if response.status_code in (301, 302, 307, 308):
            location = response.headers.get("location")
            if not location:
                raise DorisError("Stream Load 重定向缺少 Location")
            target = httpx.URL(location)
            retry_url = str(
                httpx.URL(
                    scheme="http",
                    host=self.settings.doris_host,
                    port=self.settings.doris_be_http_port,
                    path=target.path,
                    query=target.query,
                )
            )
            response = self._http.put(retry_url, content=content, headers=headers)
        response.raise_for_status()
        payload = response.json()
        if payload.get("Status") != "Success":
            raise DorisError(payload.get("Message") or payload)
        return int(payload.get("NumberLoadedRows", len(rows)))
