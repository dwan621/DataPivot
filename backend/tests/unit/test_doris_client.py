import httpx
import pytest

from app.config import Settings
from app.integrations.doris import DorisClient, DorisError, format_named_params


def test_format_named_params_escapes_percent_and_converts_names():
    sql, params = format_named_params(
        "SELECT DATE_FORMAT(d, '%Y-%m') FROM t "
        "WHERE d BETWEEN :start AND :end",
        {"start": 1, "end": 2},
    )
    assert "%%Y-%%m" in sql
    assert "%(start)s" in sql
    assert "%(end)s" in sql
    assert params == {"start": 1, "end": 2}


def test_format_named_params_leaves_positional_sql_untouched():
    sql, params = format_named_params("SHOW TABLES LIKE %s", ("ods_payment",))
    assert sql == "SHOW TABLES LIKE %s"
    assert params == ("ods_payment",)


def _settings() -> Settings:
    return Settings(secret_key="x" * 40, doris_host="doris", doris_http_port=8030)


def test_stream_load_posts_to_doris():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["label"] = request.headers.get("label")
        captured["body"] = request.content.decode()
        return httpx.Response(200, json={"Status": "Success", "NumberLoadedRows": 2})

    client = httpx.Client(
        base_url="http://doris:8030",
        transport=httpx.MockTransport(handler),
    )
    doris = DorisClient(_settings(), http_client=client)
    loaded = doris.stream_load(
        "ods_project",
        [{"project_id": "P1"}, {"project_id": "P2"}],
        ["project_id"],
    )
    assert loaded == 2
    assert captured["url"].endswith("/api/datapivot/ods_project/_stream_load")
    assert captured["label"].startswith("datapivot_ods_project_")
    assert "P1" in captured["body"]


def test_stream_load_raises_on_doris_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"Status": "Fail", "Message": "bad rows"})

    client = httpx.Client(
        base_url="http://doris:8030",
        transport=httpx.MockTransport(handler),
    )
    doris = DorisClient(_settings(), http_client=client)
    with pytest.raises(DorisError):
        doris.stream_load("ods_project", [{"project_id": "P1"}], ["project_id"])


def test_stream_load_follows_redirect_to_published_be_port():
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        if request.url.port == 8041:
            return httpx.Response(
                200, json={"Status": "Success", "NumberLoadedRows": 1}
            )
        return httpx.Response(
            307,
            headers={
                "Location": (
                    "http://172.29.0.3:8040/api/datapivot/"
                    "ods_project/_stream_load?"
                )
            },
        )

    settings = Settings(
        secret_key="x" * 40,
        doris_host="127.0.0.1",
        doris_http_port=8030,
        doris_be_http_port=8041,
    )
    client = httpx.Client(
        base_url="http://127.0.0.1:8030",
        transport=httpx.MockTransport(handler),
    )
    doris = DorisClient(settings, http_client=client)
    loaded = doris.stream_load(
        "ods_project", [{"project_id": "P1"}], ["project_id"]
    )
    assert loaded == 1
    assert seen[-1].startswith("http://127.0.0.1:8041/")
