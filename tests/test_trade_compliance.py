from mcphub.servers import trade_compliance as tc


def test_hts_lookup_by_code():
    r = tc.hts_lookup("85076000", limit=5)
    assert r["ok"] is True
    assert r["data"]["returned"] >= 1
    assert any(i["digits"].startswith("850760") for i in r["data"]["items"])


def test_hts_lookup_by_keyword():
    r = tc.hts_lookup("lithium battery", limit=5)
    assert r["ok"] and r["data"]["returned"] >= 1


def test_duty_calc_with_added():
    r = tc.duty_calc("85076000", 100000, origin="CN", added_percent=25, include_fees=False)
    assert r["ok"] is True
    d = r["data"]
    assert d["added_duty_usd"] == 25000.0
    assert d["mfn_rate"] >= 0
    assert d["total_landed_usd"] == round(100000 + d["mfn_duty_usd"] + 25000.0, 2)


def test_additional_duties_china():
    r = tc.additional_duties("CN")
    assert r["ok"] and r["data"]["country"] == "China"
    assert r["data"]["count"] >= 1
    assert all(not i["status"].lower().startswith("ended") for i in r["data"]["items"])


def test_sanctions_screen_hit():
    r = tc.sanctions_screen("AEROCARIBBEAN AIRLINES", threshold=0.85)
    assert r["ok"]
    assert r["data"]["match_count"] >= 1
    top = r["data"]["matches"][0]
    assert "AEROCARIBBEAN" in top["name"].upper()
    assert top["source"] == "OFAC SDN"


def test_sanctions_screen_miss():
    r = tc.sanctions_screen("Totally Normal Trading Company XYZ", threshold=0.95)
    assert r["ok"] and r["data"]["match_count"] == 0


def test_sanctions_no_short_alias_false_positive():
    r = tc.sanctions_screen("HUAWEI", threshold=0.82)
    assert r["ok"]
    assert all("HUAWEI" not in (m["name"] or "").upper() or m["score"] == 1.0 for m in r["data"]["matches"])
    assert r["data"]["match_count"] <= 1
