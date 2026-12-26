from mcphub.servers import cn_tariff

DETAIL_HTML = """
<table>
<tr><td>商品编码</td><td> <b> 85171300.00</b>    &nbsp;</td></tr>
<tr><td>商品名称</td><td>智能手机</td></tr>
<tr><td>申报要素</td><td>1:品牌类型;2:用途;3:型号</td></tr>
<tr><td>法定第一单位</td><td>台</td></tr>
<tr><td>法定第二单位</td><td>千克</td></tr>
<tr><td>最惠国(%)</td><td>0%</td></tr>
<tr><td>进口普通(%)</td><td>20%</td></tr>
<tr><td>增值税率</td><td>13%</td></tr>
<tr><td>退税率(%)</td><td>13%</td></tr>
<tr><td>消费税率</td><td>0%</td></tr>
<tr><td>商品描述</td><td>智能手机</td></tr>
<tr><td>英文名称</td><td>Intelligent mobile phone</td></tr>
</table>
<span >海关监管条件&nbsp;「A」</span>
<span class="jgtjrg">HS法定检验检疫&nbsp;「L/」</span>
<div class="clashow showa">章节归属：<a href="#">第八十五章  电机、电气设备及其零件</a></div>
"""

SEARCH_HTML = """
<table><tbody><tr>
<td data-title="HS编码"><a href="https://www.365area.com/hscode/detail/8517130000"><b>85171300.00</b></a></td>
<td data-title="品名"><span class="showdesc">智能手机</span><br/><span class="smallremark">[Intelligent mobile phone]</span></td>
</tr></tbody></table>
"""

KEY_HTML = """
<table><tbody><tr>
<td><a href="https://www.365area.com/hscode/detail/8507600090"><b>85076000.90</b></a></td>
<td>其他锂离子蓄电池</td>
<td>0条</td>
</tr></tbody></table>
"""


def test_parse_detail():
    d = cn_tariff.parse_detail(DETAIL_HTML)
    assert d["code"] == "8517130000"
    assert d["name"] == "智能手机"
    assert d["mfn_rate_raw"] == "0%" and d["general_rate_raw"] == "20%"
    assert d["vat_rate_raw"] == "13%" and d["rebate_rate_raw"] == "13%"
    assert d["supervision_conditions"] == "A"
    assert d["quarantine_conditions"] == "L/"
    assert d["chapter"].startswith("第八十五章")
    assert d["deprecated"] is False


def test_parse_search():
    items = cn_tariff.parse_search(SEARCH_HTML)
    assert items[0]["code"] == "8517130000"
    assert items[0]["name"] == "智能手机"
    assert items[0]["english_name"] == "Intelligent mobile phone"


def test_parse_search_key_page():
    items = cn_tariff.parse_search(KEY_HTML)
    assert items[0]["code"] == "8507600090"
    assert items[0]["name"] == "其他锂离子蓄电池"


def test_comtrade_country_codes():
    from mcphub.servers import _comtrade

    assert _comtrade.resolve_code("USA") == 842
    assert _comtrade.resolve_code("中国") == 156
    assert _comtrade.resolve_code("WLD") == 0
    assert _comtrade.resolve_code("日本") == 392
    assert _comtrade.name_of(0) == "全球"


def test_rate_parsing():
    assert cn_tariff._rate("10%") == 0.10
    assert cn_tariff._rate("0") == 0.0
    assert cn_tariff._rate("-") is None
    assert cn_tariff._rate("1.52元/升") is None
    assert cn_tariff._specific_amount("1.52元/升") == 1.52


def test_duty_calc_import(monkeypatch):
    row = cn_tariff.parse_detail(DETAIL_HTML)
    monkeypatch.setattr(cn_tariff, "hs_detail", lambda code: {"ok": True, "data": row, "source": "t"})
    r = cn_tariff.duty_calc("8517130000", 10000)
    assert r["ok"] is True
    d = r["data"]
    assert d["duty_cny"] == 0.0
    assert d["vat_cny"] == 1300.0
    assert d["landed_cost_cny"] == 11300.0


def test_duty_calc_export(monkeypatch):
    row = cn_tariff.parse_detail(DETAIL_HTML)
    monkeypatch.setattr(cn_tariff, "hs_detail", lambda code: {"ok": True, "data": row, "source": "t"})
    r = cn_tariff.duty_calc("8517130000", 10000, mode="export")
    assert r["ok"] and r["data"]["rebate_amount"] == 1300.0
    assert r["data"]["net_cost_cny"] == 8700.0


def test_seed_data_present():
    import json
    from mcphub.config import DATA_DIR

    rows = json.loads((DATA_DIR / "cn_hs_seed.json").read_text(encoding="utf-8"))
    assert len(rows) >= 20
    assert all(r["code"].isdigit() for r in rows)
