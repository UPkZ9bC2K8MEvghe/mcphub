"""单端口聚合网关：6 个 MCP Server 挂到 /<name>/mcp，统一鉴权、限流、健康检查。

用法：
  python -m mcphub.cli gateway --host 0.0.0.0 --port 8080 --api-key xxx
  python -m mcphub.gateway --port 8080

路由：
  GET  /healthz             健康检查（免鉴权）
  GET  /                    网关信息与各 Server 端点（免鉴权）
  *    /<server>/mcp        MCP streamable-http 端点
"""

from __future__ import annotations

import argparse
import importlib
import os
from contextlib import AsyncExitStack, asynccontextmanager

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

from . import __version__
from .middleware import AccessMiddleware, configured_keys
from .servers import SERVERS


def build_gateway(keys: list[str] | None = None, rate_limit_per_min: int | None = None) -> Starlette:
    mounts: list[Mount] = []
    sub_apps = []
    for name, info in SERVERS.items():
        module = importlib.import_module(info["module"])
        mcp = module.build()
        mcp.settings.streamable_http_path = "/mcp"
        sub = mcp.streamable_http_app()
        sub_apps.append(sub)
        mounts.append(Mount(f"/{name}", app=sub))

    @asynccontextmanager
    async def lifespan(app: Starlette):
        async with AsyncExitStack() as stack:
            for sub in sub_apps:
                await stack.enter_async_context(sub.router.lifespan_context(sub))
            yield

    async def health(request: Request) -> JSONResponse:
        return JSONResponse(
            {"ok": True, "service": "mcphub", "version": __version__, "servers": sorted(SERVERS)}
        )

    async def index(request: Request) -> JSONResponse:
        return JSONResponse(
            {
                "ok": True,
                "service": "mcphub",
                "version": __version__,
                "servers": {
                    name: {"title": info["title"], "url": f"/{name}/mcp"} for name, info in SERVERS.items()
                },
                "hint": "MCP 端点需要请求头 x-api-key 或 Authorization: Bearer <key>",
            }
        )

    routes = [
        Route("/", index, methods=["GET"]),
        Route("/healthz", health, methods=["GET"]),
        *mounts,
    ]
    if keys is None:
        keys = configured_keys()
    if rate_limit_per_min is None:
        rate_limit_per_min = int(os.environ.get("MCP_RATE_LIMIT", "0") or 0)

    app = Starlette(routes=routes, lifespan=lifespan)
    app.add_middleware(AccessMiddleware, keys=keys, rate_limit_per_min=rate_limit_per_min)
    return app


def main(argv: list[str] | None = None) -> int:
    # 端口优先级：--port > MCP_PORT > PORT（Render/Cloud Run 等平台注入）> 8080
    env_port = os.environ.get("MCP_PORT") or os.environ.get("PORT") or "8080"
    parser = argparse.ArgumentParser(description="mcphub 聚合网关（6 个 MCP Server 单端口）")
    parser.add_argument("--host", default=os.environ.get("MCP_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(env_port))
    parser.add_argument("--api-key", default="", help="追加一个允许的 Key（也可用 MCP_API_KEYS 逗号分隔）")
    parser.add_argument("--rate-limit", type=int, default=None, help="每个 Key 每分钟请求数，0 不限")
    args = parser.parse_args(argv)

    keys = configured_keys()
    if args.api_key and args.api_key not in keys:
        keys.append(args.api_key)

    app = build_gateway(keys=keys, rate_limit_per_min=args.rate_limit)

    import uvicorn

    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
