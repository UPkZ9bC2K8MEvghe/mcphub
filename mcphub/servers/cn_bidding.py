"""中国招投标商机雷达 MCP（数据源：中国政府采购网 ccgp.gov.cn 公开公告）。

设计说明
- 不依赖 CCGP 站内搜索（该接口对机房 IP 有"频繁访问"限制），改为扫描公开的列表页
  （中央/地方 × 公开招标/中标/询价/更正），再按关键词/地域/采购人/时间过滤。
- 详情页解析公告概要表（采购单位、行政区域、总中标金额、代理机构等）+ 中标供应商/金额。
- 所有请求带磁盘缓存（列表 10 分钟、详情 7 天）与按 host 限速，避免给对方造成压力。
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from urllib.parse import urljoin, urlparse

from ..envelope import fail, ok
from ..http import fetch
from ..server import make_server, run

CCGP = "http://www.ccgp.gov.cn"
LIST_URL = CCGP + "/cggg/{scope}/{category}/"
PAGE_URL = LIST_URL + "index_{n}.htm"

SCOPES = {"zygg": "中央公告", "dfgg": "地方公告"}
CATEGORIES = {"gkzb": "公开招标", "zbgg": "中标公告", "xjgg": "询价公告", "gzgg": "更正公告"}

_ITEM_RE = re.compile(
    r'<li>\s*<a href="(\./\d{6}/t\d+_\d+\.htm)"[^>]*title="([^"]*)"[^>]*>.*?</a>\s*'
    r"发布时间：<em>([^<]*)</em>\s*地域：<em>([^<]*)</em>\s*采购人：<em>([^<]*)</em>",
    re.S,
)
_TITLE_RE = re.compile(r"<title>(.*?)</title>", re.S)
_SUMMARY_RE = re.compile(
    r"<td[^>]*class=['\"]title['\"][^>]*>\s*([^<]+?)\s*</td>\s*<td[^>]*>(.*?)</td>", re.S
)
_TAG_RE = re.compile(r"<[^>]+>")


def _clean(text: str) -> str:
    text = _TAG_RE.sub(" ", text or "")
    text = text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return re.sub(r"\s+", " ", text).strip()


def _parse_list(html: str, scope: str, category: str) -> list[dict]:
    items = []
    for m in _ITEM_RE.finditer(html):
        href, title, pub, region, buyer = m.groups()
        items.append(
            {
                "title": _clean(title),
                "url": urljoin(LIST_URL.format(scope=scope, category=category), href),
                "publish_time": pub.strip(),
                "region": region.strip(),
                "buyer": buyer.strip(),
                "category": CATEGORIES.get(category, category),
                "category_code": category,
                "scope": SCOPES.get(scope, scope),
                "source": "中国政府采购网",
            }
        )
    return items


def _list_page(scope: str, category: str, page: int) -> str:
    url = LIST_URL.format(scope=scope, category=category) if page <= 0 else PAGE_URL.format(
        scope=scope, category=category, n=page
    )
    return fetch(url, cache_ttl=600, min_interval=1.0).text


def _iter_recent(
    *,
    scopes: list[str],
    categories: list[str],
    pages: int,
    keyword: str | None = None,
    region: str | None = None,
    buyer: str | None = None,
    days: int | None = None,
):
    cutoff = datetime.now() - timedelta(days=days) if days else None
    kw = (keyword or "").lower().strip()
    scanned = 0
    errors: list[str] = []
    seen: set[str] = set()
    for scope in scopes:
        for category in categories:
            for page in range(pages):
                try:
                    html = _list_page(scope, category, page)
                except Exception as exc:  # 单个列表失败不影响其它来源
                    errors.append(f"{scope}/{category} p{page}: {exc}")
                    continue
                for it in _parse_list(html, scope, category):
                    scanned += 1
                    if it["url"] in seen:
                        continue
                    if kw and kw not in (it["title"] + " " + it["buyer"]).lower():
                        continue
                    if region and region not in it["region"]:
                        continue
                    if buyer and buyer not in it["buyer"]:
                        continue
                    if cutoff:
                        try:
                            if datetime.strptime(it["publish_time"][:10], "%Y-%m-%d") < cutoff:
                                continue
                        except ValueError:
                            pass
                    seen.add(it["url"])
                    yield it
                if scanned > 2000:  # 安全阀
                    return
    if errors:
        # 通过 yield 一个特殊项把错误带回（调用方会过滤）
        yield {"_errors": errors}


def search_bids(
    keyword: str | None = None,
    region: str | None = None,
    buyer: str | None = None,
    category: str = "all",
    scope: str = "all",
    pages: int = 2,
    days: int | None = None,
    limit: int = 20,
) -> dict:
    """检索中国政府采购网最近公告（列表页扫描 + 本地过滤）。

    Args:
        keyword: 关键词，匹配公告标题/采购人，如"服务器"、"物业服务"
        region: 地域，如"广东"、"北京"
        buyer: 采购人名称片段，如"中国科学院"
        category: all | gkzb(公开招标) | zbgg(中标公告) | xjgg(询价公告) | gzgg(更正公告)
        scope: all | zygg(中央) | dfgg(地方)
        pages: 每个频道扫描的列表页数（每页约 35 条），默认 2
        days: 只保留最近 N 天的公告
        limit: 返回条数上限
    """
    pages = max(1, min(int(pages), 10))
    limit = max(1, min(int(limit), 100))
    scopes = list(SCOPES) if scope == "all" else [s for s in SCOPES if s == scope]
    cats = list(CATEGORIES) if category == "all" else [c for c in CATEGORIES if c == category]
    if not scopes or not cats:
        return fail("scope 或 category 参数不合法", hint="scope: all|zygg|dfgg; category: all|gkzb|zbgg|xjgg|gzgg")

    errors: list[str] = []
    items: list[dict] = []
    scanned = 0
    for it in _iter_recent(
        scopes=scopes, categories=cats, pages=pages, keyword=keyword, region=region, buyer=buyer, days=days
    ):
        if "_errors" in it:
            errors.extend(it["_errors"])
            continue
        scanned += 1
        items.append(it)
    items.sort(key=lambda x: x["publish_time"], reverse=True)
    top = items[:limit]
    warnings = []
    if pages < 3:
        warnings.append(
            f"仅扫描最近 {pages} 页/频道（{scanned} 条匹配），历史数据请调大 pages 或按关键词缩小范围。"
        )
    if errors:
        warnings.append("部分列表抓取失败：" + "; ".join(errors[:3]))
    return ok(
        {"matched": len(items), "returned": len(top), "items": top},
        source="中国政府采购网 ccgp.gov.cn（公开公告列表页）",
        warnings=warnings or None,
    )


_DETAIL_FIELDS = {
    "采购项目名称": "project_name",
    "品目": "category",
    "采购单位": "buyer",
    "行政区域": "region",
    "公告时间": "publish_time",
    "总中标金额": "award_amount",
    "项目联系人": "contact",
    "项目联系电话": "phone",
    "采购单位地址": "buyer_address",
    "代理机构名称": "agency",
    "代理机构地址": "agency_address",
    "代理机构联系方式": "agency_contact",
}


def _safe_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host.endswith("ccgp.gov.cn")


def bid_detail(url: str) -> dict:
    """抓取一条公告详情：概要字段 + 中标供应商/金额 + 正文摘要。"""
    if not _safe_url(url):
        return fail("只允许 ccgp.gov.cn 域名下的公告链接", hint=f"收到：{url}")
    try:
        html = fetch(url, cache_ttl=7 * 86400, min_interval=1.0).text
    except Exception as exc:
        return fail(f"抓取详情失败：{exc}", source="中国政府采购网")

    title_m = _TITLE_RE.search(html)
    title = _clean(title_m.group(1)).replace("_中国政府采购网", "") if title_m else ""
    fields: dict[str, str] = {}
    for label, value in _SUMMARY_RE.findall(html):
        key = _DETAIL_FIELDS.get(_clean(label))
        if key and key not in fields:
            fields[key] = _clean(value)
    body = _clean(html)
    suppliers = re.findall(r"供应商名称[：:]\s*([^\s，,。;；]+)", body)
    awards = re.findall(r"中标（成交）金额[：:]\s*([0-9.,]+\s*[（(]?[万亿]?元[)）]?)", body)
    project_no = re.search(r"项目编号[：:]\s*([A-Za-z0-9\-_/（）()]+)", body)
    return ok(
        {
            "title": title,
            "url": url,
            **fields,
            "suppliers": list(dict.fromkeys(suppliers))[:5],
            "award_amounts": awards[:5],
            "project_no": project_no.group(1) if project_no else None,
            "body_excerpt": body[:1500],
        },
        source="中国政府采购网 ccgp.gov.cn 公告详情页",
    )


def bid_stats(
    keyword: str | None = None,
    category: str = "all",
    scope: str = "all",
    pages: int = 3,
) -> dict:
    """对最近公告做聚合统计：按日期 / 地域 / 采购人 / 公告类型。"""
    pages = max(1, min(int(pages), 10))
    scopes = list(SCOPES) if scope == "all" else [s for s in SCOPES if s == scope]
    cats = list(CATEGORIES) if category == "all" else [c for c in CATEGORIES if c == category]
    items: list[dict] = []
    for it in _iter_recent(scopes=scopes, categories=cats, pages=pages, keyword=keyword):
        if "_errors" in it:
            continue
        items.append(it)

    def top(key: str, n: int = 10):
        counts: dict[str, int] = {}
        for it in items:
            k = it.get(key) or "未知"
            counts[k] = counts.get(k, 0) + 1
        return sorted(({"key": k, "count": v} for k, v in counts.items()), key=lambda x: -x["count"])[:n]

    return ok(
        {
            "total": len(items),
            "by_date": top("publish_time"),
            "by_region": top("region"),
            "by_buyer": top("buyer"),
            "by_category": top("category_code"),
        },
        source="中国政府采购网 ccgp.gov.cn（公开公告）",
        warnings=["统计基于扫描到的最近列表页，非全量。"],
    )


def competitor_profile(company: str, scope: str = "all", pages: int = 1, max_details: int = 30) -> dict:
    """竞争对手画像：在最近的中标公告详情里查找某供应商的中标记录（会抓取详情，较慢）。"""
    company = (company or "").strip()
    if len(company) < 2:
        return fail("company 至少 2 个字", hint="例如：广州市锐步生物科技有限公司")
    scopes = list(SCOPES) if scope == "all" else [s for s in SCOPES if s == scope]
    hits: list[dict] = []
    checked = 0
    for it in _iter_recent(scopes=scopes, categories=["zbgg"], pages=max(1, min(int(pages), 3))):
        if "_errors" in it:
            continue
        if checked >= max_details:
            break
        checked += 1
        try:
            d = bid_detail(it["url"])
        except Exception:
            continue
        if not d.get("ok"):
            continue
        blob = " ".join(str(v) for v in d["data"].values())
        if company in blob:
            hits.append(
                {
                    "title": it["title"],
                    "url": it["url"],
                    "publish_time": it["publish_time"],
                    "region": it["region"],
                    "buyer": it["buyer"],
                    "award_amount": d["data"].get("award_amount"),
                }
            )
    return ok(
        {"company": company, "checked_details": checked, "hits": hits},
        source="中国政府采购网 ccgp.gov.cn 中标公告详情",
        warnings=["只检查了最近列表页内的中标公告，非全量；建议配合 pages 参数扩大范围。"],
    )


TOOLS = {
    "search_bids": search_bids,
    "bid_detail": bid_detail,
    "bid_stats": bid_stats,
    "competitor_profile": competitor_profile,
}


def build():
    mcp = make_server(
        "cn-bidding",
        "中国招投标商机雷达：检索中国政府采购网公开公告（公开招标/中标/询价/更正），"
        "支持关键词/地域/采购人过滤、公告详情、聚合统计、竞争对手中标画像。",
        8011,
    )
    for name, fn in TOOLS.items():
        mcp.add_tool(fn, name=name)
    return mcp


if __name__ == "__main__":
    run(build(), 8011)
