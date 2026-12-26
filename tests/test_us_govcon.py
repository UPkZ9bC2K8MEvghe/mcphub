from mcphub.servers import us_govcon as g

ENTRY = """<entry>
<title><![CDATA[New PURCHASE ORDER V623U73480 awarded to LAPTOP TRAVEL INCORPORATED for the amount of $305]]></title>
<link rel="alternate" type="text/html" href="https://www.fpds.gov/ezsearch/search.do?s=FPDS&amp;q=V623U73480"></link>
<modified>2007-07-26 12:10:49</modified>
<content><ns1:award>
<ns1:awardID><ns1:awardContractID><ns1:agencyID name="VETERANS AFFAIRS, DEPARTMENT OF">3600</ns1:agencyID><ns1:PIID>V623U73480</ns1:PIID></ns1:awardContractID></ns1:awardID>
<ns1:dollarValues><ns1:obligatedAmount>305.00</ns1:obligatedAmount></ns1:dollarValues>
<ns1:descriptionOfContractRequirement>CORD CADDY, 8FT</ns1:descriptionOfContractRequirement>
</ns1:award></content></entry>"""


def test_filters_contracts_vs_grants():
    f = g._filters("laptop", "Department of Defense", "334111", "2025-01-01", "2025-12-31", "contracts")
    assert f["award_type_codes"] == ["A", "B", "C", "D"]
    assert f["keywords"] == ["laptop"] and f["naics_codes"] == ["334111"]
    assert f["agencies"][0]["name"] == "Department of Defense"
    f2 = g._filters(None, None, None, "2025-01-01", "2025-12-31", "grants")
    assert f2["award_type_codes"] == ["02", "03", "04", "05"]


def test_fpds_parse(monkeypatch):
    class R:
        status = 200
        text = "<feed>" + ENTRY + "</feed>"

    monkeypatch.setattr(g, "fetch", lambda *a, **k: R())
    r = g.fpds_search("laptop", limit=5)
    assert r["ok"] and r["data"]["returned"] == 1
    it = r["data"]["items"][0]
    assert it["piid"] == "V623U73480"
    assert it["agency"] == "VETERANS AFFAIRS, DEPARTMENT OF"
    assert it["obligated_amount"] == "305.00"
    assert "LAPTOP" in it["title"]


def test_sam_without_key_fails_cleanly(monkeypatch):
    monkeypatch.delenv("SAM_API_KEY", raising=False)
    r = g.search_opportunities("laptop")
    assert r["ok"] is False and "SAM_API_KEY" in r["error"]
