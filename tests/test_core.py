from mcphub import cli, envelope, http, store


def test_cache_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "CACHE_DB", tmp_path / "cache.sqlite")
    monkeypatch.setattr(store, "CACHE_DIR", tmp_path)
    store.cache_put("k1", 200, "application/json", b'{"a":1}')
    hit = store.cache_get("k1", ttl=60)
    assert hit is not None
    status, ctype, body, ts = hit
    assert status == 200 and ctype == "application/json" and body == b'{"a":1}'
    assert store.cache_get("k1", ttl=0) is None
    assert store.cache_clear("k") == 1
    assert store.cache_get("k1", ttl=60) is None


def test_cache_key_stable():
    a = http._cache_key("GET", "https://x/y", {"b": 2, "a": 1}, None)
    b = http._cache_key("GET", "https://x/y", {"a": 1, "b": 2}, None)
    assert a == b
    assert a != http._cache_key("POST", "https://x/y", {"a": 1, "b": 2}, None)


def test_envelope():
    r = envelope.ok({"x": 1}, source="test", warnings=["w"])
    assert r["ok"] is True and r["data"] == {"x": 1} and r["source"] == "test"
    assert r["warnings"] == ["w"] and r["as_of"].endswith("Z")
    e = envelope.fail("boom", hint="h")
    assert e["ok"] is False and e["error"] == "boom" and e["hint"] == "h"


def _sample_tool(query: str, limit: int = 10, include: bool = False):
    return {"query": query, "limit": limit, "include": include}


def test_cli_coerce_keeps_str_annotations_as_text():
    assert cli._coerce("851713", _sample_tool, "query") == "851713"
    assert cli._coerce('"HUAWEI"', _sample_tool, "query") == "HUAWEI"
    assert cli._coerce("20", _sample_tool, "limit") == 20
    assert cli._coerce("true", _sample_tool, "include") is True
