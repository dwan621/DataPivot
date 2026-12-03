from __future__ import annotations


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_standard_norms_links_and_elements(client, admin_token):
    headers = _headers(admin_token)
    norm = client.post(
        "/api/v1/standard-norms",
        json={"code": "std_contract", "name": "合同标准", "owner": "数据组"},
        headers=headers,
    )
    assert norm.status_code == 201, norm.text

    root = client.post(
        "/api/v1/data-element-categories",
        json={"code": "contract", "name": "合同域"},
        headers=headers,
    )
    assert root.status_code == 201, root.text
    child = client.post(
        "/api/v1/data-element-categories",
        json={
            "code": "contract_amount",
            "name": "金额类",
            "parent_id": root.json()["id"],
        },
        headers=headers,
    )
    assert child.status_code == 201, child.text

    element = client.post(
        "/api/v1/data-elements",
        json={
            "code": "contract_amount",
            "name": "合同金额",
            "element_type": "basic",
            "data_type": "decimal",
            "category_id": child.json()["id"],
        },
        headers=headers,
    )
    assert element.status_code == 201, element.text

    link = client.post(
        f"/api/v1/standard-norms/{norm.json()['id']}/links",
        json={"link_type": "data_element", "target_id": element.json()["id"]},
        headers=headers,
    )
    assert link.status_code == 201, link.text

    tree = client.get("/api/v1/data-element-categories/tree", headers=headers)
    assert tree.status_code == 200, tree.text
    assert tree.json()[0]["children"][0]["code"] == "contract_amount"


def test_code_tables_and_word_roots(client, admin_token):
    headers = _headers(admin_token)
    category = client.post(
        "/api/v1/code-table-categories",
        json={"code": "status", "name": "状态码"},
        headers=headers,
    )
    assert category.status_code == 201, category.text
    table = client.post(
        "/api/v1/code-tables",
        json={
            "code": "project_status",
            "name": "项目状态",
            "category_id": category.json()["id"],
        },
        headers=headers,
    )
    assert table.status_code == 201, table.text
    item = client.post(
        f"/api/v1/code-tables/{table.json()['id']}/items",
        json={"code": "in_progress", "name": "在建"},
        headers=headers,
    )
    assert item.status_code == 201, item.text

    word_category = client.post(
        "/api/v1/word-root-categories",
        json={"code": "amount", "name": "金额词根"},
        headers=headers,
    )
    assert word_category.status_code == 201, word_category.text
    root = client.post(
        "/api/v1/word-roots",
        json={
            "english_abbr": "amt",
            "english_full": "amount",
            "chinese_names": ["金额", "总额"],
            "category_id": word_category.json()["id"],
        },
        headers=headers,
    )
    assert root.status_code == 201, root.text

    suggestions = client.get(
        "/api/v1/word-roots/suggest", params={"q": "金额"}, headers=headers
    )
    assert suggestions.status_code == 200, suggestions.text
    assert suggestions.json()[0]["english_abbr"] == "amt"
