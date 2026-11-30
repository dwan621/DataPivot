import httpx
import pytest

from app.config import Settings
from app.integrations.doris import DorisClient, DorisError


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
