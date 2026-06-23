"""Rate-limited OpenDota API client.

OpenDota's free tier allows ~60 requests/minute. :class:`RateLimiter` enforces a
minimum spacing between calls; both the clock and sleep are injectable so the
limiter can be tested without real waits.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterator
from typing import Any

import httpx

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 30.0
DEFAULT_MAX_RETRIES = 3
DEFAULT_BACKOFF = 1.0
# Transient statuses worth retrying (rate limit + upstream/gateway errors).
RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})
# OpenDota returns up to 100 pro matches per /proMatches page.
PRO_MATCHES_PAGE_SIZE = 100


class RateLimiter:
    """Enforce a minimum interval between calls (simple, deterministic).

    ``now`` and ``sleep`` are injected so tests can use a fake clock.
    """

    def __init__(
        self,
        per_minute: int,
        *,
        now: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if per_minute <= 0:
            raise ValueError("per_minute must be positive")
        self._min_interval = 60.0 / per_minute
        self._now = now
        self._sleep = sleep
        self._last: float | None = None

    def acquire(self) -> None:
        """Block until enough time has passed since the previous call."""
        now = self._now()
        if self._last is not None:
            elapsed = now - self._last
            wait = self._min_interval - elapsed
            if wait > 0:
                self._sleep(wait)
                now = self._now()
        self._last = now


class OpenDotaClient:
    """Thin typed wrapper over the OpenDota REST API.

    Pass an ``httpx.Client`` to inject a mock transport in tests.
    """

    def __init__(
        self,
        *,
        base_url: str = "https://api.opendota.com/api",
        api_key: str = "",
        per_minute: int = 60,
        client: httpx.Client | None = None,
        rate_limiter: RateLimiter | None = None,
        max_retries: int = DEFAULT_MAX_RETRIES,
        backoff: float = DEFAULT_BACKOFF,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=DEFAULT_TIMEOUT)
        self._limiter = rate_limiter or RateLimiter(per_minute)
        self._max_retries = max_retries
        self._backoff = backoff
        self._sleep = sleep

    def __enter__(self) -> OpenDotaClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """GET a path, retrying transient timeouts/network/5xx with backoff.

        Non-retryable HTTP errors (e.g. 404) raise immediately. The rate limiter
        is re-acquired before each attempt so retries still honor the API limit.
        """
        query = dict(params or {})
        if self._api_key:
            query["api_key"] = self._api_key
        url = f"{self._base_url}/{path.lstrip('/')}"

        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            self._limiter.acquire()
            try:
                resp = self._client.get(url, params=query)
                resp.raise_for_status()
                return resp.json()
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code not in RETRYABLE_STATUS:
                    raise
                last_exc = exc
            except httpx.TransportError as exc:
                last_exc = exc

            if attempt < self._max_retries:
                wait = self._backoff * 2.0**attempt
                logger.warning(
                    "transient error on %s (attempt %d/%d): %s; retrying in %.1fs",
                    path,
                    attempt + 1,
                    self._max_retries + 1,
                    last_exc,
                    wait,
                )
                self._sleep(wait)

        assert last_exc is not None  # loop always runs at least once
        raise last_exc

    def get_pro_matches(
        self, less_than_match_id: int | None = None
    ) -> list[dict[str, Any]]:
        """One page (<=100) of recent pro matches, newest first.

        Pass the smallest ``match_id`` from the previous page to paginate older.
        """
        params: dict[str, Any] = {}
        if less_than_match_id is not None:
            params["less_than_match_id"] = less_than_match_id
        result = self._get("proMatches", params)
        return list(result)

    def get_match(self, match_id: int) -> dict[str, Any]:
        """Full detail for a single match (includes ``picks_bans``)."""
        result = self._get(f"matches/{match_id}")
        return dict(result)

    def get_heroes(self) -> list[dict[str, Any]]:
        """Hero reference data from ``/heroes``."""
        result = self._get("heroes")
        return list(result)

    def get_patches(self) -> list[dict[str, Any]]:
        """Patch reference data from ``/constants/patch`` (index → version)."""
        result = self._get("constants/patch")
        return list(result)

    def iter_pro_match_ids(self) -> Iterator[int]:
        """Yield pro match IDs newest → oldest, paginating until exhausted.

        Unbounded by design: the caller decides when to stop (e.g. after enough
        *new* matches). Each page costs one request per ~100 ids, which is cheap
        — the expensive call is the per-match detail fetch, so the caller should
        skip ids already stored rather than fetching their detail again.
        """
        cursor: int | None = None
        while True:
            page = self.get_pro_matches(less_than_match_id=cursor)
            if not page:
                return
            ids = [int(match["match_id"]) for match in page]
            yield from ids
            cursor = min(ids)
