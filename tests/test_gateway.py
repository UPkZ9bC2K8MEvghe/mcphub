from starlette.testclient import TestClient

from mcphub import middleware
from mcphub.gateway import build_gateway


def test_configured_keys_merges_env(monkeypatch):
    monkeypatch.setenv("MCP_API_KEYS", "k1, k2,,k1")
    monkeypatch.setenv("MCP_API_KEY", "k3")
    assert middleware.configured_keys() == ["k1", "k2", "k3"]


def test_gateway_health_and_index_are_public():
    app = build_gateway(keys=["secret"], rate_limit_per_min=0)
    with TestClient(app) as client:
        health = client.get("/healthz")
        assert health.status_code == 200
        assert health.json()["ok"] is True
        assert "cn-tariff" in health.json()["servers"]

        index = client.get("/")
        assert index.status_code == 200
        assert index.json()["servers"]["cn-tariff"]["url"] == "/cn-tariff/mcp"


def test_gateway_requires_key_for_mcp_endpoints():
    app = build_gateway(keys=["secret"], rate_limit_per_min=0)
    with TestClient(app) as client:
        assert client.post("/cn-tariff/mcp", json={}).status_code == 401
        assert client.post("/cn-tariff/mcp", json={}, headers={"x-api-key": "wrong"}).status_code == 401

        by_header = client.post("/cn-tariff/mcp", json={}, headers={"x-api-key": "secret"})
        assert by_header.status_code != 401

        by_bearer = client.post("/cn-tariff/mcp", json={}, headers={"Authorization": "Bearer secret"})
        assert by_bearer.status_code != 401


def test_gateway_rate_limit_per_key():
    app = build_gateway(keys=["k1", "k2"], rate_limit_per_min=2)
    with TestClient(app) as client:
        codes = [
            client.post("/cn-tariff/mcp", json={}, headers={"x-api-key": "k1"}).status_code
            for _ in range(3)
        ]
        assert codes[-1] == 429
        # 另一个 key 的额度不受影响
        other = client.post("/cn-tariff/mcp", json={}, headers={"x-api-key": "k2"})
        assert other.status_code != 429


def test_gateway_accepts_public_host_header():
    """部署在域名/反向代理之后时，Host 是公网域名，不能返回 421 Invalid Host header。"""
    app = build_gateway(keys=["secret"], rate_limit_per_min=0)
    with TestClient(app) as client:
        resp = client.post(
            "/cn-tariff/mcp",
            json={},
            headers={
                "x-api-key": "secret",
                "host": "mcp.example.com",
                "accept": "application/json, text/event-stream",
            },
        )
        assert resp.status_code not in (401, 421)
