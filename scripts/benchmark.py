from __future__ import annotations

import os
import statistics
import time
from collections.abc import Callable

import httpx

BASE_URL = os.getenv("DATAPIVOT_BASE_URL", "http://127.0.0.1:8001")
ROUNDS = int(os.getenv("BENCH_ROUNDS", "20"))

THRESHOLDS_MS: dict[str, float] = {
    "healthz": 100.0,
    "metrics": 500.0,
    "knowledge_search": 1500.0,
    "qa_ask": 3000.0,
}


def measure(name: str, action: Callable[[], httpx.Response]) -> bool:
    samples: list[float] = []
    for _ in range(ROUNDS):
        started = time.perf_counter()
        response = action()
        response.raise_for_status()
        samples.append((time.perf_counter() - started) * 1000)
    samples.sort()
    p50 = statistics.median(samples)
    p95 = samples[min(len(samples) - 1, int(len(samples) * 0.95))]
    threshold = THRESHOLDS_MS[name]
    passed = p95 <= threshold
    status = "PASS" if passed else "FAIL"
    print(
        f"{name:18} p50={p50:8.1f}ms p95={p95:8.1f}ms "
        f"threshold={threshold:7.1f}ms {status}"
    )
    return passed


def main() -> int:
    with httpx.Client(base_url=BASE_URL, timeout=30.0) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "DataPivot@2026"},
        )
        login.raise_for_status()
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        checks = [
            measure(
                "healthz",
                lambda: client.get("/healthz"),
            ),
            measure(
                "metrics",
                lambda: client.get("/api/v1/metrics", headers=headers),
            ),
            measure(
                "knowledge_search",
                lambda: client.post(
                    "/api/v1/ai/knowledge/search",
                    headers=headers,
                    json={"query": "回款率口径", "top_k": 3},
                ),
            ),
            measure(
                "qa_ask",
                lambda: client.post(
                    "/api/v1/qa/ask",
                    headers=headers,
                    json={"question": "数据分级与共享规范是什么？"},
                ),
            ),
        ]
    print(f"rounds={ROUNDS} base_url={BASE_URL}")
    return 0 if all(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
