"""统一返回结构：每个工具都返回 {ok, data, source, as_of, warnings}。"""

from __future__ import annotations

from datetime import datetime, timezone


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ok(data, *, source: str, as_of: str | None = None, warnings=None, meta: dict | None = None) -> dict:
    out = {
        "ok": True,
        "data": data,
        "source": source,
        "as_of": as_of or now_iso(),
    }
    if warnings:
        out["warnings"] = list(warnings)
    if meta:
        out["meta"] = meta
    return out


def fail(message: str, *, source: str | None = None, hint: str | None = None) -> dict:
    out = {"ok": False, "error": message, "as_of": now_iso()}
    if source:
        out["source"] = source
    if hint:
        out["hint"] = hint
    return out
