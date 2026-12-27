"""FastMCP 启动器：stdio / streamable-http（多 Key 鉴权 + 限流 + /healthz）。"""

from __future__ import annotations

import argparse
import os

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from .middleware import AccessMiddleware, configured_keys


def _env_flag(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def _transport_security() -> TransportSecuritySettings:
    """默认关闭 DNS rebinding 校验，以便部署在域名/反向代理之后（鉴权靠 API Key）。

    如需限制 Host，可设 MCP_ALLOWED_HOSTS="mcp.example.com,localhost:8080"。
    """
    allowed = [h.strip() for h in os.environ.get("MCP_ALLOWED_HOSTS", "").split(",") if h.strip()]
    if allowed:
        return TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=allowed)
    return TransportSecuritySettings(enable_dns_rebinding_protection=False)


def make_server(name: str, instructions: str, default_port: int) -> FastMCP:
    host = os.environ.get("MCP_HOST", "127.0.0.1")
    port = int(os.environ.get("MCP_PORT", str(default_port)))
    return FastMCP(
        name,
        instructions=instructions,
        host=host,
        port=port,
        stateless_http=_env_flag("MCP_STATELESS"),
        json_response=_env_flag("MCP_JSON_RESPONSE"),
        transport_security=_transport_security(),
    )


def run(mcp: FastMCP, default_port: int) -> None:
    parser = argparse.ArgumentParser(description=f"Run {mcp.name} MCP server")
    parser.add_argument("--transport", choices=["stdio", "http"], default=os.environ.get("MCP_TRANSPORT", "stdio"))
    parser.add_argument("--host", default=os.environ.get("MCP_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("MCP_PORT", str(default_port))))
    parser.add_argument("--api-key", default=os.environ.get("MCP_API_KEY", ""))
    parser.add_argument(
        "--rate-limit",
        type=int,
        default=int(os.environ.get("MCP_RATE_LIMIT", "0") or 0),
        help="每个 Key 每分钟最多请求数，0 表示不限",
    )
    args = parser.parse_args()

    if args.transport == "stdio":
        mcp.run()
        return

    from starlette.responses import JSONResponse

    @mcp.custom_route("/healthz", methods=["GET"])
    async def _health(request):
        return JSONResponse({"ok": True, "service": mcp.name})

    mcp.settings.host = args.host
    mcp.settings.port = args.port
    app = mcp.streamable_http_app()
    keys = configured_keys()
    if args.api_key and args.api_key not in keys:
        keys.append(args.api_key)
    app.add_middleware(AccessMiddleware, keys=keys, rate_limit_per_min=args.rate_limit)

    import uvicorn

    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
