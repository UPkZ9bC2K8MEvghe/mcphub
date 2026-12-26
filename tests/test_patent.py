from mcphub.servers import global_patent as p


def test_providers_status():
    r = p.providers_status()
    assert r["ok"]
    assert r["data"]["local_index"]["records"] >= 6
    assert r["data"]["active"] in {"uspto_odp", "epo_ops", "patentsview", "local"}


def test_local_search():
    items = p._local_search("solid state battery", None, None, None, 5)
    assert len(items) >= 1
    assert all(i.get("sample") is True for i in items)


def test_patent_search_local():
    r = p.patent_search("wireless charging", limit=5, provider="local")
    assert r["ok"] and r["data"]["provider"] == "local"
    assert r["data"]["returned"] >= 1
    assert any("wireless" in (i.get("title") or "").lower() for i in r["data"]["items"])


def test_patent_detail():
    r = p.patent_detail("SAMPLE-US-0001")
    assert r["ok"] and r["data"]["sample"] is True


def test_fto_screen():
    r = p.fto_screen("wireless charging coil", limit=10)
    assert r["ok"] and r["data"]["candidates"]
    assert r["data"]["candidates"][0]["attention"] in {"高", "中", "低"}
    assert any("FTO" in w for w in r["warnings"])


def test_assignee_landscape():
    r = p.assignee_landscape(query="battery")
    assert r["ok"] and r["data"]["scanned"] >= 1
