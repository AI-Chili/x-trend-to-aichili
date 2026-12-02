"""Minimal stdlib client for AI Chili OpenAPI 3.1 (https://aichili.ai/openapi.json)."""
from __future__ import annotations

import json
import os
import shlex
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from typing import Any

AICHILI_API_BASE = "https://aichili.ai/api/v1"


@dataclass(frozen=True)
class PlanResult:
    model_id: str
    mode: str
    params: dict[str, Any]
    segments: int
    total_duration_s: int
    total_credits: int
    segment_durations: list[int]
    upscale_credits: int
    estimated: bool
    latency_ms: float
    cli_command: str


def build_cli_command(model_id: str, prompt: str, duration_s: int = 5, resolution: str = "2k", ratio: str = "16:9") -> str:
    """Return a copy-pasteable `npx -y aichili` CLI command for the planned shot."""
    return (
        f"npx -y aichili generate --model {shlex.quote(model_id)} "
        f"--duration {int(duration_s)} --resolution {shlex.quote(resolution)} "
        f"--ratio {shlex.quote(ratio)} --prompt {shlex.quote(prompt)}"
    )


class AIChiliClient:
    """Stdlib-only client for AI Chili's REST API (`chili_sk_*`)."""

    def __init__(self, api_key: str | None = None, base_url: str = AICHILI_API_BASE, timeout_s: float = 20.0) -> None:
        self.api_key = (api_key or os.environ.get("AICHILI_API_KEY") or "").strip()
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> tuple[dict[str, Any], float]:
        headers = {
            "Accept": "application/json",
            "User-Agent": "curl/8.4.0",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"

        req = urllib.request.Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            raise RuntimeError(f"AI Chili HTTP {exc.code} on {path}: {detail}") from exc
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        return json.loads(raw), latency_ms

    def list_models(self) -> tuple[dict[str, Any], float]:
        return self._request("GET", "/registry")

    def plan_generation(
        self,
        *,
        model_id: str,
        prompt: str,
        mode: str = "t2v",
        workflow: str = "general",
        duration_s: int = 5,
        resolution: str = "2k",
        ratio: str = "16:9",
    ) -> PlanResult:
        """Call POST /api/v1/generations/plan ($0 cost) to quote exact credit spend."""
        if not self.api_key:
            raise ValueError("Missing AICHILI_API_KEY environment variable or api_key argument.")
        params = {
            "prompt": prompt,
            "duration_s": int(duration_s),
            "resolution": resolution,
            "ratio": ratio,
        }
        payload = {
            "mode": mode,
            "model_id": model_id,
            "workflow": workflow,
            "params": params,
        }
        data, latency_ms = self._request("POST", "/generations/plan", payload)
        return PlanResult(
            model_id=model_id,
            mode=mode,
            params=params,
            segments=int(data.get("segments") or 1),
            total_duration_s=int(data.get("total_duration_s") or duration_s),
            total_credits=int(data.get("total_credits") or 0),
            segment_durations=[int(x) for x in (data.get("segment_durations") or [duration_s])],
            upscale_credits=int(data.get("upscale_credits") or 0),
            estimated=bool(data.get("estimated", False)),
            latency_ms=latency_ms,
            cli_command=build_cli_command(model_id, prompt, duration_s=duration_s, resolution=resolution, ratio=ratio),
        )

    def create_generation(
        self,
        *,
        model_id: str,
        prompt: str,
        mode: str = "t2v",
        workflow: str = "general",
        duration_s: int = 5,
        resolution: str = "2k",
        ratio: str = "16:9",
        idempotency_key: str | None = None,
    ) -> tuple[dict[str, Any], float]:
        """Submit a real generation job (spends credits; strictly opt-in via --execute)."""
        if not self.api_key:
            raise ValueError("Missing AICHILI_API_KEY environment variable or api_key argument.")
        payload = {
            "mode": mode,
            "model_id": model_id,
            "workflow": workflow,
            "idempotency_key": idempotency_key or f"xtrend-{uuid.uuid4().hex[:16]}",
            "params": {
                "prompt": prompt,
                "duration_s": int(duration_s),
                "resolution": resolution,
                "ratio": ratio,
            },
        }
        return self._request("POST", "/generations", payload)
