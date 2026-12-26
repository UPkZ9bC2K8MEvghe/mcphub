"""带磁盘缓存、按 host 限速、重试与退避的 HTTP 客户端。"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlparse

import httpx

from . import store
from .config import DEFAULT_MIN_INTERVAL, DEFAULT_TIMEOUT, DEFAULT_TTL, USER_AGENT

_host_last: dict[str, float] = {}
_host_lock = threading.Lock()


@dataclass
class Response:
    status: int
    text: str
    content_type: str
    url: str
    from_cache: bool
    fetched_at: float


def _throttle(host: str, min_interval: float) -> None:
    if min_interval <= 0:
        return
    with _host_lock:
        last = _host_last.get(host, 0.0)
        wait = last + min_interval - time.time()
        if wait > 0:
            time.sleep(wait)
        _host_last[host] = time.time()


def _cache_key(method: str, url: str, params, body) -> str:
    parts = [method.upper(), url]
    if params:
        items = params.items() if isinstance(params, dict) else params
        parts.append("&".join(f"{k}={v}" for k, v in sorted(items)))
    if body:
        parts.append(body.decode("utf-8", "ignore") if isinstance(body, (bytes, bytearray)) else str(body))
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


def fetch(
    url: str,
    *,
    method: str = "GET",
    params: dict | None = None,
    data: dict | None = None,
    json_body=None,
    headers: dict | None = None,
    timeout: float | None = None,
    cache_ttl: float = DEFAULT_TTL,
    min_interval: float | None = None,
    retries: int = 2,
    force: bool = False,
) -> Response:
    """发起请求；默认走 SQLite 缓存。失败抛出 httpx.HTTPError 或 RuntimeError。"""
    body = None
    if json_body is not None:
        body = json.dumps(json_body, ensure_ascii=False).encode("utf-8")
    elif data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")

    key = _cache_key(method, url, params, body)
    if not force and cache_ttl > 0:
        hit = store.cache_get(key, cache_ttl)
        if hit:
            status, ctype, raw, ts = hit
            if status == 200:
                return Response(status, raw.decode("utf-8", "ignore"), ctype, url, True, ts)

    h = {
        "User-Agent": USER_AGENT,
        "Accept": "*/*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    if headers:
        h.update(headers)

    host = urlparse(url).hostname or ""
    interval = DEFAULT_MIN_INTERVAL if min_interval is None else min_interval
    timeout = timeout or DEFAULT_TIMEOUT

    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        _throttle(host, interval)
        try:
            r = httpx.request(
                method.upper(),
                url,
                params=params,
                content=body,
                headers=h,
                timeout=timeout,
                follow_redirects=True,
            )
        except httpx.HTTPError as exc:  # 网络错误：退避重试
            last_exc = exc
            if attempt < retries:
                time.sleep(1.2 * (2 ** attempt))
                continue
            raise

        if r.status_code in (429, 500, 502, 503, 504) and attempt < retries:
            time.sleep(1.5 * (2 ** attempt))
            continue
        break
    else:  # pragma: no cover
        raise last_exc or RuntimeError("request failed")

    ctype = r.headers.get("content-type", "")
    if r.status_code == 200 and cache_ttl > 0:
        store.cache_put(key, r.status_code, ctype, r.content)
    return Response(r.status_code, r.text, ctype, str(r.url), False, time.time())


def get_json(url: str, *, params: dict | None = None, headers: dict | None = None, **kw):
    r = fetch(url, params=params, headers=headers, **kw)
    if r.status != 200:
        raise RuntimeError(f"HTTP {r.status} from {url}")
    return json.loads(r.text)
