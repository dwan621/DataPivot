from __future__ import annotations

from typing import Any

METRIC_SQL = (
    "SELECT stat_month, "
    "ROUND(SUM(paid_amount) / NULLIF(SUM(contract_amount), 0) * 100, 2) "
    "AS collection_rate "
    "FROM dws_project_monthly "
    "WHERE stat_month BETWEEN :start_month AND :end_month {{filters}} "
    "GROUP BY stat_month ORDER BY stat_month"
)


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client: Any, username: str) -> str:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": "DataPivot@2026"},
    )
    assert response.status_code == 200, response.text
    return str(response.json()["access_token"])


def _create_metric(client: Any, token: str) -> dict[str, Any]:
    response = client.post(
        "/api/v1/metrics",
        headers=_headers(token),
        json={
            "code": "collection_rate",
            "name": "回款率",
            "type": "atomic",
            "description": "回款金额 / 应收合同金额",
            "formula": "回款金额 / 合同金额 × 100%",
            "sql_template": METRIC_SQL,
            "source_tables": ["dws_project_monthly"],
            "dimensions": [],
        },
    )
    assert response.status_code in {201, 409}, response.text
    if response.status_code == 201:
        return response.json()
    listing = client.get("/api/v1/metrics?page_size=200", headers=_headers(token))
    assert listing.status_code == 200, listing.text
    for item in listing.json()["items"]:
        if item["code"] == "collection_rate":
            return item
    raise AssertionError("collection_rate metric not found after conflict")


