"""OpenDota client + rate-limiter tests (no real network, no real waits)."""

from __future__ import annotations

import httpx
import pytest

from truesight.ingestion.opendota import OpenDotaClient, RateLimiter


class FakeClock:
    """Deterministic monotonic clock; ``sleep`` advances time."""

    def __init__(self) -> None:
        self.t = 0.0
        self.sleeps: list[float] = []

    def now(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.t += seconds


def test_rate_limiter_spaces_calls() -> None:
    clock = FakeClock()
    limiter = RateLimiter(60, now=clock.now, sleep=clock.sleep)  # 1s spacing

    limiter.acquire()  # first call: no wait
    limiter.acquire()  # immediate: must wait ~1s
    limiter.acquire()

    assert clock.sleeps == [pytest.approx(1.0), pytest.approx(1.0)]


def test_rate_limiter_rejects_nonpositive() -> None:
    with pytest.raises(ValueError):
        RateLimiter(0)


def _client(handler: object, **kwargs: object) -> OpenDotaClient:
    transport = httpx.MockTransport(handler)  # type: ignore[arg-type]
    http = httpx.Client(transport=transport, base_url="https://api.opendota.com/api")
    # No-wait limiter so client tests stay fast.
    limiter = RateLimiter(60, now=lambda: 0.0, sleep=lambda _s: None)
    return OpenDotaClient(client=http, rate_limiter=limiter, **kwargs)  # type: ignore[arg-type]


def test_get_match_returns_payload() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/matches/123")
        return httpx.Response(200, json={"match_id": 123, "radiant_win": True})

    with _client(handler) as client:
        data = client.get_match(123)
    assert data["match_id"] == 123


def test_http_error_raises() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": "Not Found"})

    with _client(handler) as client, pytest.raises(httpx.HTTPStatusError):
        client.get_match(999)


def test_api_key_is_attached_when_set() -> None:
    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["api_key"] = request.url.params.get("api_key", "")
        return httpx.Response(200, json=[])

    with _client(handler, api_key="secret") as client:
        client.get_pro_matches()
    assert seen["api_key"] == "secret"


def test_iter_pro_match_ids_paginates_and_respects_limit() -> None:
    all_ids = list(range(250, 0, -1))  # 250 ids, descending

    def handler(request: httpx.Request) -> httpx.Response:
        ltm = request.url.params.get("less_than_match_id")
        pool = all_ids if ltm is None else [i for i in all_ids if i < int(ltm)]
        page = pool[:100]
        return httpx.Response(200, json=[{"match_id": i} for i in page])

    with _client(handler) as client:
        got = list(client.iter_pro_match_ids(limit=130))

    assert got == all_ids[:130]


def test_iter_pro_match_ids_stops_when_exhausted() -> None:
    all_ids = [9, 8, 7]

    def handler(request: httpx.Request) -> httpx.Response:
        ltm = request.url.params.get("less_than_match_id")
        pool = all_ids if ltm is None else [i for i in all_ids if i < int(ltm)]
        return httpx.Response(200, json=[{"match_id": i} for i in pool[:100]])

    with _client(handler) as client:
        got = list(client.iter_pro_match_ids(limit=1000))

    assert got == all_ids
