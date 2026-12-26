from mcphub.servers import cn_bidding

LIST_HTML = """
<ul class="c_list_bid">
<li>   <a href="./202612/t20261226_27951738.htm" target="_blank" title="某单位X射线柜式辐照仪采购项目中标公告">某单位X射线柜式辐照仪采购项目中标公告</a>
    发布时间：<em>2026-12-26 12:24</em> 地域：<em>广东</em> 采购人：<em>中国科学院深圳先进技术研究院</em>
    </li>
<li>   <a href="./202612/t20261225_27950896.htm" target="_blank" title="某市物业服务采购公开招标公告">某市物业服务采购公开招标公告</a>
    发布时间：<em>2026-12-25 22:41</em> 地域：<em>北京</em> 采购人：<em>某市中心</em>
    </li>
</ul>
"""

DETAIL_HTML = """
<title>某单位采购项目中标公告_中国政府采购网</title>
<table>
<tr><td class='title'>采购项目名称</td><td colspan='3'>某单位采购项目</td></tr>
<tr><td class='title'>品目</td><td colspan='3'>货物/设备/仪器仪表</td></tr>
<tr><td class='title'>采购单位</td><td colspan='3'>中国科学院深圳先进技术研究院</td></tr>
<tr><td class='title'>行政区域</td><td width='168'>深圳市</td><td class='title' width='128'>公告时间</td><td width='168'>2026年12月26日 12:24</td></tr>
<tr><td class='title'>总中标金额</td><td colspan='3'>￥404.700000 万元（人民币）</td></tr>
<tr><td class='title'>代理机构名称</td><td colspan='3'>东方国际招标有限责任公司</td></tr>
</table>
<p>一、项目编号：OITC-G260603444</p>
<p>供应商名称：广州市锐步生物科技有限公司</p>
<p>中标（成交）金额：404.7000000（万元）</p>
"""


def test_parse_list():
    items = cn_bidding._parse_list(LIST_HTML, "zygg", "zbgg")
    assert len(items) == 2
    assert items[0]["title"].startswith("某单位X射线")
    assert items[0]["publish_time"] == "2026-12-26 12:24"
    assert items[0]["region"] == "广东"
    assert items[0]["buyer"] == "中国科学院深圳先进技术研究院"
    assert items[0]["url"].endswith("202612/t20261226_27951738.htm")
    assert items[0]["category"] == "中标公告"


def test_safe_url():
    assert cn_bidding._safe_url("http://www.ccgp.gov.cn/cggg/zygg/zbgg/x.htm")
    assert not cn_bidding._safe_url("http://evil.com/ccgp.gov.cn")
    assert not cn_bidding._safe_url("file:///etc/passwd")


def test_bid_detail_parses(monkeypatch):
    class R:
        text = DETAIL_HTML

    monkeypatch.setattr(cn_bidding, "fetch", lambda *a, **k: R())
    r = cn_bidding.bid_detail("http://www.ccgp.gov.cn/cggg/zygg/zbgg/202612/t1.htm")
    assert r["ok"] is True
    d = r["data"]
    assert d["buyer"] == "中国科学院深圳先进技术研究院"
    assert d["agency"] == "东方国际招标有限责任公司"
    assert d["region"] == "深圳市"
    assert "404.700000" in d["award_amount"]
    assert d["suppliers"] == ["广州市锐步生物科技有限公司"]
    assert d["project_no"] == "OITC-G260603444"


def test_search_bids_filters(monkeypatch):
    def fake(scope, cat, page):
        if page == 0 and scope == "zygg" and cat == "zbgg":
            return LIST_HTML
        return ""

    monkeypatch.setattr(cn_bidding, "_list_page", fake)
    r = cn_bidding.search_bids(keyword="物业", pages=1, scope="zygg", category="zbgg")
    assert r["ok"] and r["data"]["matched"] == 1
    assert r["data"]["items"][0]["title"].startswith("某市物业服务")