def test_model_gateway_fallback(client: Any, admin_token: str) -> None:
    headers = _headers(admin_token)
    broken = client.post(
        "/api/v1/ai/providers",
        headers=headers,
        json={
            "name": "broken",
            "type": "openai_compatible",
            "base_url": "http://127.0.0.1:9/v1",
            "timeout_s": 1,
        },
    )
    assert broken.status_code == 201, broken.text

    model = client.post(
        "/api/v1/ai/models",
        headers=headers,
        json={
            "provider_id": broken.json()["id"],
            "name": "broken-chat",
            "display_name": "Broken Chat",
            "capability": "chat",
            "is_default": True,
            "priority": 1,
        },
    )
    assert model.status_code == 201, model.text

    response = client.post(
        "/api/v1/ai/gateway/test",
        headers=headers,
        json={"message": "ping"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["model"] == "mock-chat"
    assert body["fallback_used"] is True

    usage = client.get("/api/v1/ai/usage", headers=headers)
    assert usage.status_code == 200
    assert usage.json()["calls"] >= 2
    assert usage.json()["failed"] >= 1


def test_model_quota_returns_429(client: Any, admin_token: str) -> None:
    headers = _headers(admin_token)
    me = client.get("/api/v1/auth/me", headers=headers).json()
    quota = client.put(
        "/api/v1/ai/quotas",
        headers=headers,
        json={
            "scope": "user",
            "subject": me["id"],
            "daily_call_limit": 1,
            "daily_token_limit": 100000,
        },
    )
    assert quota.status_code == 200, quota.text

    first = client.post(
        "/api/v1/ai/gateway/test", headers=headers, json={"message": "ping"}
    )
    assert first.status_code == 200, first.text
    second = client.post(
        "/api/v1/ai/gateway/test", headers=headers, json={"message": "ping"}
    )
    assert second.status_code == 429, second.text
    assert second.json()["title"] == "quota_exceeded"


def test_knowledge_ingest_and_hybrid_search(client: Any, admin_token: str) -> None:
    headers = _headers(admin_token)
    created = client.post(
        "/api/v1/ai/knowledge/documents",
        headers=headers,
        json={
            "title": "回款率特殊规则说明",
            "content": (
                "回款率统计需要剔除内部关联交易，并按项目所属区域汇总。"
                "跨期回款计入实际到账月份，不得回溯调整历史月份。"
            ),
            "tags": ["回款率", "规则"],
        },
    )
    assert created.status_code == 201, created.text
    document = created.json()
    assert document["status"] == "ready"
    assert document["chunk_count"] >= 1

    search = client.post(
        "/api/v1/ai/knowledge/search",
        headers=headers,
        json={"query": "回款率统计口径", "top_k": 5},
    )
    assert search.status_code == 200, search.text
    citations = search.json()["citations"]
    assert citations
    assert any("回款率" in citation["title"] for citation in citations)

    detail = client.get(
        f"/api/v1/ai/knowledge/documents/{document['id']}", headers=headers
    )
    assert detail.status_code == 200
    assert detail.json()["chunks"][0]["chunk_index"] == 0


def test_knowledge_acl_filters_restricted_documents(
    client: Any, admin_token: str
) -> None:
    response = client.post(
        "/api/v1/ai/knowledge/documents",
        headers=_headers(admin_token),
        json={
            "title": "绝密回款口径",
            "content": "绝密回款口径Z9 仅数据工程师可见，包含结算折扣审批规则。",
            "visibility": "restricted",
            "allowed_roles": ["engineer"],
        },
    )
    assert response.status_code == 201, response.text
    restricted = response.json()

    analyst_token = _login(client, "analyst")
    analyst = client.post(
        "/api/v1/ai/knowledge/search",
        headers=_headers(analyst_token),
        json={"query": "绝密回款口径Z9", "top_k": 5},
    )
    assert analyst.status_code == 200
    assert all(
        citation["title"] != "绝密回款口径" for citation in analyst.json()["citations"]
    )
    analyst_list = client.get(
        "/api/v1/ai/knowledge/documents?page_size=200",
        headers=_headers(analyst_token),
    )
    assert analyst_list.status_code == 200
    assert all(
        item["title"] != "绝密回款口径" for item in analyst_list.json()["items"]
    )
    analyst_detail = client.get(
        f"/api/v1/ai/knowledge/documents/{restricted['id']}",
        headers=_headers(analyst_token),
    )
    assert analyst_detail.status_code == 403

    engineer_token = _login(client, "engineer")
    engineer = client.post(
        "/api/v1/ai/knowledge/search",
        headers=_headers(engineer_token),
        json={"query": "绝密回款口径Z9", "top_k": 5},
    )
    assert engineer.status_code == 200
    assert any(
        citation["title"] == "绝密回款口径"
        for citation in engineer.json()["citations"]
    )
    engineer_detail = client.get(
        f"/api/v1/ai/knowledge/documents/{restricted['id']}",
        headers=_headers(engineer_token),
    )
    assert engineer_detail.status_code == 200


def test_qa_metric_question_returns_sql_and_chart(
    client: Any, admin_token: str
) -> None:
    headers = _headers(admin_token)
    _create_metric(client, admin_token)
    response = client.post(
        "/api/v1/qa/ask",
        headers=headers,
        json={"question": "回款率最近6个月趋势"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["kind"] == "metric"
    assert body["metric"]["code"] == "collection_rate"
    assert body["sql"].lstrip().upper().startswith("SELECT")
    assert body["data_source"] == "demo"
    assert body["chart"]["type"] == "line"
    assert len(body["rows"]) == 6
    assert len(body["chart"]["x"]) == 6
    assert "口径" in body["answer"]

    sessions = client.get("/api/v1/qa/sessions", headers=headers)
    assert sessions.status_code == 200
    assert len(sessions.json()) >= 1
    session_id = sessions.json()[0]["id"]
    messages = client.get(
        f"/api/v1/qa/sessions/{session_id}/messages", headers=headers
    )
    assert messages.status_code == 200
    assert len(messages.json()) == 2


def test_qa_stream_emits_answer(client: Any, admin_token: str) -> None:
    headers = _headers(admin_token)
    _create_metric(client, admin_token)
    response = client.post(
        "/api/v1/qa/ask/stream",
        headers=headers,
        json={"question": "回款率本月情况"},
    )
    assert response.status_code == 200
    assert "event: answer" in response.text
    assert "collection_rate" in response.text


def test_qa_knowledge_question_uses_citations(client: Any, admin_token: str) -> None:
    response = client.post(
        "/api/v1/qa/ask",
        headers=_headers(admin_token),
        json={"question": "数据分级与共享规范是什么？"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["kind"] in {"knowledge", "unknown"}
    assert body["citations"]
    assert any("分级" in citation["title"] for citation in body["citations"])
