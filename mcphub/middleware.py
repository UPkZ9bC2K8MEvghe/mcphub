"""HTTP 访问控制：多 API Key 鉴权 + 每 Key 每分钟限流（进程内）。"""

from __future__ import annotations

import os
import threading
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

# 健康检查与网关信息页不需要 Key
OPEN_PATHS = {"/healthz", "/"}


def configured_keys() -> list[str]:
    """从 MCP_API_KEYS（逗号分隔）与 MCP_API_KEY 读取允许的 Key。"""
    raw = os.environ.get("MCP_API_KEYS", "") + "," + os.environ.get("MCP_API_KEY", "")
    keys = [k.strip() for k in raw.split(",") if k.strip()]
    return list(dict.fromkeys(keys))


def request_key(request) -> str:
    key = request.headers.get("x-api-key", "").strip()
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        key = auth[7:].strip() or key
    return key


class AccessMiddleware(BaseHTTPMiddleware):
    """keys 为空时不做鉴权（仅适合本地开发）；rate_limit_per_min=0 表示不限流。"""

    def __init__(self, app, keys: list[str] | None = None, rate_limit_per_min: int = 0, window: float = 60.0):
        super().__init__(app)
        self.keys = set(keys or ())
        self.rate_limit = int(rate_limit_per_min or 0)
        self.window = window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    async def dispatch(self, request, call_next):
        if request.url.path in OPEN_PATHS:
            return await call_next(request)

        key = request_key(request)
        if self.keys and key not in self.keys:
            return JSONResponse(
                {"error": "unauthorized", "hint": "在请求头带 x-api-key 或 Authorization: Bearer <key>"},
                status_code=401,
            )

        if self.rate_limit > 0:
            ident = key or (request.client.host if request.client else "unknown")
            now = time.monotonic()
            with self._lock:
                hits = self._hits[ident]
                while hits and now - hits[0] > self.window:
                    hits.popleft()
                if len(hits) >= self.rate_limit:
                    retry = max(1, int(self.window - (now - hits[0])))
                    return JSONResponse(
                        {"error": "rate_limited", "retry_after": retry},
                        status_code=429,
                        headers={"Retry-After": str(retry)},
                    )
                hits.append(now)

        return await call_next(request)
