"""上线验收脚本：检查健康端点、鉴权、6 个 MCP 端点连通性与工具数。

用法：
  python scripts/verify_deploy.py http://127.0.0.1:8080 --key YOUR_KEY
  python scripts/verify_deploy.py https://mcp.example.com --key YOUR_KEY
  python scripts/verify_deploy.py http://127.0.0.1:8080 --key K --call cn-tariff:hs_detail:{"code":"8517130000"}

说明：不传 --key 时跳过鉴权验证（适合本地未启用 Key 的网关）。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

import httpx

SERVERS = ["cn-bidding", "cn-tariff", "trade-compliance", "us-govcon", "global-clinical", "global-patent"]


async def check_one(base: str, headers: dict, name: str) -> list[str]:
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    url = f"{base}/{name}/mcp"
    async with httpx.AsyncClient(headers=headers, timeout=90) as hc:
        async with streamable_http_client(url, http_client=hc) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                return [t.name for t in tools.tools]


async def call_tool(base: str, headers: dict, spec: str) -> None:
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    server, tool, raw = spec.split(":", 2)
    args = json.loads(raw) if raw else {}
    url = f"{base}/{server}/mcp"
    async with httpx.AsyncClient(headers=headers, timeout=120) as hc:
        async with streamable_http_client(url, http_client=hc) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(tool, args)
                text = ""
                for item in result.content:
                    text += getattr(item, "text", "")
                print(f"[call] {server}:{tool} isError={result.isError}")
                print(text[:800])


async def main(args) -> int:
    base = args.base.rstrip("/")
    headers = {"x-api-key": args.key} if args.key else {}
    ok = True

    print(f"[info] 检查 {base}（Render 免费档首次访问可能冷启动 30–60 秒，请稍候）")
    async with httpx.AsyncClient(timeout=120) as client:
        health = await client.get(f"{base}/healthz")
        print(f"[health] {health.status_code} {health.text[:120]}")
        ok = ok and health.status_code == 200

        if args.key:
            unauth = await client.post(f"{base}/cn-tariff/mcp", json={})
            print(f"[auth] no-key -> {unauth.status_code}（应为 401）")
            ok = ok and unauth.status_code == 401

    for name in SERVERS:
        try:
            tools = await check_one(base, headers, name)
            print(f"[mcp] {name:16s} tools={len(tools):2d}  {', '.join(tools[:4])}{'…' if len(tools) > 4 else ''}")
        except Exception as exc:  # noqa: BLE001
            ok = False
            print(f"[mcp] {name:16s} FAILED: {type(exc).__name__}: {exc}")

    if args.call:
        try:
            await call_tool(base, headers, args.call)
        except Exception as exc:  # noqa: BLE001
            ok = False
            print(f"[call] FAILED: {type(exc).__name__}: {exc}")

    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="mcphub 部署验收")
    parser.add_argument("base", help="网关根地址，如 https://mcp.example.com")
    parser.add_argument("--key", default="", help="API Key")
    parser.add_argument("--call", default="", help='调用示例：server:tool:{"k":"v"}')
    sys.exit(asyncio.run(main(parser.parse_args())))
