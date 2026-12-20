"""Minimal stdlib client for TwitterAPI.io read endpoints."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

BLIPBIRD_BASE = "https://api.blipbird.com"
BLIPBIRD_SEARCH_USD_PER_1K = 0.30
TWITTERAPI_BASE = "https://api.twitterapi.io"
# Published pay-per-use read benchmarks (2026):
# TwitterAPI.io: $0.15 per 1,000 tweets returned ($0.00015 / tweet)
# Official X API pay-per-use read: $0.005 per post ($5.00 per 1,000 tweets)
TWITTERAPI_USD_PER_1K_TWEETS = 0.15
OFFICIAL_X_USD_PER_1K_TWEETS = 5.00


@dataclass(frozen=True)
class CostComparison:
    tweet_count: int
    twitterapi_usd: float
    official_x_usd: float
    savings_usd: float
    savings_multiple: float


@dataclass(frozen=True)
class SearchResponse:
    query: str
    query_type: str
    tweets: list[dict[str, Any]]
    has_next_page: bool
    next_cursor: str
    latency_ms: float
    cost: CostComparison


def estimate_read_cost(tweet_count: int, *, per_1k: float = TWITTERAPI_USD_PER_1K_TWEETS, minimum_usd: float = 0.0) -> CostComparison:
    count = max(0, int(tweet_count))
    tapi = round(max(minimum_usd, count * per_1k / 1000.0), 6)
    official = round((count / 1000.0) * OFFICIAL_X_USD_PER_1K_TWEETS, 6)
    savings = round(official - tapi, 6)
    multiple = round(OFFICIAL_X_USD_PER_1K_TWEETS / per_1k, 1) if count else 0.0
    return CostComparison(
        tweet_count=count,
        twitterapi_usd=tapi,
        official_x_usd=official,
        savings_usd=savings,
        savings_multiple=multiple,
    )


def expand_tweet_text(tweet: dict[str, Any]) -> str:
    """Append expanded URLs from entities.urls so t.co shortlinks are searchable."""
    text = str(tweet.get("text") or "")
    entities = tweet.get("entities") or {}
    urls = entities.get("urls") or []
    expanded = [str(u.get("expanded_url") or "") for u in urls if isinstance(u, dict) and u.get("expanded_url")]
    if not expanded:
        return text
    return text + " " + " ".join(expanded)


def extract_status_id(url_or_id: str) -> str | None:
    s = (url_or_id or "").strip()
    if s.isdigit():
        return s
    m = re.search(r"/status/(\d+)", s)
    return m.group(1) if m else None


class TwitterAPIClient:
    """Stdlib-only client for compatible X read endpoints."""

    @classmethod
    def from_env(cls) -> "TwitterAPIClient":
        key = os.environ.get("BLIPBIRD_API_KEY", "").strip()
        if key:
            return cls(api_key=key, base_url=BLIPBIRD_BASE)
        return cls()

    @property
    def provider(self) -> str:
        return "Blipbird" if self.base_url == BLIPBIRD_BASE else "TwitterAPI.io"

    def __init__(self, api_key: str | None = None, base_url: str = TWITTERAPI_BASE, timeout_s: float = 20.0) -> None:
        if base_url.rstrip("/") == BLIPBIRD_BASE and not (api_key or "").strip():
            raise ValueError("Blipbird requires a separate API key.")
        self.api_key = (api_key or os.environ.get("TWITTERAPI_IO_KEY") or "").strip()
        if not self.api_key:
            raise ValueError("Missing TWITTERAPI_IO_KEY environment variable or api_key argument.")
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s

    def _get_json(self, path: str, params: dict[str, str]) -> tuple[dict[str, Any], float]:
        query_str = urllib.parse.urlencode({k: v for k, v in params.items() if v != ""})
        url = f"{self.base_url}{path}?{query_str}" if query_str else f"{self.base_url}{path}"
        req = urllib.request.Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": "x-trend-to-aichili/0.1.0",
            },
            method="GET",
        )
        req.add_unredirected_header("X-API-Key", self.api_key)
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            raise RuntimeError(f"{self.provider} HTTP {exc.code} on {path}: {detail}") from exc
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        payload = json.loads(raw)
        if not isinstance(payload, dict) or payload.get("status") == "error":
            raise RuntimeError(f"{self.provider} failed on {path}")
        return payload, latency_ms

    def advanced_search(self, query: str, query_type: str = "Top", cursor: str = "") -> SearchResponse:
        payload, latency_ms = self._get_json(
            "/twitter/tweet/advanced_search",
            {"query": query, "queryType": query_type, "cursor": cursor},
        )
        tweets = payload.get("tweets") or []
        blipbird = self.base_url == BLIPBIRD_BASE
        return SearchResponse(
            query=query,
            query_type=query_type,
            tweets=tweets,
            has_next_page=bool(payload.get("has_next_page")),
            next_cursor=str(payload.get("next_cursor") or ""),
            latency_ms=latency_ms,
            cost=estimate_read_cost(
                len(tweets),
                per_1k=BLIPBIRD_SEARCH_USD_PER_1K if blipbird else TWITTERAPI_USD_PER_1K_TWEETS,
                minimum_usd=0.00030 if blipbird else 0.0,
            ),
        )

    def get_user_info(self, username: str) -> tuple[dict[str, Any], float]:
        clean = username.lstrip("@").strip()
        payload, latency_ms = self._get_json("/twitter/user/info", {"userName": clean})
        return (payload.get("data") or {}), latency_ms

    def get_tweets_by_ids(self, tweet_ids: list[str]) -> tuple[list[dict[str, Any]], float]:
        ids = [i.strip() for i in tweet_ids if i and i.strip().isdigit()]
        if not ids:
            return [], 0.0
        payload, latency_ms = self._get_json("/twitter/tweets", {"tweet_ids": ",".join(ids)})
        return (payload.get("tweets") or []), latency_ms
